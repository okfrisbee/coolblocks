"""Evaluate observed summer surface heat on held-out areas and years."""

import argparse
import json
from importlib.metadata import version
from pathlib import Path

import pandas as pd

from coolblocks.data.download import sha256
from coolblocks.environmental import INDICES, TEMPERATURE, tract_context
from coolblocks.evaluation.environment_models import (
    AIR,
    IDENTIFIERS,
    PHYSICAL,
    diagnostic_errors,
    expected_hot_hits,
    relationship_checks,
    split_protocols,
    summarize,
)
from coolblocks.history import FREQUENCY, RELATIVE, annual_history, balanced_history
from coolblocks.models.registry import build_model

INPUTS = {
    "observations": Path("data/historical/observations.csv"),
    "weather": Path("data/historical/weather.csv"),
    "physical": Path("data/environment/tract_context.csv"),
    "bands": Path("results/environment-ml/spatial-bands.csv"),
}
COAST = "marine_distance_km"
MODELS = {
    "spectral_linear": ("linear", INDICES, "absolute"),
    "physical_linear": ("linear", PHYSICAL, "absolute"),
    "coast_weather_linear": ("linear", (COAST, AIR), "absolute"),
    "land_cover_weather_linear": ("linear", ("canopy_pct", "impervious_pct", AIR), "absolute"),
    "physical_weather_linear": ("linear", (*PHYSICAL, AIR), "absolute"),
    "combined_linear": ("linear", (*INDICES, *PHYSICAL, AIR), "absolute"),
    "physical_weather_forest": ("random_forest", (*PHYSICAL, AIR), "absolute"),
    "combined_forest": ("random_forest", (*INDICES, *PHYSICAL, AIR), "absolute"),
    "coast_relative_linear": ("linear", (COAST,), "relative"),
    "physical_relative_linear": ("linear", PHYSICAL, "relative"),
    "combined_relative_linear": ("linear", (*INDICES, *PHYSICAL, AIR), "relative"),
}


def load_history_data():
    def read(name):
        return pd.read_csv(INPUTS[name], dtype={"unit_id": str})

    rows = (read("observations")
            .merge(read("weather")[["scene_id", AIR]], on="scene_id", validate="many_to_one")
            .merge(read("physical")[["unit_id", *PHYSICAL]], on="unit_id", validate="many_to_one")
            .merge(read("bands"), on="unit_id", validate="many_to_one")
            .assign(year=lambda frame: frame.date.str[:4].astype(int)))
    missing_days = sorted(rows.loc[rows[AIR].isna(), "date"].unique())
    # Preserve the daily population for fair hot-tail comparisons with airport-informed models.
    paired = rows.loc[~rows.date.isin(missing_days)].reset_index(drop=True)
    if len(rows) != len(read("observations")) or rows[[TEMPERATURE, *INDICES, *PHYSICAL]].isna().any().any():
        raise ValueError("The archive is missing required evaluation context")
    return paired, missing_days


def training_history(train):
    baseline = tract_context(train)
    return balanced_history(annual_history(baseline)).set_index("unit_id")


def fit_fold(protocol, train, test, jobs):
    target = train[TEMPERATURE]
    relative_target = target - train.groupby("date")[TEMPERATURE].transform("mean")
    estimates = {
        "constant_rank_rule": ("rank", 0.0),
        "training_mean": ("absolute", target.mean()),
        "airport_training_offset": ("absolute", test[AIR] + (target - train[AIR]).mean()),
        "coastal_distance_rule": ("rank", test[COAST]),
        "low_canopy_rule": ("rank", -test.canopy_pct),
        "low_ndvi_rule": ("rank", -test.ndvi),
    }
    if protocol == "area":
        estimates["available_date_mean"] = ("absolute", test.date.map(train.groupby("date")[TEMPERATURE].mean()))
    if protocol == "year":
        historical = training_history(train)
        estimates["past_relative_heat"] = ("relative", test.unit_id.map(historical[RELATIVE]).fillna(0))
        estimates["past_hot_frequency_rule"] = ("rank", test.unit_id.map(historical[FREQUENCY]).fillna(.2))
    for name, (kind, fields, target_kind) in MODELS.items():
        model = build_model(kind)
        if kind == "random_forest":
            model.set_params(n_jobs=jobs)
        columns = list(fields)
        model.fit(train[columns], target if target_kind == "absolute" else relative_target)
        if kind == "random_forest":
            model.set_params(n_jobs=1)
        estimates[name] = target_kind, model.predict(test[columns])
    return estimates


def evaluate(data, jobs):
    predictions, inventory = [], []
    for protocol, split, train, test in split_protocols(data):
        overlapping_tracts = len(set(train.unit_id) & set(test.unit_id))
        overlapping_dates = len(set(train.date) & set(test.date))
        if set(train.index) & set(test.index):
            raise AssertionError("An outcome appears in both train and test")
        if protocol in ("area", "joint") and overlapping_tracts:
            raise AssertionError("An evaluation tract appears in training")
        if protocol in ("year", "joint") and overlapping_dates:
            raise AssertionError("An evaluation date appears in training")
        inventory.append({
            "protocol": protocol, "split": split, "train_rows": len(train), "test_rows": len(test),
            "tract_overlap": overlapping_tracts, "date_overlap": overlapping_dates,
            "train_years": "|".join(map(str, sorted(train.year.unique()))),
            "test_years": "|".join(map(str, sorted(test.year.unique()))),
        })
        base = test[[*IDENTIFIERS, TEMPERATURE, "valid_fraction"]]
        for name, (kind, estimate) in fit_fold(protocol, train, test, jobs).items():
            predictions.append(base.assign(
                protocol=protocol, model=name, target_kind=kind, estimate=estimate,
                predicts_celsius=kind == "absolute",
            ))
        print(f"Scored {protocol} / {split}", flush=True)
    held_out = pd.concat(predictions, ignore_index=True)
    if held_out.duplicated(["protocol", "model", "date", "unit_id"]).any():
        raise AssertionError("Duplicate held-out prediction")
    if not held_out.groupby(["protocol", "model"]).size().eq(len(data)).all():
        raise AssertionError("Incomplete model coverage")
    return held_out, pd.DataFrame(inventory)


def report_predictions(held_out):
    last_year = held_out.year.max()
    forward = held_out.loc[held_out.protocol.eq("year") & held_out.year.eq(last_year)]
    all_scopes = pd.concat([held_out, forward.assign(protocol=f"forward_{last_year}")])
    scores, by_date = summarize(all_scopes)
    relative = all_scopes.loc[all_scopes.target_kind.eq("relative")].copy()
    measured_city_mean = relative.groupby(["protocol", "model", "date"])[TEMPERATURE].transform("mean")
    relative["absolute_relative_error"] = (relative.estimate - (relative[TEMPERATURE] - measured_city_mean)).abs()
    relative_error = relative.groupby(["protocol", "model"], as_index=False).agg(
        relative_mae=("absolute_relative_error", "mean")
    )
    return scores.merge(relative_error, on=["protocol", "model"], how="left"), by_date


def local_hot_capture(predictions):
    """Check hot-tract rankings within the same held-out fold, avoiding cross-fit offsets."""
    local = predictions.loc[predictions.protocol.isin(["area", "joint"])]
    rows = []
    for (protocol, model), group in local.groupby(["protocol", "model"]):
        pools = list(group.groupby(["date", "band"]))
        budget = sum(len(block) // 5 for _, block in pools)
        hits = sum(expected_hot_hits(block, len(block) // 5) for _, block in pools)
        rows.append({"protocol": protocol, "model": model, "budget": budget, "hits": hits,
                     "capture_pct": 100 * hits / budget})
    return pd.DataFrame(rows)


def seasonal_ranking(predictions):
    """Compare seasonal relative-heat rankings using one actual/model vote per tract."""
    checks = []
    for (protocol, model, year), block in predictions.groupby(["protocol", "model", "year"]):
        centered = block[TEMPERATURE] - block.groupby("date")[TEMPERATURE].transform("mean")
        estimates = block.estimate
        if block.predicts_celsius.iloc[0]:
            estimates = estimates - block.groupby("date").estimate.transform("mean")
            # Subtraction can leave floating-point noise when every tract has the same score.
            estimates = estimates.mask(estimates.abs().lt(1e-10), 0.0)
        rows = block.assign(**{TEMPERATURE: centered}, estimate=estimates).groupby("unit_id").agg(
            **{TEMPERATURE: (TEMPERATURE, "mean")}, estimate=("estimate", "mean"),
            days=("date", "size"),
        )
        rows = rows.loc[rows.days.ge(max(3, .5 * block.date.nunique()))].reset_index()
        budget = len(rows) // 5
        checks.append({
            "protocol": protocol, "model": model, "year": year,
            "tracts": len(rows), "budget": budget, "hits": expected_hot_hits(rows, budget),
            "spearman": rows[TEMPERATURE].corr(rows.estimate, method="spearman")
            if rows.estimate.nunique() > 1 else float("nan"),
        })
    return pd.DataFrame(checks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("results/historical-ml"))
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    data, missing_days = load_history_data()
    held_out, folds = evaluate(data, args.jobs)
    scores, dates = report_predictions(held_out)
    cohorts, largest = diagnostic_errors(held_out)
    tables = {
        "scores.csv": scores, "by-date.csv": dates, "folds.csv": folds,
        "relationships.csv": relationship_checks(data), "error-cohorts.csv": cohorts,
        "largest-errors.csv": largest,
        "within-band-capture.csv": local_hot_capture(held_out),
        "seasonal-ranking.csv": seasonal_ranking(held_out),
    }
    args.output.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        table.to_csv(args.output / name, index=False, float_format="%.8g")
    (args.output / "run.json").write_text(json.dumps({
        "rows": len(data), "dates": sorted(data.date.unique().tolist()), "weather_missing_dates": missing_days,
        "scikit_learn": version("scikit-learn"),
        "inputs": {str(path): sha256(path) for path in INPUTS.values()},
        "outputs": {name: sha256(args.output / name) for name in tables},
    }, indent=2) + "\n")


if __name__ == "__main__":
    main()

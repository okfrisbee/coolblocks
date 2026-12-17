"""Retrospective spatial and temporal evaluation using the bundled observations."""

import argparse
import json
from importlib.metadata import version
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

from coolblocks.data.download import sha256
from coolblocks.environmental import INDICES, TEMPERATURE, tract_context
from coolblocks.evaluation.metrics import regression_metrics
from coolblocks.models.registry import build_model

AIR = "airport_air_c"
PHYSICAL = ("canopy_pct", "impervious_pct", "marine_distance_km")
MODELS = {
    "spectral_linear": ("linear", INDICES),
    "spectral_forest": ("random_forest", INDICES),
    "physical_weather_linear": ("linear", (*PHYSICAL, AIR)),
    "physical_weather_forest": ("random_forest", (*PHYSICAL, AIR)),
    "coast_weather_linear": ("linear", ("marine_distance_km", AIR)),
    "land_cover_weather_linear": ("linear", ("canopy_pct", "impervious_pct", AIR)),
    "combined_linear": ("linear", (*INDICES, *PHYSICAL, AIR)),
    "combined_forest": ("random_forest", (*INDICES, *PHYSICAL, AIR)),
    "airport_linear": ("linear", (AIR,)),
}
INPUTS = {
    "pilot": Path("results/predictions.parquet"),
    "supplemental": Path("data/environment/additional_observations.csv"),
    "physical": Path("data/environment/tract_context.csv"),
    "weather": Path("data/environment/overpass_weather.csv"),
    "units": Path("data/processed/units.geojson"),
}
IDENTIFIERS = ["unit_id", "scene_id", "date", "year", "band"]


def load_evaluation():
    columns = ["unit_id", "scene_id", "date", TEMPERATURE, *INDICES, "valid_fraction"]
    pilot = pd.read_parquet(INPUTS["pilot"])[columns]
    more = pd.read_csv(INPUTS["supplemental"], dtype={"unit_id": str})[columns]
    context = tract_context(pd.concat([pilot, more], ignore_index=True))
    physical = pd.read_csv(INPUTS["physical"], dtype={"unit_id": str})[["unit_id", *PHYSICAL]]
    weather = pd.read_csv(INPUTS["weather"])[["scene_id", AIR]]
    units = gpd.read_file(INPUTS["units"]).to_crs(26911).sort_values("unit_id")
    # Keep all dates of a tract together. Ordered north–south bands are contiguous holdout areas.
    north_order = units.assign(north=units.geometry.representative_point().y).sort_values(
        ["north", "unit_id"]
    )
    areas = pd.concat([
        pd.DataFrame({"unit_id": group, "band": index})
        for index, group in enumerate(np.array_split(north_order.unit_id.to_numpy(), 5), 1)
    ])
    data = (
        context.merge(physical, on="unit_id", how="left", validate="many_to_one")
        .merge(weather, on="scene_id", how="left", validate="many_to_one")
        .merge(areas, on="unit_id", how="left", validate="many_to_one")
        .assign(year=lambda frame: frame.date.str[:4].astype(int))
        .sort_values(["date", "unit_id"]).reset_index(drop=True)
    )
    if not np.isfinite(data[[TEMPERATURE, *INDICES, *PHYSICAL, AIR, "band"]]).all().all():
        raise ValueError("An evaluation row is missing a required observed predictor or spatial band")
    return data


def split_protocols(data):
    """Yield disjoint train/test frames for area, year, and both holdouts."""
    for band in sorted(data.band.unique()):
        yield "area", f"band-{band}", data[data.band != band], data[data.band == band]
    for year in sorted(data.year.unique()):
        yield "year", str(year), data[data.year != year], data[data.year == year]
        for band in sorted(data.band.unique()):
            train = data[(data.year != year) & (data.band != band)]
            test = data[(data.year == year) & (data.band == band)]
            yield "joint", f"{year}-band-{band}", train, test


def fold_estimates(protocol, train, test):
    forecasts = {
        "training_mean": np.repeat(train[TEMPERATURE].mean(), len(test)),
        "airport_plus_training_offset": test[AIR] + (train[TEMPERATURE] - train[AIR]).mean(),
        "low_ndvi_rule": -test.ndvi,
        "low_canopy_rule": -test.canopy_pct,
    }
    if protocol == "area":
        forecasts["available_date_mean"] = test.date.map(train.groupby("date")[TEMPERATURE].mean())
    if protocol == "year":
        historical = train.groupby("unit_id").hottest_fifth.mean()
        forecasts["historical_hot_fraction_rule"] = test.unit_id.map(historical).fillna(
            train.hottest_fifth.mean()
        )
    for name, (kind, features) in MODELS.items():
        model = build_model(kind)
        if kind == "random_forest":
            model.set_params(n_jobs=1)
        columns = list(features)
        model.fit(train[columns], train[TEMPERATURE])
        forecasts[name] = model.predict(test[columns])
    return forecasts


def evaluate(data):
    predictions, inventory = [], []
    for protocol, split, train, test in split_protocols(data):
        overlapping_tracts = len(set(train.unit_id) & set(test.unit_id))
        overlapping_years = len(set(train.year) & set(test.year))
        if set(train.index) & set(test.index):
            raise AssertionError("A row appears in both training and evaluation")
        if protocol in ("area", "joint") and overlapping_tracts:
            raise AssertionError("A held-out tract appears in training")
        if protocol in ("year", "joint") and overlapping_years:
            raise AssertionError("A held-out year appears in training")
        inventory.append({
            "protocol": protocol, "split": split, "train_rows": len(train), "test_rows": len(test),
            "train_tracts": train.unit_id.nunique(), "test_tracts": test.unit_id.nunique(),
            "tract_overlap": overlapping_tracts, "year_overlap": overlapping_years,
            "train_years": "|".join(map(str, sorted(train.year.unique()))),
            "test_years": "|".join(map(str, sorted(test.year.unique()))),
        })
        rows = test[[*IDENTIFIERS, TEMPERATURE, "valid_fraction"]]
        for name, estimate in fold_estimates(protocol, train, test).items():
            predictions.append(rows.assign(protocol=protocol, model=name, estimate=estimate,
                                           predicts_celsius=not name.endswith("_rule")))
    held_out = pd.concat(predictions, ignore_index=True)
    checks = held_out.groupby(["protocol", "model"]).size()
    if not checks.eq(len(data)).all() or held_out.duplicated(["protocol", "model", "unit_id", "date"]).any():
        raise AssertionError("Each model must score each observation exactly once per protocol")
    return held_out, pd.DataFrame(inventory)


def expected_hot_hits(same_day, budget):
    """Credit score ties fractionally instead of letting GEOID act as a predictor."""
    if not budget:
        return 0.0
    hottest = same_day.sort_values([TEMPERATURE, "unit_id"], ascending=[False, True]).head(budget)
    cutoff = same_day.estimate.nlargest(budget).iloc[-1]
    definite = same_day.loc[same_day.estimate.gt(cutoff), "unit_id"]
    tied = same_day.loc[same_day.estimate.eq(cutoff), "unit_id"]
    hot = set(hottest.unit_id)
    return len(hot.intersection(definite)) + len(hot.intersection(tied)) * (
        (budget - len(definite)) / len(tied)
    )


def summarize(predictions):
    scores, by_date = [], []
    for (protocol, model), rows in predictions.groupby(["protocol", "model"], sort=True):
        dated = []
        predicts_celsius = bool(rows.predicts_celsius.iloc[0])
        for day, same_day in rows.groupby("date"):
            budget = len(same_day) // 5
            spearman = (same_day[TEMPERATURE].corr(same_day.estimate, method="spearman")
                        if same_day.estimate.nunique() > 1 else np.nan)
            entry = {
                "protocol": protocol, "model": model, "date": day,
                "n": len(same_day), "budget": budget,
                "hits": expected_hot_hits(same_day, budget), "spearman": spearman,
            }
            if predicts_celsius:
                entry.update(regression_metrics(same_day[TEMPERATURE], same_day.estimate))
                entry["bias_c"] = (same_day.estimate - same_day[TEMPERATURE]).mean()
            dated.append(entry)
        date_table = pd.DataFrame(dated)
        item = {
            "protocol": protocol, "model": model, "n": len(rows),
            "hot_tracts_captured": date_table.hits.sum(), "shortlist_capacity": date_table.budget.sum(),
            "capture_pct": 100 * date_table.hits.sum() / date_table.budget.sum(),
            "mean_daily_spearman": date_table.spearman.mean(),
            "rank_days": int(date_table.spearman.notna().sum()),
        }
        if predicts_celsius:
            item.update(regression_metrics(rows[TEMPERATURE], rows.estimate))
            item["bias_c"] = (rows.estimate - rows[TEMPERATURE]).mean()
            group = rows.groupby("date")[[TEMPERATURE, "estimate"]]
            anomaly = rows[[TEMPERATURE, "estimate"]] - group.transform("mean")
            item["within_date_centered_mae"] = (anomaly.estimate - anomaly[TEMPERATURE]).abs().mean()
        scores.append(item)
        by_date.extend(dated)
    return pd.DataFrame(scores), pd.DataFrame(by_date)


def relationship_checks(data):
    columns = [TEMPERATURE, *INDICES, *PHYSICAL]
    centered = data[columns] - data.groupby("date")[columns].transform("mean")
    rows = []
    for predictor in columns[1:]:
        for day, scene in data.groupby("date"):
            rows.append({"predictor": predictor, "scope": day,
                         "pearson_r": scene[predictor].corr(scene[TEMPERATURE])})
        rows.append({"predictor": predictor, "scope": "pooled", "pearson_r": data[predictor].corr(data[TEMPERATURE])})
        rows.append({"predictor": predictor, "scope": "date_centered",
                     "pearson_r": centered[predictor].corr(centered[TEMPERATURE])})
    return pd.DataFrame(rows)


def diagnostic_errors(predictions):
    rows = predictions.loc[predictions.protocol.eq("joint") & predictions.predicts_celsius].copy()
    rows["signed_error_c"] = rows.estimate - rows[TEMPERATURE]
    rows["absolute_error_c"] = rows.signed_error_c.abs()
    rows["cohort"] = np.where(rows.valid_fraction < 0.75, "coverage below 75%", "coverage at least 75%")
    summary = rows.groupby(["model", "cohort"], as_index=False).agg(
        n=("absolute_error_c", "size"), mae=("absolute_error_c", "mean"), bias_c=("signed_error_c", "mean")
    )
    largest = rows.sort_values(["model", "absolute_error_c", "unit_id"], ascending=[True, False, True])
    largest = largest.groupby("model").head(5)[["model", "unit_id", "date", "band", TEMPERATURE,
                                                "estimate", "valid_fraction", "absolute_error_c"]]
    return summary, largest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("results/environment-ml"))
    args = parser.parse_args()
    data = load_evaluation()
    held_out, folds = evaluate(data)
    scores, by_date = summarize(held_out)
    cohorts, largest = diagnostic_errors(held_out)
    tables = {
        "scores.csv": scores, "by-date.csv": by_date, "folds.csv": folds,
        "relationships.csv": relationship_checks(data), "error-cohorts.csv": cohorts,
        "largest-errors.csv": largest, "spatial-bands.csv": data[["unit_id", "band"]].drop_duplicates(),
    }
    args.output.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        table.to_csv(args.output / name, index=False, float_format="%.8g")
    (args.output / "run.json").write_text(json.dumps({
        "rows": len(data), "dates": sorted(data.date.unique().tolist()),
        "geographic_bands": int(data.band.nunique()), "scikit_learn": version("scikit-learn"),
        "inputs": {str(path): sha256(path) for path in INPUTS.values()},
        "outputs": {name: sha256(args.output / name) for name in tables},
    }, indent=2) + "\n")
    print(f"Evaluated {len(data)} tract-observations over {data.date.nunique()} dates")


if __name__ == "__main__":
    main()

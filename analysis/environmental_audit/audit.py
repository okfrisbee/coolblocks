"""Reproduce the CoolBlocks environmental audit from the checked-in pilot outputs."""

import argparse
import json
import platform
from importlib.metadata import version
from pathlib import Path

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import MaxNLocator
from sklearn.neighbors import NearestNeighbors

from coolblocks.config import load_config
from coolblocks.data.download import sha256
from coolblocks.evaluation.metrics import regression_metrics
from coolblocks.models.registry import build_model

TARGET = "observed_lst_celsius"
PREDICTED = "predicted_lst_celsius"
KEYS = ["unit_id", "scene_id", "date"]
LABELS = {
    "ndvi": "NDVI",
    "ndbi": "NDBI",
    "ndwi": "NDWI",
    TARGET: "Surface temperature (°C)",
    "valid_fraction": "Valid pixel fraction",
    "valid_pixels": "Valid pixels",
    "total_pixels": "Total pixels",
}


def distribution(frame, columns):
    values = frame[columns]
    stats = values.describe(percentiles=[0.05, 0.25, 0.50, 0.75, 0.95]).T
    stats["missing"] = values.isna().sum()
    stats["nonfinite_present"] = (values.notna() & ~np.isfinite(values)).sum()
    spread = stats["75%"] - stats["25%"]
    low, high = stats["25%"] - 1.5 * spread, stats["75%"] + 1.5 * spread
    flags = values.lt(low) | values.gt(high)
    stats = stats.assign(iqr_low=low, iqr_high=high, iqr_flags=flags.sum())
    return stats, flags


def describe_data(data, predictors, out):
    columns = predictors + [TARGET]
    summary_columns = columns + ["valid_fraction", "valid_pixels", "total_pixels"]
    by_date = dict(tuple(data.groupby("date")))
    stats, flags = distribution(data, summary_columns)
    stats.to_csv(out / "distributions.csv", index_label="variable")
    flagged = data[KEYS + summary_columns].join(flags.add_suffix("_iqr_flag"))
    flagged.loc[flags.any(axis=1)].to_csv(out / "iqr_flags.csv", index=False)
    pd.concat(
        {day: distribution(rows, summary_columns)[0] for day, rows in by_date.items()}
    ).to_csv(out / "distributions_by_date.csv", index_label=["date", "variable"])

    complete_ids = data.groupby("unit_id").date.nunique().loc[lambda n: n == len(by_date)].index
    complete = data[data.unit_id.isin(complete_ids)]
    centered = data[columns] - data.groupby("date")[columns].transform("mean")
    scopes = {"pooled": data, "date_centered": centered, **by_date}
    scopes.update({f"{day}_complete_tracts": rows for day, rows in complete.groupby("date")})
    correlations = []
    for name, rows in scopes.items():
        for method in ["pearson", "spearman"]:
            matrix = rows[columns].corr(method=method)
            for i, left in enumerate(columns):
                for right in columns[i + 1:]:
                    correlations.append((name, method, len(rows), left, right, matrix.at[left, right]))
    pd.DataFrame(
        correlations, columns=["scope", "method", "n", "left", "right", "correlation"]
    ).to_csv(out / "correlations.csv", index=False)

    cool_hot = []
    for day, rows in by_date.items():
        count = len(rows) // 4
        ordered = rows.sort_values([TARGET, "unit_id"])
        groups = {"coolest": ordered.head(count), "hottest": ordered.tail(count)}
        for name, subset in groups.items():
            cool_hot.append({"date": day, "group": name, "n": count, **subset[columns].mean()})
        cool_hot.append({
            "date": day, "group": "hottest_minus_coolest", "n": count,
            **(groups["hottest"][columns].mean() - groups["coolest"][columns].mean()),
        })
    pd.DataFrame(cool_hot).to_csv(out / "hot_cool.csv", index=False)

    fig, axes = plt.subplots(2, 2, figsize=(9, 6), layout="constrained")
    for ax, col in zip(axes.flat, columns, strict=True):
        ax.hist(data[col], bins=20, color="#136f73")
        ax.xaxis.set_major_locator(MaxNLocator(nbins=6))
        ax.set(xlabel=LABELS[col], ylabel="Tract-date observations")
    fig.suptitle("Distribution of measured temperatures and spectral indices")
    fig.savefig(out / "distributions.png", dpi=150)
    plt.close(fig)

    fig, axes = plt.subplots(3, 3, figsize=(11, 8), layout="constrained", sharex="col", sharey=True)
    for row, (day, rows) in enumerate(by_date.items()):
        for col, predictor in enumerate(predictors):
            ax = axes[row, col]
            ax.scatter(rows[predictor], rows[TARGET], s=12, alpha=0.64, color="#136f73")
            ax.set_title(f"{day}  |  r = {rows[predictor].corr(rows[TARGET]):+.2f}")
            if row == len(by_date) - 1:
                ax.set_xlabel(LABELS[predictor])
            if col == 0:
                ax.set_ylabel("Surface temperature (°C)")
    fig.suptitle("Spectral indices and measured surface temperature by date")
    fig.savefig(out / "relationships_by_date.png", dpi=150)
    plt.close(fig)
    return complete


def same_date_predictions(data, folds, predictors, seed, variants):
    """Predict held-out tracts using same-date means from training tracts only."""
    parts = []
    for fold in folds:
        train = data[data.unit_id.isin(fold["train_units"])]
        test = data[data.unit_id.isin(fold["test_units"])]
        assert len(train) == fold["train_rows"] and len(test) == fold["test_rows"]
        assert not set(train.unit_id).intersection(test.unit_id)
        means = train.groupby("date")[predictors + [TARGET]].mean()
        train_delta = train[predictors + [TARGET]] - means.loc[train.date].set_axis(train.index)
        test_means = means.loc[test.date].set_axis(test.index)
        test_delta = test[predictors] - test_means[predictors]
        result = test[KEYS + [TARGET]].assign(fold=fold["fold"], date_mean=test_means[TARGET])
        for name, (model_name, columns) in variants.items():
            model = build_model(model_name, seed)
            model.fit(train_delta[columns], train_delta[TARGET])
            result[name] = result.date_mean + model.predict(test_delta[columns])
        parts.append(result)
    held = pd.concat(parts)
    assert len(held) == len(data) and not held.duplicated(KEYS).any()
    return held


def evaluate(data, oof, metadata, cfg, predictors, out):
    evaluations = []

    def record(test, pred, method, model, date):
        evaluations.append({
            "evaluation": method, "model": model, "date": date, "n": len(test),
            **regression_metrics(test[TARGET], pred),
            "bias_observed_minus_predicted": (test[TARGET] - pred).mean(),
            "spearman": test[TARGET].corr(pd.Series(np.asarray(pred), index=test.index),
                                         method="spearman") if np.std(pred) > 1e-12 else np.nan,
        })

    for name, rows in oof.groupby("model"):
        for fold in metadata["spatial_folds"]:
            held_out = rows[rows.fold == fold["fold"]]
            assert set(held_out.unit_id) == set(fold["test_units"])
        observed = rows.merge(data[KEYS + [TARGET]], on=KEYS, validate="one_to_one",
                              suffixes=("_stored", ""))
        assert len(observed) == len(data) == len(rows)
        np.testing.assert_allclose(observed[TARGET], observed[f"{TARGET}_stored"])
        record(observed, observed[PREDICTED], "published_spatial", name, "pooled")
        for day, test in observed.groupby("date"):
            record(test, test[PREDICTED], "published_spatial", name, day)
    for result in evaluations:
        if result["date"] == "pooled":
            for metric, expected in metadata["pooled_oof_metrics"][result["model"]].items():
                np.testing.assert_allclose(result[metric], expected)

    # Reuse the saved spatial folds. Compute means using only the training tracts of each date.
    variants = {"date_mean_plus_linear": ("linear", predictors)}
    variants.update({f"date_mean_plus_{col}": ("linear", [col]) for col in predictors})
    variants.update({
        f"date_mean_plus_linear_without_{col}": ("linear", [p for p in predictors if p != col])
        for col in predictors
    })
    held = same_date_predictions(data, metadata["spatial_folds"], predictors, cfg["seed"], variants)
    for name in ["date_mean", *variants]:
        record(held, held[name], "same_date_spatial", name, "pooled")
        for day, test in held.groupby("date"):
            record(test, test[name], "same_date_spatial", name, day)

    # Three leave-one-date-out checks, with no held-out-date information used for fitting.
    temporal_predictions = {name: [] for name in cfg["modeling"]["models"]}
    for day, test in data.groupby("date"):
        train = data[data.date != day]
        for name, parts in temporal_predictions.items():
            model = build_model(name, cfg["seed"])
            model.fit(train[predictors], train[TARGET])
            pred = model.predict(test[predictors])
            record(test, pred, "leave_date_out", name, day)
            parts.append(test.assign(prediction=pred))
    for name, parts in temporal_predictions.items():
        rows = pd.concat(parts)
        record(rows, rows.prediction, "leave_date_out", name, "pooled")

    evaluation = pd.DataFrame(evaluations)
    evaluation.to_csv(out / "model_evaluation.csv", index=False)
    return evaluation


def probe_inputs(data, model, predictors, out):
    # Same-date, z-scored distances. Calibrate using each observed row's closest *other* row.
    # New points can use any observed neighbor, including the unedited starting row.
    details = []
    for day, rows in data.groupby("date"):
        observed = rows[predictors]
        mean, std = observed.mean(), observed.std(ddof=0)
        scaled = (observed - mean) / std
        neighbors = NearestNeighbors().fit(scaled)
        typical = neighbors.kneighbors(n_neighbors=1)[0].ravel()
        threshold = np.quantile(typical, 0.95)
        before = model.predict(observed)
        for predictor in predictors:
            edited = observed.copy()
            edited[predictor] += 0.05
            distances = neighbors.kneighbors((edited - mean) / std, n_neighbors=1)[0].ravel()
            details.append(rows[KEYS].assign(
                edited_feature=predictor, index_change=0.05,
                outside_date_range=(edited[predictor] > observed[predictor].max()),
                farther_than_date_p95=distances > threshold,
                nearest_distance=distances, observed_p95_distance=threshold,
                fitted_prediction_delta_c=model.predict(edited) - before,
            ))
    details = pd.concat(details, ignore_index=True)
    details.to_csv(out / "input_probes.csv", index=False)
    details["sparse_inside_range"] = details.farther_than_date_p95 & ~details.outside_date_range
    summaries = []
    for name, group in [("pooled", details), *details.groupby("date")]:
        summary = group.groupby("edited_feature").agg(
            n=("unit_id", "size"),
            outside_range=("outside_date_range", "sum"),
            farther_than_p95=("farther_than_date_p95", "sum"),
            sparse_inside_range=("sparse_inside_range", "sum"),
            delta_p10_c=("fitted_prediction_delta_c", lambda v: v.quantile(0.10)),
            delta_median_c=("fitted_prediction_delta_c", "median"),
            delta_p90_c=("fitted_prediction_delta_c", lambda v: v.quantile(0.90)),
        ).assign(date=name)
        summaries.append(summary.reset_index())
    pd.concat(summaries).to_csv(out / "input_probe_summary.csv", index=False)

    fig, ax = plt.subplots(figsize=(7, 5), layout="constrained")
    for day, rows in data.groupby("date"):
        ax.scatter(rows.ndvi, rows.ndwi, s=15, alpha=0.65, label=day)
    sample = data.iloc[(data.ndvi - data.ndvi.median()).abs().argmin()]
    ax.annotate("+0.05 NDVI with NDWI fixed", xy=(sample.ndvi + 0.05, sample.ndwi),
                xytext=(0.96, 0.85), textcoords="axes fraction", ha="right",
                arrowprops={"arrowstyle": "-", "color": "#1b1b1b"})
    ax.annotate("", xy=(sample.ndvi + 0.05, sample.ndwi), xytext=(sample.ndvi, sample.ndwi),
                arrowprops={"arrowstyle": "->", "color": "#1b1b1b", "lw": 2})
    ax.set(xlabel="NDVI", ylabel="NDWI", title="An index edit can leave the observed combinations")
    ax.legend()
    fig.savefig(out / "joint_support.png", dpi=150)
    plt.close(fig)


def plot_date_errors(data, scoring, out):
    selected = scoring.query("evaluation == 'published_spatial' and model == 'random_forest'")
    by_date = selected[selected.date != "pooled"].set_index("date").sort_index()
    fig, axes = plt.subplots(1, 2, figsize=(9, 4), layout="constrained")
    axes[0].boxplot([rows[TARGET] for _, rows in data.groupby("date")])
    axes[0].set_xticks([1, 2, 3], by_date.index, rotation=20, ha="right")
    axes[0].set(ylabel="Surface temperature (°C)", title="Observed temperature by date")
    axes[1].bar(by_date.index, by_date.bias_observed_minus_predicted, color="#136f73")
    axes[1].tick_params(axis="x", labelrotation=20)
    axes[1].axhline(0, color="#333333", linewidth=1)
    axes[1].set(ylabel="Observed minus predicted (°C)", title="Mean held-out forest residual")
    fig.savefig(out / "temperature_and_bias.png", dpi=150)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).parent / "generated")
    parser.add_argument("--model", type=Path, default=Path("results/model.joblib"),
                        help="Trusted local joblib. If absent, refit the same forest in memory.")
    args = parser.parse_args()
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    predictions = Path("results/predictions.parquet")
    data = pd.read_parquet(predictions)
    metadata = json.loads(Path("results/run_metadata.json").read_text())
    cfg = metadata["feature_provenance"]["settings"]
    current_cfg = load_config()
    predictors = metadata["predictors"]
    assert predictors == cfg["features"]["predictors"]
    assert not data.duplicated(KEYS).any() and np.isfinite(data[predictors + [TARGET]]).all().all()
    assert data[KEYS].notna().all().all() and not data.duplicated(["unit_id", "date"]).any()
    assert len(data) == metadata["rows"] and data.unit_id.nunique() == metadata["units"]
    assert sorted(data.date.unique()) == metadata["dates"]
    assert set(data.prediction_type) == {"fitted_in_sample"}
    assert set(data.model) == {metadata["selected_model"]}

    info = {
        "published_predictions_sha256": sha256(predictions),
        "current_config_sections_differing_from_published_settings": sorted(
            key for key in current_cfg.keys() | cfg.keys() if current_cfg.get(key) != cfg.get(key)
        ),
        "python": platform.python_version(),
        "packages": {
            name: version(name) for name in
            ["numpy", "pandas", "pyarrow", "scikit-learn", "scipy", "matplotlib", "joblib"]
        },
    }
    feature_path = Path("data/processed/features.parquet")
    if feature_path.is_file():
        local = pd.read_parquet(feature_path).rename(columns={cfg["modeling"]["target"]: TARGET})
        pd.testing.assert_frame_equal(
            data[local.columns].sort_values(KEYS).reset_index(drop=True),
            local.sort_values(KEYS).reset_index(drop=True), check_exact=True,
        )
        info["local_features_sha256"] = sha256(feature_path)
        info["local_features_match_published_hash"] = (
            info["local_features_sha256"] == metadata["feature_provenance"]["features_sha256"]
        )

    geometries = json.loads(Path("data/processed/units.geojson").read_text())["features"]
    unit_ids = sorted({item["properties"]["unit_id"] for item in geometries})
    candidate = pd.MultiIndex.from_product([unit_ids, metadata["dates"]],
                                           names=["unit_id", "date"]).to_frame(index=False)
    coverage = candidate.merge(data[KEYS + ["valid_fraction"]],
                               on=["unit_id", "date"], how="left", validate="one_to_one")
    coverage["accepted"] = coverage.scene_id.notna()
    assert coverage.accepted.sum() == len(data)
    rejected = coverage.loc[~coverage.accepted, ["unit_id", "date", "accepted"]]
    coverage_path = Path("data/processed/coverage.csv")
    if coverage_path.is_file():
        local = pd.read_csv(coverage_path, dtype={"unit_id": str, "date": str})
        joined = coverage.merge(local, on=["unit_id", "date", "accepted"], validate="one_to_one")
        assert len(joined) == len(candidate) == len(local)
        rejected = local.loc[~local.accepted]
    rejected.to_csv(out / "missing_tract_dates.csv", index=False)

    complete = describe_data(data, predictors, out)
    grouped = data.groupby("date")[TARGET]
    date_stats = grouped.agg(["count", "mean", "std", "median", "min", "max"])
    date_stats["complete_tract_mean"] = complete.groupby("date")[TARGET].mean()
    date_stats.to_csv(out / "date_summary.csv")
    total_ss = ((data[TARGET] - data[TARGET].mean()) ** 2).sum()
    within_ss = ((data[TARGET] - grouped.transform("mean")) ** 2).sum()
    info.update(candidate_rows=len(candidate), rows=len(data), complete_tracts=complete.unit_id.nunique(),
                date_share_of_total_lst_variation=1 - within_ss / total_ss)

    oof = pd.read_csv("results/oof_predictions.csv", dtype={"unit_id": str, "date": str})
    scoring = evaluate(data, oof, metadata, cfg, predictors, out)
    plot_date_errors(data, scoring, out)

    selected = metadata["selected_model"]
    if args.model.is_file():
        bundle = joblib.load(args.model)
        assert bundle["predictors"] == predictors and bundle["config"] == cfg
        model = bundle["model"]
        info["inference_source"] = "loaded_local_artifact"
        info["model_sha256"] = sha256(args.model)
    else:
        model = build_model(selected, cfg["seed"])
        model.fit(data[predictors], data[TARGET])
        info["inference_source"] = "refit_in_memory_original_binary_unavailable"
    fitted = model.predict(data[predictors])
    np.testing.assert_allclose(fitted, data[PREDICTED], rtol=0, atol=1e-8)
    single = float(model.predict(data[predictors].iloc[[0]])[0])
    np.testing.assert_allclose(single, fitted[0], rtol=0, atol=1e-8)
    info.update(
        model_class=type(model).__name__,
        model_index_order=list(model.feature_names_in_),
        first_row={**data[KEYS + predictors].iloc[0].to_dict(), "predicted_celsius": single},
        max_absolute_delta_against_published_fitted_c=float(np.abs(fitted - data[PREDICTED]).max()),
    )
    probe_inputs(data, model, predictors, out)
    (out / "run_summary.json").write_text(json.dumps(info, indent=2) + "\n")
    print(f"Audited {len(data)} observations and wrote results to {out}")


if __name__ == "__main__":
    main()

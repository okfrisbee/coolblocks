"""Evaluate environmental signal on observed tracts using the published spatial folds."""

import argparse
import json
import platform
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pandas as pd
from audit import KEYS, LABELS, PREDICTED, TARGET, plt, same_date_predictions
from matplotlib.ticker import MaxNLocator

from coolblocks.data.download import sha256
from coolblocks.evaluation.metrics import regression_metrics

HERE = Path(__file__).resolve().parent
LINEAR = "date_mean_plus_linear"
FOREST = "date_mean_plus_forest"
NDVI = "date_mean_plus_ndvi"
PUBLISHED = {"mean_baseline": "published_mean", "linear": "published_linear",
             "random_forest": "published_forest"}
STYLES = {
    "observed": ("Observed", "#252525", "o"),
    LINEAR: ("Date + all indices (linear)", "#a94c15", "s"),
    FOREST: ("Date + all indices (forest)", "#157d78", "D"),
    NDVI: ("Date + NDVI (linear)", "#415da1", "^"),
}


def compare_models(held, baselines, out):
    rows = []
    for scope, groups in [("pooled", [(None, held)]), ("fold", held.groupby("fold")),
                          ("date", held.groupby("date")), ("fold_date", held.groupby(["fold", "date"]))]:
        for key, group in groups:
            for model, baseline in baselines.items():
                scores = regression_metrics(group[TARGET], group[model])
                base_error = (group[baseline] - group[TARGET]).abs()
                error = (group[model] - group[TARGET]).abs()
                rows.append({
                    "scope": scope, "group": " / ".join(map(str, key)) if isinstance(key, tuple) else key,
                    "model": model, "baseline": baseline, "n": len(group), **scores,
                    "mae_gain_c": (base_error - error).mean(),
                    "rows_with_lower_error": (error < base_error - 1e-10).sum(),
                    "mean_observed_minus_predicted_c": (group[TARGET] - group[model]).mean(),
                })
    scores = pd.DataFrame(rows)
    scores.to_csv(out / "validation.csv", index=False)
    return scores


def describe_tracts(data, predictors, out):
    columns = [TARGET, *predictors]
    by_date = data.groupby("date")
    count = by_date[TARGET].transform("size")
    ranks = (by_date[columns].rank(method="average") - 0.5).div(count, axis=0) * 100
    context = data[KEYS + ["valid_fraction", *columns]].join(ranks.add_suffix("_percentile"))
    context["represented_tracts_on_date"] = count
    context["above_city_mean_c"] = context[TARGET] - by_date[TARGET].transform("mean")
    context["hottest_fifth"] = by_date[TARGET].rank(ascending=False, method="first") <= count // 5
    context["lowest_ndvi_fifth"] = by_date.ndvi.rank(method="first") <= count // 5
    context["highest_ndbi_fifth"] = by_date.ndbi.rank(ascending=False, method="first") <= count // 5
    context.to_csv(out / "tract_context.csv", index=False)
    persistence = context.groupby("unit_id").agg(
        dates_observed=("date", "size"),
        dates_in_hottest_fifth=("hottest_fifth", "sum"),
        dates_in_lowest_ndvi_fifth=("lowest_ndvi_fifth", "sum"),
        dates_in_highest_ndbi_fifth=("highest_ndbi_fifth", "sum"),
        mean_temperature_percentile=(f"{TARGET}_percentile", "mean"),
        minimum_valid_fraction=("valid_fraction", "min"),
    ).reset_index()
    persistence.to_csv(out / "tract_persistence.csv", index=False)
    return context, persistence


def compare_shortlists(held, out):
    # Budget example: 22 tracts per date. Scores use only actually observed inputs.
    shortlist_models = {"low_ndvi": "negative_ndvi", NDVI: NDVI, LINEAR: LINEAR,
                        FOREST: FOREST, "published_forest": "published_forest"}
    summary = []
    for day, group in held.assign(negative_ndvi=-held.ndvi).groupby("date"):
        n = len(group)
        k = n // 5
        for method, column in shortlist_models.items():
            top = group.sort_values([column, "unit_id"], ascending=[False, True]).head(k)
            hits = int(top.hottest_fifth.sum())
            summary.append({"date": day, "method": method, "tracts_observed": n,
                            "budget_k": k, "observed_hottest_in_shortlist": hits,
                            "precision_at_k": hits / k,
                            "expected_hits_at_random": k * k / n,
                            "spearman": group[column].corr(group[TARGET], method="spearman")})
    scores = pd.DataFrame(summary)
    scores.to_csv(out / "shortlists.csv", index=False)
    return scores


def observed_profiles(held, out):
    # Each point evaluated by a model is an unmodified tract-date observation.
    rows = held.assign(
        ndvi_quartile=pd.cut(held.ndvi_percentile, [0, 25, 50, 75, 100], labels=[1, 2, 3, 4]),
        observed=held[TARGET],
    )
    columns = list(STYLES)
    anomalies = rows[columns].sub(rows.date_mean, axis=0).add_suffix("_anomaly_c")
    rows = rows.join(anomalies)
    profiles = (
        rows.groupby(["date", "ndvi_quartile"], observed=True)[list(anomalies)]
        .mean().join(rows.groupby(["date", "ndvi_quartile"], observed=True).size().rename("n"))
        .reset_index()
    )
    profiles.to_csv(out / "observed_profiles.csv", index=False)
    return profiles


def inspect_errors(held, out):
    rows = held.assign(
        linear_error_c=held[LINEAR] - held[TARGET],
        forest_error_c=held[FOREST] - held[TARGET],
        ndvi_error_c=held[NDVI] - held[TARGET],
        model_gap_c=(held[LINEAR] - held[FOREST]).abs(),
    )
    gap_threshold = rows.model_gap_c.quantile(0.90)
    temperature_rank = rows[f"{TARGET}_percentile"]
    groups = {
        "all": rows,
        "largest_model_gap": rows[rows.model_gap_c >= gap_threshold],
        "remaining_model_gap": rows[rows.model_gap_c < gap_threshold],
        "both_within_1c_of_each_other": rows[rows.model_gap_c <= 1],
        "coolest_tenth_by_date": rows[temperature_rank <= 10],
        "hottest_tenth_by_date": rows[temperature_rank >= 90],
        "coverage_under_90pct": rows[rows.valid_fraction < 0.9],
        "coverage_at_least_90pct": rows[rows.valid_fraction >= 0.9],
    }
    summary = []
    for cohort, group in groups.items():
        summary.append({
            "cohort": cohort, "n": len(group), "mean_model_gap_c": group.model_gap_c.mean(),
            "mean_built_up_percentile": group.ndbi_percentile.mean(),
            "mean_ndvi_percentile": group.ndvi_percentile.mean(),
            "median_valid_fraction": group.valid_fraction.median(),
            "linear_mae_c": group.linear_error_c.abs().mean(),
            "forest_mae_c": group.forest_error_c.abs().mean(),
            "ndvi_mae_c": group.ndvi_error_c.abs().mean(),
            "linear_mean_predicted_minus_observed_c": group.linear_error_c.mean(),
            "forest_mean_predicted_minus_observed_c": group.forest_error_c.mean(),
            "both_errors_at_least_2c": (
                (group.linear_error_c.abs() >= 2) & (group.forest_error_c.abs() >= 2)
            ).sum(),
        })
    pd.DataFrame(summary).to_csv(out / "error_cohorts.csv", index=False)
    rows.sort_values(["date", "unit_id"]).to_csv(out / "held_out_predictions.csv", index=False)
    return gap_threshold


def plot_relationships(profiles, out):
    fig, axes = plt.subplots(1, 3, figsize=(10, 3.9), layout="constrained", sharey=True)
    for ax, (date, group) in zip(axes, profiles.groupby("date"), strict=True):
        for column, (label, color, marker) in STYLES.items():
            ax.plot(group.ndvi_quartile.astype(int), group[f"{column}_anomaly_c"],
                    label=label, color=color, marker=marker, linewidth=1.5)
        ax.axhline(0, color="0.7", linewidth=1)
        ax.set(xticks=[1, 2, 3, 4], title=date, xlabel="NDVI quartile (low to high)")
    axes[0].set_ylabel("Mean difference from training-date LST (°C)")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, ncols=2, loc="outside lower center")
    fig.suptitle("Observed and held-out surface temperature across vegetation-index quartiles")
    fig.savefig(out / "observed_relationships.png", dpi=150)
    plt.close(fig)


def plot_tract(context, unit, day, out):
    city = context[context.date == day]
    tract = city.loc[city.unit_id == unit].iloc[0]
    fig, axes = plt.subplots(2, 2, figsize=(8, 5), layout="constrained")
    for ax, column in zip(axes.flat, [TARGET, "ndvi", "ndbi", "ndwi"], strict=True):
        value = tract[column]
        percentile = tract[f"{column}_percentile"]
        interval = city[column].quantile([0.25, 0.75])
        ax.axvspan(*interval, color="#dce8ea", label="Middle 50% of measured tracts")
        ax.hist(city[column], bins=14, color="#3d858c", alpha=0.8, label="All measured tracts")
        ax.axvline(value, color="#a94c15", linewidth=2, label="Selected tract")
        ax.xaxis.set_major_locator(MaxNLocator(nbins=6))
        precision = 1 if column == TARGET else 3
        unit_label = "°C" if column == TARGET else ""
        ax.set(xlabel=LABELS[column], ylabel="Tracts",
               title=f"{value:.{precision}f}{unit_label} · Percentile {percentile:.0f}")
    fig.suptitle(f"Census tract {unit} · {day}\n"
                 f"Compared with {len(city)} measured Long Beach tracts · "
                 f"{tract.valid_fraction:.0%} valid pixels")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, ncols=3, loc="outside lower center")
    fig.savefig(out / "tract_context.png", dpi=150)
    plt.close(fig)


def plot_shortlists(summary, out):
    methods = {"low_ndvi": "Low NDVI rank", NDVI: "Date + NDVI",
               LINEAR: "Date + all (linear)", FOREST: "Date + all (forest)",
               "published_forest": "Published forest"}
    hits = summary.pivot(index="date", columns="method", values="observed_hottest_in_shortlist")
    ax = hits[list(methods)].rename(columns=methods).plot.bar(
        figsize=(9, 4.5), rot=0, color=["#252525", "#415da1", "#a94c15", "#157d78", "#767676"]
    )
    expectation = summary.groupby("date").expected_hits_at_random.mean()
    ax.plot(range(len(expectation)), expectation, color="#333333", linestyle=":", marker=".",
            label="Expected from random selection")
    ax.set(ylabel="Observed hottest tracts captured", xlabel="Landsat observation date",
           title="If a planner could investigate 22 tracts per date", ylim=(0, 22))
    ax.yaxis.set_major_locator(MaxNLocator(nbins=6, integer=True))
    ax.legend(ncols=3, loc="upper center", bbox_to_anchor=(0.5, -0.16), frameon=False)
    ax.figure.savefig(out / "shortlists.png", dpi=150, bbox_inches="tight")
    plt.close(ax.figure)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE / "relationship_results")
    parser.add_argument("--tract", help="Tract GEOID to illustrate. Defaults to a recurring hot tract.")
    parser.add_argument("--date", help="Example observation date (YYYY-MM-DD). Defaults to the latest.")
    args = parser.parse_args()
    out = args.output
    out.mkdir(parents=True, exist_ok=True)

    data_file = Path("results/predictions.parquet")
    oof_file = Path("results/oof_predictions.csv")
    metadata_file = Path("results/run_metadata.json")
    data = pd.read_parquet(data_file).sort_values(["date", "unit_id"])
    metadata = json.loads(metadata_file.read_text())
    predictors = metadata["predictors"]
    seed = metadata["feature_provenance"]["settings"]["seed"]
    assert len(data) == metadata["rows"] and not data.duplicated(["date", "unit_id"]).any()
    context, persistence = describe_tracts(data, predictors, out)

    variants = {f"date_mean_plus_{index}": ("linear", [index]) for index in predictors}
    variants.update({LINEAR: ("linear", predictors), FOREST: ("random_forest", predictors)})
    held = same_date_predictions(data, metadata["spatial_folds"], predictors, seed, variants)
    published = pd.read_csv(oof_file, dtype={"unit_id": str})
    assert set(published.prediction_type) == {"spatial_out_of_fold"}
    published = published.pivot(index=KEYS + ["fold"], columns="model", values=PREDICTED)
    held = held.merge(published.rename(columns=PUBLISHED).reset_index(),
                      on=KEYS + ["fold"], validate="one_to_one")
    held = held.merge(context.drop(columns=TARGET), on=KEYS, validate="one_to_one")
    assert len(held) == len(published) == len(data)
    baselines = {"date_mean": "date_mean", **dict.fromkeys(variants, "date_mean")}
    baselines.update(dict.fromkeys(PUBLISHED.values(), "published_mean"))
    scores = compare_models(held, baselines, out)

    # Guard against changing the shared date-aware method or using a different checked-in run.
    prior = pd.read_csv(HERE / "generated/model_evaluation.csv")
    prior = prior[prior.date.eq("pooled") & prior.model.isin(["date_mean", *variants])]
    new = scores[scores.scope.eq("pooled")].set_index("model")
    np.testing.assert_allclose(new.loc[prior.model, "mae"], prior.mae, atol=1e-10)
    for old, new_name in PUBLISHED.items():
        np.testing.assert_allclose(new.loc[new_name, "mae"], metadata["pooled_oof_metrics"][old]["mae"])

    shortlists = compare_shortlists(held, out)
    gap = inspect_errors(held, out)
    profiles = observed_profiles(held, out)
    dates = sorted(data.date.unique())
    day = args.date or dates[-1]
    # Choose a documented example and keep the result reproducible when several tracts qualify.
    examples = persistence.sort_values(
        ["dates_in_hottest_fifth", "dates_in_lowest_ndvi_fifth",
         "mean_temperature_percentile", "unit_id"], ascending=[False, False, False, True]
    )
    available = context.loc[context.date == day, "unit_id"]
    if available.empty:
        parser.error(f"Date {day} is unavailable. Choose from {', '.join(dates)}.")
    unit = args.tract or examples[examples.unit_id.isin(available)].unit_id.iloc[0]
    if unit not in set(available):
        parser.error(f"Tract {unit} has no accepted data on {day}.")

    plot_tract(context, unit, day, out)
    plot_relationships(profiles, out)
    plot_shortlists(shortlists, out)
    (out / "run_summary.json").write_text(json.dumps({
        "python": platform.python_version(),
        "packages": {name: version(name) for name in
                     ["numpy", "pandas", "scikit-learn", "matplotlib", "scipy", "pyarrow"]},
        "input_sha256": {str(path): sha256(path) for path in [data_file, oof_file, metadata_file]},
        "rows": len(held), "tracts": held.unit_id.nunique(), "dates": dates,
        "folds": held.fold.nunique(), "fit_seed": seed,
        "disagreement_p90_c": gap, "example_tract": unit, "example_date": day,
    }, indent=2) + "\n")
    print(f"Wrote results for {len(held)} observed tracts and dates to {out}")


if __name__ == "__main__":
    main()

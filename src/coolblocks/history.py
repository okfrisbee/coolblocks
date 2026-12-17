"""Summarize measured neighborhood surface heat across sampled summer overpasses."""

import math

import pandas as pd

from coolblocks.environmental import INDICES, TEMPERATURE, tract_context

RELATIVE = "mean_relative_lst_c"
PERCENTILE = "mean_temperature_percentile"
FREQUENCY = "hot_fraction"
MIN_YEAR_DATES = 3
MIN_YEAR_FRACTION = .5
MIN_SUMMARY_YEARS = 2
AVERAGED = (
    RELATIVE, PERCENTILE, FREQUENCY, "mean_pixel_coverage",
    *(f"mean_{index}_percentile" for index in INDICES),
)


def history_context(observations):
    """Compute same-day references before aggregating across years or pairing tracts."""
    normalized = tract_context(observations)
    return normalized.assign(year=normalized.date.str[:4].astype(int))


def annual_history(context, calendar=None):
    """Report raw coverage for each tract/year and mark adequately sampled seasons."""
    if calendar is None:
        calendar = context.drop_duplicates("date").groupby("year").size()
    annual = context.groupby(["unit_id", "year"], as_index=False).agg(
        dates_observed=("date", "size"),
        hot_dates=("hottest_fifth", "sum"),
        mean_relative_lst_c=("above_city_mean_c", "mean"),
        mean_temperature_percentile=(f"{TEMPERATURE}_percentile", "mean"),
        mean_pixel_coverage=("valid_fraction", "mean"),
        **{f"mean_{index}_percentile": (f"{index}_percentile", "mean") for index in INDICES},
    )
    annual["dates_available"] = annual.year.map(calendar)
    annual[FREQUENCY] = annual.hot_dates / annual.dates_observed
    annual["eligible"] = annual.dates_observed.ge(MIN_YEAR_DATES) & annual.dates_observed.ge(
        MIN_YEAR_FRACTION * annual.dates_available
    )
    return annual


def balanced_history(annual):
    """Give each eligible season equal influence and retain all observed date counts."""
    by_tract = annual.groupby("unit_id")
    audit = by_tract[["dates_observed", "hot_dates"]].sum().join(
        by_tract.eligible.sum().rename("years_in_summary")
    )
    included = annual.loc[annual.eligible].groupby("unit_id")
    audit["dates_in_summary"] = included.dates_observed.sum().reindex(audit.index, fill_value=0)
    audit["hot_dates_in_summary"] = included.hot_dates.sum().reindex(audit.index, fill_value=0)
    result = audit.join(included[list(AVERAGED)].mean())
    result.loc[result.years_in_summary.lt(MIN_SUMMARY_YEARS), list(AVERAGED)] = float("nan")
    return result.reset_index()


def paired_history(context, left, right):
    """Compare two tracts on their shared dates with the full same-day city reference."""
    selection = context.loc[context.unit_id.isin([left, right])]
    shared = selection.loc[selection.groupby("date").date.transform("size").eq(2)]
    calendar = context.drop_duplicates("date").groupby("year").size()
    return balanced_history(annual_history(shared, calendar)), shared.date.nunique()


def sensitivity_checks(context):
    """Compare the primary map to alternate weighting, coverage and warm-date assumptions."""
    base = balanced_history(annual_history(context)).set_index("unit_id")[[RELATIVE, FREQUENCY]]
    pooled = context.groupby("unit_id").agg(
        mean_relative_lst_c=("above_city_mean_c", "mean"), hot_fraction=("hottest_fifth", "mean")
    )
    date_means = context.groupby("date")[TEMPERATURE].mean()
    warmer = date_means.nlargest(max(1, math.ceil(len(date_means) * .1))).index
    comparisons = {
        "equal_weight_per_date": pooled,
        "omit_warmest_city_dates": balanced_history(
            annual_history(context.loc[~context.date.isin(warmer)])
        ).set_index("unit_id")[[RELATIVE, FREQUENCY]],
        "dates_with_90_pct_city_coverage": balanced_history(annual_history(context.loc[
            context.represented_tracts_on_date.ge(.90 * context.unit_id.nunique())
        ])).set_index("unit_id")[[RELATIVE, FREQUENCY]],
    }
    rows = []
    for name, comparison in comparisons.items():
        for field in (RELATIVE, FREQUENCY):
            matched = pd.concat([base[field], comparison[field]], axis=1,
                                keys=["primary", "alternative"]).dropna()
            ranks = matched.rank(ascending=False, method="average")
            k = min(20, len(ranks))
            top = [set(matched[column].nlargest(k, keep="all").index) for column in matched]
            rows.append({
                "check": name, "indicator": field, "comparable_tracts": len(matched),
                "spearman": ranks.primary.corr(ranks.alternative) if len(ranks) > 1 else float("nan"),
                "largest_rank_change": (ranks.primary - ranks.alternative).abs().max(),
                "top_20_overlap": len(top[0] & top[1]), "primary_top_count": len(top[0]),
                "alternative_top_count": len(top[1]),
            })
    return pd.DataFrame(rows)

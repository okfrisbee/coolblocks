"""Observed tract comparisons shared by the app and environmental audits."""

import pandas as pd

TEMPERATURE = "observed_lst_celsius"
INDICES = ("ndvi", "ndbi", "ndwi")


def tract_context(observations: pd.DataFrame, predictors=INDICES) -> pd.DataFrame:
    """Add same-date context to accepted observations, with one vote per measured tract."""
    if observations.duplicated(["unit_id", "date"]).any():
        raise ValueError("Expected one accepted observation per tract and date")
    # GEOID breaks ties when selecting an exact number of tracts. Percentiles share ties.
    rows = observations.sort_values(["date", "unit_id"]).reset_index(drop=True)
    by_date = rows.groupby("date")
    columns = [TEMPERATURE, *predictors]
    count = by_date[TEMPERATURE].transform("size")
    ranks = (by_date[columns].rank(method="average") - 0.5).div(count, axis=0) * 100
    rows = rows.join(ranks.add_suffix("_percentile"))
    rows["represented_tracts_on_date"] = count
    rows["above_city_mean_c"] = rows[TEMPERATURE] - by_date[TEMPERATURE].transform("mean")
    rows["hottest_fifth"] = (
        by_date[TEMPERATURE].rank(ascending=False, method="first") <= count // 5
    )
    return rows


def hotspot_recurrence(context: pd.DataFrame) -> pd.DataFrame:
    """Count hot dates and available dates separately. Missing dates enter neither count."""
    return context.groupby("unit_id", as_index=False).agg(
        dates_observed=("date", "size"),
        dates_in_hottest_fifth=("hottest_fifth", "sum"),
    )


def heat_quartile_summary(observations: pd.DataFrame, predictors=INDICES) -> pd.DataFrame:
    """Compare the coolest and hottest quarters independently on each observation date."""
    columns = [*predictors, TEMPERATURE]
    summary = []
    for day, rows in observations.groupby("date"):
        count = len(rows) // 4
        ordered = rows.sort_values([TEMPERATURE, "unit_id"])
        cool = ordered.head(count)[columns].mean()
        hot = ordered.tail(count)[columns].mean()
        for group, means in [("coolest", cool), ("hottest", hot),
                             ("hottest_minus_coolest", hot - cool)]:
            summary.append({"date": day, "group": group, "n": count, **means})
    return pd.DataFrame(summary, columns=["date", "group", "n", *columns])

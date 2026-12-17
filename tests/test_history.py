import pandas as pd
import pytest

from coolblocks.environmental import TEMPERATURE
from coolblocks.history import (
    FREQUENCY,
    RELATIVE,
    annual_history,
    balanced_history,
    history_context,
    paired_history,
)


def test_history_uses_same_date_city_means_and_equal_year_weights():
    rows = []
    for year, count, difference in [(2022, 3, 2), (2023, 6, -4), (2024, 3, 8)]:
        for day in range(1, count + 1):
            rows.append({"unit_id": "a", "date": f"{year}-07-{day:02}", "temp": 40 + difference})
            rows.append({"unit_id": "b", "date": f"{year}-07-{day:02}", "temp": 40 - difference})
            for neighbor in "cde":
                rows.append({"unit_id": neighbor, "date": f"{year}-07-{day:02}", "temp": 40})
    observations = pd.DataFrame(rows).rename(columns={"temp": TEMPERATURE}).assign(
        ndvi=.25, ndbi=0, ndwi=-.1, valid_fraction=.9
    )
    # Tract A has only one of 2024's three city observations.
    observations = observations.loc[~(
        observations.unit_id.eq("a") & observations.date.ge("2024-07-02")
    )]
    context = history_context(observations)
    summary = balanced_history(annual_history(context)).set_index("unit_id")
    assert summary.at["a", RELATIVE] == -1
    assert summary.at["a", FREQUENCY] == .5
    assert summary.at["a", "hot_dates_in_summary"] == 3
    assert summary.at["a", "dates_in_summary"] == 9
    assert summary.at["a", "dates_observed"] == 10
    assert summary.at["a", "years_in_summary"] == 2
    paired, days = paired_history(context, "a", "b")
    assert days == 10
    paired = paired.set_index("unit_id")
    assert paired.at["a", RELATIVE] - paired.at["b", RELATIVE] == pytest.approx(-2)
    assert paired.at["b", "dates_in_summary"] == paired.at["a", "dates_in_summary"]
    assert paired_history(context, "a", "unknown")[0].empty

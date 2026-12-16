"""Verify the app's shared observational statistics against the Increment 1.1/1.2 outputs."""

from pathlib import Path

import pandas as pd
import pytest

from coolblocks.environmental import (
    TEMPERATURE,
    heat_quartile_summary,
    hotspot_recurrence,
    tract_context,
)

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "analysis/environmental_audit"


def test_investigation_statistics_match_bundled_audit():
    data = pd.read_parquet(ROOT / "results/predictions.parquet")
    context = tract_context(data)
    expected = pd.read_csv(AUDIT / "relationship_results/tract_context.csv", dtype={"unit_id": str})
    pd.testing.assert_frame_equal(
        context[expected.columns.intersection(context.columns)].reset_index(drop=True),
        expected[expected.columns.intersection(context.columns)],
    )
    persistence = pd.read_csv(AUDIT / "relationship_results/tract_persistence.csv",
                              dtype={"unit_id": str})
    recurrence = hotspot_recurrence(context)
    pd.testing.assert_frame_equal(recurrence, persistence[recurrence.columns])
    assert recurrence.dates_observed.value_counts().to_dict() == {3: 110, 2: 4}
    pd.testing.assert_frame_equal(
        heat_quartile_summary(data), pd.read_csv(AUDIT / "generated/hot_cool.csv")
    )


def test_heat_ranks_share_ties_and_use_geoid_tie_break_at_cutoff():
    data = pd.DataFrame({
        "unit_id": list("cbade") + ["d"],
        "date": ["first"] * 5 + ["second"],
        TEMPERATURE: [30, 40, 40, 20, 20, 50],
        "ndvi": [0.3, 0.2, 0.3, 0.4, 0.6, 0.8],
        "ndbi": [0] * 6,
        "ndwi": [0] * 6,
    })
    context = tract_context(data)
    first = context[context.date == "first"].set_index("unit_id")
    assert first.loc["a", f"{TEMPERATURE}_percentile"] == first.loc["b", f"{TEMPERATURE}_percentile"]
    assert first.loc["a", f"{TEMPERATURE}_percentile"] == pytest.approx(80)
    assert first.index[first.hottest_fifth].tolist() == ["a"]
    assert first.loc["a", "above_city_mean_c"] == pytest.approx(10)
    assert set(first.ndbi_percentile) == {50}
    assert not context.loc[context.date == "second", "hottest_fifth"].any()
    counts = hotspot_recurrence(context).set_index("unit_id")
    assert counts.loc["d", "dates_observed"] == 2
    assert counts.loc["a", "dates_observed"] == 1
    assert counts.loc["a", "dates_in_hottest_fifth"] == 1
    with pytest.raises(ValueError, match="one accepted observation per tract and date"):
        tract_context(pd.concat([data, data.iloc[[0]]], ignore_index=True))

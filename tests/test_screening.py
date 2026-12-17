from pathlib import Path

import pandas as pd
import pytest

from coolblocks.environmental import TEMPERATURE, tract_context
from coolblocks.history import FREQUENCY, RELATIVE
from coolblocks.prioritization.screening import (
    CRITERIA,
    HISTORICAL_CRITERIA,
    RANK,
    SCORE,
    screen_history,
    screen_tracts,
    shortlist,
)

ROOT = Path(__file__).resolve().parents[1]


def test_screening_weights_and_contributions_use_single_heat_budget():
    data = tract_context(pd.read_parquet(ROOT / "results/predictions.parquet"))
    scored = screen_tracts(data, "2023-07-12", heat_weight=70, current_heat_share=70)
    ranked = scored.loc[scored[RANK].notna()]
    assert len(ranked) == 110
    assert set(scored.loc[scored[RANK].isna(), "missing_criteria"]) == {
        "Observed heat, Vegetation deficit (low NDVI)"
    }
    assert ranked[f"{TEMPERATURE}_weight_pct"].iloc[0] == 49
    assert ranked["recurrence_fraction_weight_pct"].iloc[0] == 21
    assert ranked["vegetation_deficit_weight_pct"].iloc[0] == 30
    for _, row in ranked.iterrows():
        assert row[SCORE] == pytest.approx(sum(row[f"{criterion}_points"] for criterion in CRITERIA))
    assert ranked[SCORE].between(0, 100).all()
    assert len(shortlist(scored, 10)) == 10


def test_recurrence_only_keeps_available_history_and_breaks_ties_by_geoid():
    data = tract_context(pd.read_parquet(ROOT / "results/predictions.parquet"))
    scored = screen_tracts(data, "2023-07-12", heat_weight=100, current_heat_share=0)
    assert scored[RANK].notna().sum() == 114
    assert scored.loc[scored[TEMPERATURE].isna(), "dates_observed"].eq(2).all()
    tied = scored[scored[RANK] == 1]
    assert tied.unit_id.is_monotonic_increasing
    assert len(shortlist(scored, 2)) == 2


def test_no_eligible_rows_still_has_export_columns():
    data = tract_context(pd.read_parquet(ROOT / "results/predictions.parquet"))
    scored = screen_tracts(data, "1990-01-01")
    assert scored[RANK].isna().all()
    assert shortlist(scored, 10).empty
    assert f"{TEMPERATURE}_points" in scored


def test_historical_screen_uses_one_heat_weight_and_retains_uneven_coverage():
    summary = pd.DataFrame({
        "unit_id": ["a", "b", "c"], RELATIVE: [2., 1., None], FREQUENCY: [.6, .4, None],
        "dates_observed": [28, 42, 8],
    })
    canopy = pd.DataFrame({"unit_id": ["a", "b", "c"], "canopy_pct": [9., 3., 2.]})
    scored = screen_history(summary, canopy).set_index("unit_id")
    assert scored.at["a", RANK] == 1 and scored.at["a", SCORE] == 70
    assert scored.at["b", SCORE] == 30
    assert pd.isna(scored.at["c", RANK])
    assert scored.at["c", "dates_observed"] == 8
    assert scored.at["c", "missing_criteria"] == "Historical relative heat, Hotspot recurrence"
    assert sum(scored.at["a", f"{criteria}_weight_pct"] for criteria in HISTORICAL_CRITERIA) == 100
    assert shortlist(screen_history(summary, canopy, heat_weight=0), 1).unit_id.tolist() == ["c"]

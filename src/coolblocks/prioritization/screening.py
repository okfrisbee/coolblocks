"""Exploratory tract screening using observed heat and one vegetation signal."""

import pandas as pd

from coolblocks.environmental import TEMPERATURE, hotspot_recurrence
from coolblocks.history import FREQUENCY, RELATIVE
from coolblocks.prioritization.score import minmax, priority_score

CRITERIA = {
    TEMPERATURE: "Observed heat",
    "recurrence_fraction": "Hotspot recurrence",
    "vegetation_deficit": "Vegetation deficit (low NDVI)",
}
SCORE = "screen_score"
RANK = "screen_rank"
HISTORICAL_CRITERIA = {
    RELATIVE: "Historical relative heat",
    FREQUENCY: "Hotspot recurrence",
    "vegetation_deficit": "Low mapped canopy",
}


def screening_weights(heat_weight, current_heat_share):
    """Divide one heat weight between the current observation and past hot counts."""
    if not 0 <= heat_weight <= 100 or not 0 <= current_heat_share <= 100:
        raise ValueError("Weight controls must be between 0 and 100")
    current = heat_weight * current_heat_share / 100
    return {
        TEMPERATURE: current,
        "recurrence_fraction": heat_weight - current,
        "vegetation_deficit": 100 - heat_weight,
    }


def screen_tracts(context, day, heat_weight=70, current_heat_share=70):
    """Rank complete cases for the selected criteria and retain exclusions with reasons."""
    weights = screening_weights(heat_weight, current_heat_share)
    daily = context.loc[context.date == day, ["unit_id", TEMPERATURE, "ndvi", "valid_fraction"]]
    candidates = hotspot_recurrence(context).merge(daily, on="unit_id", how="outer",
                                                   validate="one_to_one")
    candidates["recurrence_fraction"] = (
        candidates.dates_in_hottest_fifth / candidates.dates_observed
    )
    candidates["vegetation_deficit"] = -candidates.ndvi
    return rank_candidates(candidates, weights, CRITERIA)


def screen_history(summary, physical, heat_weight=70, relative_share=70):
    """Apply the same scoring method to historical heat and independent mapped canopy."""
    shares = screening_weights(heat_weight, relative_share)
    weights = {RELATIVE: shares[TEMPERATURE], FREQUENCY: shares["recurrence_fraction"],
               "vegetation_deficit": shares["vegetation_deficit"]}
    candidates = physical[["unit_id", "canopy_pct"]].merge(
        summary, on="unit_id", how="outer", validate="one_to_one"
    )
    candidates["vegetation_deficit"] = -candidates.canopy_pct
    return rank_candidates(candidates, weights, HISTORICAL_CRITERIA)


def rank_candidates(candidates, weights, labels):
    active = {criterion: weight for criterion, weight in weights.items() if weight}
    missing = candidates[list(active)].isna()
    candidates["missing_criteria"] = missing.apply(
        lambda row: ", ".join(labels[column] for column in active if row[column]), axis=1
    )
    eligible = candidates.loc[~missing.any(axis=1)].copy()
    if eligible.empty:
        scores = eligible.assign(screen_score=pd.Series(dtype=float),
                                 screen_rank=pd.Series(dtype="Int64"))
    else:
        scores = priority_score(eligible, active)
        scores[SCORE] = 100 * scores.priority_score
        scores[RANK] = scores.priority_rank.astype("Int64")
    for criterion, weight in weights.items():
        scores[f"{criterion}_points"] = weight * minmax(scores[criterion]) if weight else 0.0
        candidates[f"{criterion}_weight_pct"] = weight
    score_columns = [SCORE, RANK, *(f"{criterion}_points" for criterion in weights)]
    return candidates.merge(scores[["unit_id", *score_columns]], on="unit_id", how="left",
                            validate="one_to_one").sort_values([RANK, "unit_id"])


def shortlist(ranked, size):
    """Keep exactly the requested budget, breaking score ties by GEOID."""
    return ranked.loc[ranked[RANK].notna()].head(size)

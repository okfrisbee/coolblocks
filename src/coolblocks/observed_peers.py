"""Find measured same-date peers for an observational land-cover comparison."""

import pandas as pd

from coolblocks.environmental import TEMPERATURE

CANOPY = "canopy_pct"
IMPERVIOUS = "impervious_pct"
COAST = "marine_distance_km"
MORE_CANOPY = "More mapped canopy"
LESS_IMPERVIOUS = "Less mapped impervious cover"
PEER_RULES = {
    MORE_CANOPY: (CANOPY, 2, IMPERVIOUS, 10),
    LESS_IMPERVIOUS: (IMPERVIOUS, -5, CANOPY, 3),
}
COAST_TOLERANCE_KM = 2


def measured_profiles(context: pd.DataFrame, observations: pd.DataFrame) -> pd.DataFrame:
    """Pair complete mapped context with accepted measurements from the selected date."""
    return context.merge(
        observations[["unit_id", TEMPERATURE]], on="unit_id", validate="one_to_one"
    ).dropna(subset=[CANOPY, IMPERVIOUS, COAST, TEMPERATURE]).set_index("unit_id")


def observed_peers(profiles: pd.DataFrame, reference: str, comparison: str) -> pd.DataFrame:
    """Return up to three matches, ranked by distance on the two screening variables."""
    if reference not in profiles.index:
        return profiles.iloc[:0]
    target, change, match, tolerance = PEER_RULES[comparison]
    cover = profiles[[CANOPY, IMPERVIOUS, COAST]]
    delta = cover.subtract(cover.loc[reference])
    contrast = delta[target].ge(change) if change > 0 else delta[target].le(change)
    eligible = contrast & delta[match].abs().le(tolerance)
    eligible &= delta[COAST].abs().le(COAST_TOLERANCE_KM)
    distance = (delta[match] / tolerance) ** 2 + (delta[COAST] / COAST_TOLERANCE_KM) ** 2
    return profiles.assign(distance=distance).loc[eligible].sort_values(
        ["distance", "unit_id"]
    ).head(3).drop(columns="distance")

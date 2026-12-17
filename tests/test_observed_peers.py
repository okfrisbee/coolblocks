import pandas as pd

from coolblocks.observed_peers import (
    CANOPY,
    COAST,
    IMPERVIOUS,
    LESS_IMPERVIOUS,
    MORE_CANOPY,
    TEMPERATURE,
    measured_profiles,
    observed_peers,
)


def test_peer_rules_use_observed_rows_and_match_on_other_cover_and_coast():
    context = pd.DataFrame(
        [
            ("a", 3, 70, 3),
            ("b", 5, 70, 3),
            ("d", 7, 70, 3),
            ("c", 6, 70, 3),
            ("e", 7, 80, 5),
            ("f", 10, 82, 3),
            ("g", 10, 70, 5.1),
            ("h", 8, 70, 3),  # Unobserved.
            ("i", 7, 70, 3),  # Invalid measurement.
            ("j", 2, 65, 4),
            ("k", 7, 60, 3),
            ("l", 2, 60, 6),
        ],
        columns=["unit_id", CANOPY, IMPERVIOUS, COAST],
    )
    observations = pd.DataFrame({
        "unit_id": list("abcdefgijkl"),
        TEMPERATURE: [40, 42, 39, 38, 40, 38, 39, None, 37, 35, 34],
    })
    profiles = measured_profiles(context, observations)
    assert observed_peers(profiles, "a", MORE_CANOPY).index.tolist() == ["b", "c", "d"]
    assert observed_peers(profiles, "a", LESS_IMPERVIOUS)[TEMPERATURE].to_dict() == {"j": 37}
    assert observed_peers(profiles, "f", MORE_CANOPY).empty
    assert observed_peers(profiles, "h", MORE_CANOPY).empty

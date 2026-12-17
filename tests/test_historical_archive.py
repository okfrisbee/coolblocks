import gzip
import json
from pathlib import Path

import pandas as pd

from coolblocks.data.download import sha256
from coolblocks.data.historical import choose_observations


def test_overlapping_scenes_count_once_and_sparse_date_not_published():
    tracts = pd.DataFrame({"unit_id": list("abcd")})
    candidates = pd.DataFrame({"date": ["2022-06-01", "2022-06-09", "2022-06-17"]})
    coverage = pd.DataFrame(
        [
            ("2022-06-01", "a", "tile-a", True, .89),
            ("2022-06-01", "a", "tile-b", True, .95),
            ("2022-06-01", "b", "tile-b", True, .60),
            ("2022-06-01", "c", "tile-a", False, .25),
            ("2022-06-01", "c", "tile-b", True, .65),
            ("2022-06-09", "a", "tile-c", True, .81),
            ("2022-06-09", "b", "tile-c", True, .94),
        ],
        columns=["date", "unit_id", "scene_id", "accepted", "valid_fraction"],
    )
    features = coverage.loc[coverage.accepted].drop(columns="accepted").assign(lst_celsius=40.)
    rows, audit, dates = choose_observations(features, coverage, tracts, candidates)
    assert rows.set_index("unit_id").scene_id.to_dict() == dict.fromkeys("abc", "tile-b")
    assert dates.tracts_passing.tolist() == [3, 2, 0]
    assert dates.accepted.tolist() == [True, False, False]
    assert audit.status.value_counts().to_dict() == {
        "no_qualifying_scene_processed": 7, "accepted": 3, "insufficient_city_coverage": 2,
    }


def test_released_archive_reconciles_all_candidates_and_tracts():
    release = Path("data/historical")
    provenance = json.loads((release / "provenance.json").read_text())
    catalog = json.loads(gzip.decompress((release / "catalog.json.gz").read_bytes()))
    assert sha256(release / "catalog.json.gz") == provenance["catalog_sha256"]
    tables = {}
    for name, metadata in provenance["tables"].items():
        assert sha256(release / name) == metadata["sha256"]
        tables[name] = pd.read_csv(release / name, dtype={"unit_id": str})
        assert len(tables[name]) == metadata["rows"]
    scenes, dates = tables["scenes.csv"], tables["dates.csv"]
    coverage, observations = tables["coverage.csv"], tables["observations.csv"]
    assert set(scenes.scene_id) == {item["id"] for item in catalog}
    assert set(scenes.date) == set(dates.date)
    assert set(observations.date) == set(dates.loc[dates.accepted, "date"])
    assert not coverage.duplicated(["unit_id", "date"]).any()
    assert not observations.duplicated(["unit_id", "date"]).any()
    assert len(coverage) == 114 * len(dates)
    accepted = coverage.loc[coverage.status.eq("accepted"), ["unit_id", "date", "scene_id"]]
    pd.testing.assert_frame_equal(accepted.reset_index(drop=True), observations[accepted.columns])
    assert observations.valid_fraction.ge(.5).all() and observations.valid_pixels.ge(30).all()
    assert len(scenes) == 154 and len(dates) == 82 and len(observations) == 5608
    assert set(tables["weather.csv"].scene_id) == set(observations.scene_id)
    assert tables["weather.csv"].minutes_before_overpass.dropna().between(0, 75).all()

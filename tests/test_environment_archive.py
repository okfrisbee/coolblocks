import hashlib
import json
from pathlib import Path

import geopandas as gpd
import pandas as pd

from coolblocks.data.environment_archive import coverage_url, noaa_value

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "data/environment"


def test_archive_matches_pilot_geography_and_real_overpass_keys():
    units = gpd.read_file(ROOT / "data/processed/units.geojson")
    tracts = pd.read_csv(ARCHIVE / "tract_context.csv", dtype={"unit_id": str})
    assert set(tracts.unit_id) == set(units.unit_id)
    assert tracts.unit_id.is_unique
    for column in ("canopy_pct", "impervious_pct"):
        assert tracts[column].between(0, 100).all()
        assert (tracts[f"{column}_valid_pixels"] <= tracts[f"{column}_land_pixels"]).all()
    assert tracts.marine_distance_km.ge(0).all()
    assert tracts.svi_us_rank.dropna().between(0, 1).all()
    assert tracts.svi_us_rank.isna().sum() == 5
    pilot = pd.read_parquet(ROOT / "results/predictions.parquet")
    supplemental = pd.read_csv(ARCHIVE / "additional_observations.csv", dtype={"unit_id": str})
    assert len(supplemental) == 670
    assert not supplemental.duplicated(["unit_id", "date"]).any()
    assert set(pilot.date).isdisjoint(supplemental.date)
    assert supplemental.valid_fraction.between(0.5, 1).all()
    weather = pd.read_csv(ARCHIVE / "overpass_weather.csv")
    assert set(weather.scene_id) == set(pilot.scene_id) | set(supplemental.scene_id)
    assert weather.minutes_before_overpass.between(0, 75).all()
    assert weather.airport_air_c.notna().all()
    assert weather.airport_wind_ms.isna().sum() == 1
    manifest = json.loads((ARCHIVE / "provenance.json").read_text())
    for name, metadata in manifest["tables"].items():
        assert hashlib.sha256((ARCHIVE / name).read_bytes()).hexdigest() == metadata["sha256"]
        assert len(pd.read_csv(ARCHIVE / name)) == metadata["rows"]


def test_raster_request_has_exact_year_and_noaa_rejects_bad_or_missing_values():
    url = coverage_url("NLCD-Tree-Canopy-Native", [-2027800, 1421950, -2009450, 1438950])
    assert "time=2023-01-01T00%3A00%3A00.000Z" in url
    sample = pd.Series(["+0250,5", "+9999,1", "+0020,2", ""])
    values = noaa_value(sample, 0, 1, 9999)
    assert values.iloc[0] == 25
    assert values.iloc[1:].isna().all()

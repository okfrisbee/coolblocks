import json

import geopandas as gpd
from shapely.geometry import Point, shape

from coolblocks.cartography import BASEMAP, RAMPS, basemap_geometry, palette
from coolblocks.data.download import sha256


def test_bundled_context_covers_study_area_and_respects_municipal_holes():
    base = basemap_geometry()
    city = shape(base["city"])
    mask = shape(base["outside"])
    assert city.is_valid and mask.is_valid
    assert city.intersection(mask).area < 1e-12
    for polygon in mask.geoms:
        if polygon.area < .001:
            assert not city.covers(polygon.representative_point())
    assert mask.covers(Point(-118.17032, 33.8032))  # Signal Hill
    assert city.covers(Point(-118.189, 33.787))
    units = gpd.read_file(BASEMAP.parents[1] / "processed/units.geojson")
    assert city.symmetric_difference(units.geometry.union_all()).area < 1e-9
    assert shape(base["water"]).covers(Point(-118.166, 33.729))
    provenance = json.loads(BASEMAP.with_name("provenance.json").read_text())
    assert sha256(BASEMAP) == provenance["output_sha256"]


def test_light_and_dark_palettes_share_corresponding_bins():
    for name, (light, dark) in RAMPS.items():
        assert len(light.split()) == len(dark.split()) == len(palette(name))

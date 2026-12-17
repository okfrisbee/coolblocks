"""Build the small offline basemap from cached 2023 U.S. Census geography."""

import json
from pathlib import Path

import geopandas as gpd
from shapely import line_merge, transform
from shapely.geometry import box, mapping

from coolblocks.data.download import sha256
from coolblocks.data.environment_archive import fetch

ROOT = Path("data/raw/cartography")
OUTPUT = Path("data/cartography")
EXTENT = box(-118.55, 33.47, -117.72, 34.19)
SOURCES = {
    "place.zip": "https://www2.census.gov/geo/tiger/GENZ2023/shp/cb_2023_06_place_500k.zip",
    "tl_2023_06_prisecroads.zip":
        "https://www2.census.gov/geo/tiger/TIGER2023/PRISECROADS/tl_2023_06_prisecroads.zip",
    **{f"tl_2023_{county}_areawater.zip":
       f"https://www2.census.gov/geo/tiger/TIGER2023/AREAWATER/tl_2023_{county}_areawater.zip"
       for county in ("06037", "06059")},
}
LABELS = ("Carson", "Compton", "Lakewood", "Bellflower", "Seal Beach", "Signal Hill",
          "Los Alamitos", "Paramount", "Long Beach")


def read(name, columns):
    return gpd.read_file(ROOT / name, columns=columns, bbox=EXTENT.bounds).to_crs(4326)


def main():
    fetch(ROOT, SOURCES)
    places = read("place.zip", ["GEOID", "NAME"])
    city = places.loc[places.GEOID.eq("0643000")].geometry.item()
    # Keep the municipal geometry intact, including the Signal Hill holes.
    outside = EXTENT.difference(city)
    water = [
        read(name, ["MTFCC"]).query('MTFCC in ["H2051", "H2053", "H3010"]').geometry.union_all()
        for name in SOURCES if name.endswith("areawater.zip")
    ]
    roads = read("tl_2023_06_prisecroads.zip", ["MTFCC", "RTTYP"])
    highways = roads.loc[roads.MTFCC.eq("S1100") & roads.RTTYP.isin(["I", "S"])]
    lines = line_merge(highways.geometry.union_all().intersection(EXTENT)).simplify(.00020)
    labels = places.loc[places.NAME.isin(LABELS)].sort_values("NAME")
    points = labels.geometry.representative_point()
    hydro = water[0].union(water[1])
    result = {
        "city": mapping(city), "outside": mapping(outside),
        "water": mapping(transform(hydro.intersection(EXTENT).simplify(.00012),
                                   lambda coordinates: coordinates.round(5))),
        "city_water": mapping(transform(hydro.intersection(city).simplify(.00012),
                                        lambda coordinates: coordinates.round(5))),
        "roads": mapping(transform(lines, lambda coordinates: coordinates.round(5))),
        "labels": [[name, round(point.y, 5), round(point.x, 5)]
                   for name, point in zip(labels.NAME, points, strict=True)],
    }
    OUTPUT.mkdir(parents=True, exist_ok=True)
    target = OUTPUT / "long-beach.json"
    target.write_text(json.dumps(result, separators=(",", ":")) + "\n")
    (OUTPUT / "provenance.json").write_text(json.dumps({
        "sources": {name: {"url": url, "sha256": sha256(ROOT / name)} for name, url in SOURCES.items()},
        "output_sha256": sha256(target),
    }, indent=2) + "\n")


if __name__ == "__main__":
    main()

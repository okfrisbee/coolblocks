"""Discover, cache, validate and publish a city-window Landsat history."""

import argparse
import gzip
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pystac
import rasterio
from pystac_client import Client
from shapely.geometry import shape

from coolblocks.config import load_config
from coolblocks.data.download import BANDS, STAC_URL, cache_scene, sha256
from coolblocks.data.environment_archive import (
    STATION,
    fetch,
    match_overpass_weather,
    overpass_weather,
)
from coolblocks.environmental import TEMPERATURE
from coolblocks.features.build import scene_features

YEARS = range(2022, 2027)
COLLECTION = "landsat-c2-l2"
PLATFORMS = {"landsat-8", "landsat-9"}
UNITS_PATH = Path("data/processed/units.geojson")
MIN_CITY_COVERAGE = .75
MIN_FOOTPRINT = .75
RAW = Path("data/raw/historical")
OUTPUT = Path("data/historical")
RELEASE_CATALOG = OUTPUT / "catalog.json.gz"


def write_json(path, data):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, sort_keys=True) + "\n")
    temporary.replace(path)


def discover(bounds, snapshot, refresh):
    if RELEASE_CATALOG.exists() and not snapshot.exists() and not refresh:
        snapshot.write_bytes(gzip.decompress(RELEASE_CATALOG.read_bytes()))
    if snapshot.exists() and not refresh:
        return [pystac.Item.from_dict(item) for item in json.loads(snapshot.read_text())]
    catalog = Client.open(STAC_URL)
    found = {
        item.id: item for year in YEARS for item in catalog.search(
            collections=[COLLECTION], bbox=list(bounds),
            datetime=f"{year}-06-01T00:00:00Z/{year}-09-30T23:59:59Z", method="GET",
        ).items() if item.properties["platform"] in PLATFORMS
    }
    if not found:
        raise ValueError("The catalog returned no Landsat 8 or 9 scenes")
    items = sorted(found.values(), key=lambda item: (item.datetime, item.id))
    write_json(snapshot, [item.to_dict() for item in items])
    return items


def prepare_scene(item, raw, bounds, tracts, settings, refresh):
    checkpoint = raw / item.id / "report.json"
    if checkpoint.exists() and not refresh:
        result = json.loads(checkpoint.read_text())
        if result["settings"] == settings:
            return result
    # Small COG range reads with bounded timeout. Keep successful bands on transient failure.
    with rasterio.Env(GDAL_HTTP_TIMEOUT="25", GDAL_HTTP_MAX_RETRY="2", GDAL_HTTP_RETRY_DELAY="2"):
        source = cache_scene(item, raw, bounds)
    features, coverage = scene_features(raw, source, tracts, settings["quality"])
    result = {"source": source, "features": features, "coverage": coverage, "settings": settings}
    write_json(checkpoint, result)
    return result


def candidate_status(item, footprint):
    if "_L2SP_" not in item.id or set(BANDS).difference(item.assets):
        return "missing_surface_temperature_or_required_band"
    if not item.id.endswith("_T1"):
        return "excluded_non_tier_1_geolocation"
    if footprint < MIN_FOOTPRINT:
        return "insufficient_city_footprint"
    return "processed"


def choose_observations(features, coverage, tracts, candidates):
    # Neighboring WRS rows in Long Beach overlap on the same pass. Prefer valid coverage.
    best = coverage.sort_values(
        ["date", "unit_id", "accepted", "valid_fraction", "scene_id"],
        ascending=[True, True, False, False, True],
    ).drop_duplicates(["date", "unit_id"])
    grid = pd.MultiIndex.from_product(
        [sorted(candidates.date.unique()), sorted(tracts.unit_id)], names=["date", "unit_id"]
    ).to_frame(index=False)
    best = grid.merge(best, on=["date", "unit_id"], how="left", validate="one_to_one")
    best["passes_tract_quality"] = best.pop("accepted").eq(True)
    by_day = best.groupby("date", as_index=False)["passes_tract_quality"].sum().rename(
        columns={"passes_tract_quality": "tracts_passing"}
    )
    by_day["tracts_total"] = len(tracts)
    by_day["accepted"] = by_day.tracts_passing.ge(MIN_CITY_COVERAGE * len(tracts))
    best = best.merge(by_day[["date", "accepted"]], on="date", validate="many_to_one")
    best["status"] = "accepted"
    best.loc[~best.passes_tract_quality, "status"] = "insufficient_valid_tract_pixels"
    best.loc[best.passes_tract_quality & ~best.accepted, "status"] = "insufficient_city_coverage"
    best.loc[best.scene_id.isna(), "status"] = "no_qualifying_scene_processed"
    selected = best.loc[best.status.eq("accepted"), ["date", "unit_id", "scene_id"]]
    rows = selected.merge(features, on=["date", "unit_id", "scene_id"], validate="one_to_one")
    context = ["date", "unit_id", "scene_id"]
    counts = ["total_pixels", "valid_fraction", "valid_pixels"]
    rows = rows.rename(columns={"lst_celsius": TEMPERATURE}).reindex(
        columns=[*context, TEMPERATURE, "ndbi", "ndvi", "ndwi", *counts]
    )
    audit = best.reindex(columns=[*context, *counts, "passes_tract_quality", "accepted", "status"])
    return rows, audit, by_day


def historical_weather(acquisitions, raw):
    """Match NOAA or an explicitly identified gap-filling report from the same station."""
    noaa = Path("data/raw/environment")
    audit, available = {}, []
    for year in range(2022, 2025):
        name = f"weather{year}.csv"
        url = f"https://noaa-global-hourly-pds.s3.amazonaws.com/{year}/{STATION}.csv"
        try:
            fetch(noaa, {name: url})
            audit[name] = {"url": url, "sha256": sha256(noaa / name)}
            available.append(year)
        except OSError as error:
            audit[name] = {"url": url, "error_type": type(error).__name__}
    empty = pd.DataFrame({"weather_utc": pd.to_datetime([], utc=True),
                          "airport_air_c": [], "airport_dew_c": [], "airport_wind_ms": []})
    weather = (overpass_weather(acquisitions, noaa, available) if available else
               match_overpass_weather(acquisitions, empty))
    weather["weather_source"] = "NOAA Global Hourly"
    weather.loc[weather.airport_air_c.isna(), "weather_source"] = ""
    station = "USW00023129"
    fields = {"temperature": "airport_air_c", "dew_point_temperature": "airport_dew_c",
              "wind_speed": "airport_wind_ms"}
    columns = ["STATION", "DATE", *fields, *(f"{field}_Quality_Code" for field in fields)]
    for year, missing in weather.loc[weather.airport_air_c.isna()].groupby(weather.overpass_utc.dt.year):
        name = f"weather_ghcnh_{year}.parquet"
        url = ("https://noaa-ghcnh-pds.s3.amazonaws.com/hourly/access/by-year/"
               f"{year}/parquet/GHCNh_{station}_{year}.parquet")
        try:
            fetch(raw, {name: url})
            source = pd.read_parquet(raw / name, columns=columns)
            if set(source.STATION) != {station}:
                raise ValueError("Unexpected station or empty airport source")
            reports = pd.DataFrame({"weather_utc": pd.to_datetime(source.DATE, utc=True)})
            for field, column in fields.items():
                quality = source[f"{field}_Quality_Code"]
                reports[column] = source[field].where(quality.isna() | quality.isin(["1", "5"]))
            scene_ids = set(missing.scene_id)
            match = match_overpass_weather(
                [item for item in acquisitions if item["id"] in scene_ids], reports
            ).set_index("scene_id")
            match = match.loc[match.airport_air_c.notna()]
            match["weather_source"] = "NOAA GHCN-hourly"
            weather = weather.set_index("scene_id")
            weather.update(match)
            weather = weather.reset_index()
            audit[name] = {"url": url, "sha256": sha256(raw / name)}
        except (OSError, ValueError) as error:
            audit[name] = {"url": url, "error_type": type(error).__name__}
    return weather, audit


def build(raw, output, refresh_catalog=False, rebuild=False, workers=5):
    raw.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    tracts = gpd.read_file(UNITS_PATH)
    city = tracts.geometry.union_all()
    bounds = tracts.total_bounds
    snapshot = raw / "catalog.json"
    items = discover(bounds, snapshot, refresh_catalog)
    settings = {"quality": load_config("configs/config.yaml")["features"],
                "geometry_sha256": sha256(UNITS_PATH),
                "aggregation_sha256": sha256(Path(__file__).parents[1] / "features/build.py")}

    def process(item):
        footprint = shape(item.geometry).intersection(city).area / city.area
        status = candidate_status(item, footprint)
        report = {"scene_id": item.id, "date": item.datetime.date().isoformat(),
                  "overpass_utc": item.datetime.isoformat(), "footprint_fraction": footprint,
                  "status": status, "tracts_passing": 0, "error_type": ""}
        result = None
        if status == "processed":
            try:
                result = prepare_scene(item, raw, bounds, tracts, settings, rebuild)
                report["tracts_passing"] = len(result["features"])
            except (OSError, ValueError, RuntimeError) as error:
                report.update(status="processing_failure", error_type=type(error).__name__)
                # Report the exception class without printing signed raster URLs.
        print(f'{item.id}: {report["status"]} ({report["tracts_passing"]} tracts)', flush=True)
        return report, result

    with ThreadPoolExecutor(max_workers=workers) as pool:
        reports = list(pool.map(process, items))
    candidates = pd.DataFrame([report for report, _ in reports])
    candidates.to_csv(output / "scenes.csv", index=False, float_format="%.8g")
    successes = [result for _, result in reports if result is not None]
    if not successes:
        raise ValueError("No Landsat scenes were processed. See scenes.csv for outcomes")
    features = pd.DataFrame([row for result in successes for row in result["features"]])
    coverage = pd.DataFrame([row for result in successes for row in result["coverage"]])
    rows, coverage, dates = choose_observations(features, coverage, tracts, candidates)
    sources = [result["source"] for result in successes]
    used = set(rows.scene_id)
    candidates["observations_selected"] = (
        candidates.scene_id.map(rows.scene_id.value_counts()).fillna(0).astype(int)
    )
    unused = candidates.status.eq("processed") & ~candidates.scene_id.isin(used)
    accepted_days = set(dates.loc[dates.accepted, "date"])
    candidates.loc[unused, "status"] = "insufficient_city_coverage"
    candidates.loc[unused & candidates.date.isin(accepted_days), "status"] = "overlapping_scene"
    candidates.loc[unused & candidates.tracts_passing.eq(0), "status"] = "no_tract_passed"
    candidates.loc[candidates.scene_id.isin(used), "status"] = "used"

    acquisitions = [source for source in sources if source["id"] in used]
    weather, weather_audit = historical_weather(acquisitions, raw)
    tables = {"observations.csv": rows, "coverage.csv": coverage, "scenes.csv": candidates,
              "dates.csv": dates, "weather.csv": weather}
    for name, frame in tables.items():
        frame.to_csv(output / name, index=False, float_format="%.8g")
    (output / "catalog.json.gz").write_bytes(gzip.compress(snapshot.read_bytes(), mtime=0))
    write_json(output / "provenance.json", {
        "catalog": STAC_URL, "collection": COLLECTION, "years": list(YEARS),
        "months": [6, 7, 8, 9], "geometry_sha256": settings["geometry_sha256"],
        "catalog_sha256": sha256(output / "catalog.json.gz"),
        "min_city_coverage": MIN_CITY_COVERAGE, "min_footprint": MIN_FOOTPRINT,
        "sources": {source["id"]: {
            asset["band"]: {"href": asset["source_url"], "sha256": asset["sha256"]}
            for asset in source["assets"]
        } for source in sources},
        "weather_sources": weather_audit,
        "tables": {name: {"rows": len(frame), "sha256": sha256(output / name)}
                   for name, frame in tables.items()},
    })
    print(f"Published {len(rows)} observations on {rows.date.nunique()} dates", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=RAW)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--refresh-catalog", action="store_true")
    parser.add_argument("--rebuild", action="store_true", help="Recompute features from cached bands")
    parser.add_argument("--workers", type=int, default=5)
    args = parser.parse_args()
    build(args.raw, args.output, args.refresh_catalog, args.rebuild, args.workers)


if __name__ == "__main__":
    main()

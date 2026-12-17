"""Build small, source-traceable environmental extracts for the Long Beach pilot."""

import argparse
import json
import shutil
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import geometry_mask

from coolblocks.data.download import sha256
from coolblocks.environmental import TEMPERATURE

YEAR = 2023
STATION = "72297023129"
RASTERS = {
    "canopy_pct": "NLCD-Tree-Canopy-Native",
    "impervious_pct": "Fractional-Impervious-Surface-Native",
}
COAST_CODES = {"H2051", "H2053"}  # TIGER bays/estuaries and sea/ocean
WATER_COUNTIES = ("06037", "06059")
WEATHER_YEARS = (2022, 2023, 2024)


def coverage_url(layer, projected_bounds):
    """Request one native-grid window and one annual MRLC time slice."""
    # Both sources have 30 m cell edges at a 15 m offset from the CRS origin.
    bounds = np.asarray(projected_bounds)
    west, south = np.floor((bounds[:2] - 15) / 30) * 30 - 15
    east, north = np.ceil((bounds[2:] - 15) / 30) * 30 + 45
    stem = f"mrlc_{layer}_conus_year_data"
    query = urlencode({
        "service": "WCS", "version": "1.0.0", "request": "GetCoverage",
        "coverage": f"{stem}:{layer}_conus_year_data",
        "bbox": ",".join(f"{coord:.0f}" for coord in (west, south, east, north)),
        "crs": "EPSG:5070", "resx": 30, "resy": 30, "time": f"{YEAR}-01-01T00:00:00.000Z",
        "format": "GeoTIFF",
    })
    return f"https://www.mrlc.gov/geoserver/{stem}/wcs?{query}"


def sources_for(units):
    bounds = units.to_crs(5070).total_bounds
    sources = {f"{name}.tif": coverage_url(layer, bounds) for name, layer in RASTERS.items()}
    for county in WATER_COUNTIES:
        filename = f"tl_2023_{county}_areawater.zip"
        sources[filename] = f"https://www2.census.gov/geo/tiger/TIGER2023/AREAWATER/{filename}"
    for year in WEATHER_YEARS:
        sources[f"weather{year}.csv"] = f"https://noaa-global-hourly-pds.s3.amazonaws.com/{year}/{STATION}.csv"
    sources["svi-national.csv"] = "https://svi.cdc.gov/Documents/Data/2022/csv/states/SVI_2022_US.csv"
    return sources


def fetch(raw, sources):
    raw.mkdir(parents=True, exist_ok=True)
    for name, url in sources.items():
        target = raw / name
        if not target.exists():
            print(f"Fetching {name}", flush=True)
            temporary = target.with_suffix(".part")
            with urlopen(url, timeout=90) as response, temporary.open("wb") as out:
                shutil.copyfileobj(response, out)
            temporary.replace(target)


def raster_profile(units, water, path, column):
    """Summarize native 0–100 percent pixels over mapped land inside clipped tracts."""
    with rasterio.open(path) as raster:
        if (raster.crs != rasterio.crs.CRS.from_epsg(5070)
                or not np.allclose(raster.res, (30, 30), rtol=0, atol=0.0001)
                or raster.count != 1):
            raise ValueError(f"Unexpected native grid in {path}")
        values = raster.read(1, masked=True)
        good = ~np.ma.getmaskarray(values) & (values.data >= 0) & (values.data <= 100)
        shape = values.shape
        land = geometry_mask(water.to_crs(raster.crs).geometry, shape, raster.transform)
        result = []
        for unit in units.to_crs(raster.crs).itertuples():
            footprint = geometry_mask([unit.geometry], shape, raster.transform, invert=True)
            land_cells = footprint & land
            valid = land_cells & good
            count, total = int(valid.sum()), int(land_cells.sum())
            coverage = count / total if total else np.nan
            estimate = float(values.data[valid].mean()) if count >= 20 and coverage >= 0.5 else np.nan
            result.append({
                "unit_id": unit.unit_id, column: estimate,
                f"{column}_valid_pixels": count, f"{column}_land_pixels": total,
            })
    return pd.DataFrame(result)


def tract_profile(units, raw):
    counties = [
        gpd.read_file(raw / f"tl_2023_{county}_areawater.zip", bbox=tuple(units.total_bounds))
        .to_crs(units.crs)
        for county in WATER_COUNTIES
    ]
    water = gpd.GeoDataFrame(pd.concat(counties, ignore_index=True), crs=units.crs)
    result = units[["unit_id"]].copy()
    for name in RASTERS:
        result = result.merge(raster_profile(units, water, raw / f"{name}.tif", name),
                              on="unit_id", validate="one_to_one")
    local_water = water.to_crs(26911)
    ocean_and_bay = local_water.loc[local_water.MTFCC.isin(COAST_CODES)].union_all()
    if ocean_and_bay.is_empty:
        raise ValueError("No mapped ocean or bay water in the county extracts")
    mapped_land = units.to_crs(26911).geometry.difference(local_water.union_all())
    points = mapped_land.loc[~mapped_land.is_empty].representative_point()
    result["marine_distance_km"] = points.distance(ocean_and_bay) / 1000
    svi = pd.read_csv(raw / "svi-national.csv", dtype={"FIPS": str}, usecols=["FIPS", "RPL_THEMES"])
    svi = svi.rename(columns={"FIPS": "unit_id", "RPL_THEMES": "svi_us_rank"})
    svi["svi_us_rank"] = svi.svi_us_rank.where(svi.svi_us_rank.between(0, 1))
    return result.merge(svi, how="left", on="unit_id", validate="one_to_one")


def noaa_value(field, value_index, quality_index, sentinel):
    code = field.str.split(",")
    value = pd.to_numeric(code.str[value_index], errors="coerce")
    return value.where(code.str[quality_index].isin(["1", "5"]) & value.abs().ne(sentinel)) / 10


def overpass_weather(scenes, raw, years=WEATHER_YEARS):
    """Match the last QC-passed station temperature at or before each overpass."""
    airport = pd.concat([
        pd.read_csv(raw / f"weather{year}.csv", dtype={"STATION": str},
                    usecols=["STATION", "DATE", "TMP", "DEW", "WND"])
        for year in years
    ], ignore_index=True)
    if set(airport.STATION) != {STATION}:
        raise ValueError("Unexpected airport station in source CSV")
    readings = airport.assign(
        weather_utc=pd.to_datetime(airport.DATE, format="mixed", utc=True),
        airport_air_c=noaa_value(airport.TMP, 0, 1, 9999),
        airport_dew_c=noaa_value(airport.DEW, 0, 1, 9999),
        airport_wind_ms=noaa_value(airport.WND, 3, 4, 9999),
    )
    return match_overpass_weather(scenes, readings)


def match_overpass_weather(scenes, readings):
    """Join the most recent station report from the 75 minutes before an acquisition."""
    readings = readings.dropna(subset=["airport_air_c"]).copy()
    # The archive can repeat a report time. Prefer a report with additional valid fields.
    readings["available_fields"] = readings[["airport_dew_c", "airport_wind_ms"]].notna().sum(axis=1)
    readings = readings.sort_values(["weather_utc", "available_fields"], kind="stable")
    acquisitions = pd.DataFrame({
        "scene_id": [s["id"] for s in scenes],
        "overpass_utc": pd.to_datetime([s["datetime"] for s in scenes], format="mixed", utc=True),
    }).sort_values("overpass_utc")
    matched = pd.merge_asof(
        acquisitions, readings[["weather_utc", "airport_air_c", "airport_dew_c", "airport_wind_ms"]],
        left_on="overpass_utc", right_on="weather_utc", tolerance=pd.Timedelta(minutes=75),
        direction="backward",
    )
    matched.insert(1, "date", matched.overpass_utc.dt.strftime("%Y-%m-%d"))
    matched["minutes_before_overpass"] = (matched.overpass_utc - matched.weather_utc).dt.total_seconds() / 60
    return matched


def build(raw, output, features_dir):
    unit_file = Path("data/processed/units.geojson")
    units = gpd.read_file(unit_file).sort_values("unit_id").reset_index(drop=True)
    sources = sources_for(units)
    fetch(raw, sources)
    supplemental = pd.read_parquet(features_dir / "features.parquet").rename(
        columns={"lst_celsius": TEMPERATURE}
    )
    if not set(supplemental.unit_id).issubset(set(units.unit_id)):
        raise ValueError("Supplemental scene geometry does not match bundled tract IDs")
    research_metadata = json.loads((features_dir / "feature_metadata.json").read_text())
    if research_metadata["features_sha256"] != sha256(features_dir / "features.parquet"):
        raise ValueError("Supplemental feature checksum does not match its build metadata")
    research_manifest = research_metadata["source_manifest"]
    pilot = json.loads(Path("results/run_metadata.json").read_text())["feature_provenance"]
    scenes = pilot["source_manifest"]["scenes"] + research_manifest["scenes"]
    output.mkdir(parents=True, exist_ok=True)
    tables = {
        "tract_context.csv": tract_profile(units, raw),
        "overpass_weather.csv": overpass_weather(scenes, raw),
        "additional_observations.csv": supplemental.sort_values(["date", "unit_id"]),
    }
    for name, frame in tables.items():
        frame.to_csv(output / name, index=False, float_format="%.8g")
    manifest = {
        "source_assets": {name: {"url": url, "sha256": sha256(raw / name)}
                          for name, url in sources.items()},
        "unit_geometry_sha256": sha256(unit_file),
        "canonical_predictions_sha256": sha256(Path("results/predictions.parquet")),
        "supplemental_scene_manifest": research_manifest,
        "tables": {name: {"rows": len(frame), "sha256": sha256(output / name)}
                   for name, frame in tables.items()},
    }
    (output / "provenance.json").write_text(json.dumps(manifest, indent=2) + "\n")
    for name, frame in tables.items():
        print(f"{name}: {len(frame)} rows")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=Path("data/raw/environment"))
    parser.add_argument("--output", type=Path, default=Path("data/environment"))
    parser.add_argument("--features-dir", type=Path, default=Path("data/interim/environment/landsat"))
    args = parser.parse_args()
    build(args.raw, args.output, args.features_dir)


if __name__ == "__main__":
    main()

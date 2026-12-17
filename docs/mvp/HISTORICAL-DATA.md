# Long Beach summer Landsat archive, 2022–2026

CoolBlocks uses June through September to compare warm-season surface conditions across five
years. The source is Landsat 8 and 9 Collection 2 Level 2, queried on the city bounding box in
the Microsoft Planetary Computer STAC catalog. The compact catalog snapshot pins the acquisitions
for reproduction. USGS makes Landsat data publicly available. [Planetary Computer catalog documentation](https://planetarycomputer.microsoft.com/docs/) · [USGS surface temperature product](https://www.usgs.gov/landsat-missions/landsat-collection-2-surface-temperature)

## Discovery, quality and overlap

The query returned 154 products for 82 dates for Landsat 8/9. Neighboring WRS-2 tiles
041/036 and 041/037 often observe Long Beach on the same pass. They count once per tract
and date. Products covering less than 75% of the city are excluded before download. Seven
path 040/row 037 products intersected at most 0.2% of the city. Four Tier 2 products were
excluded for lower geolocation quality in tract-scale analyses. [USGS product guide](https://d9-wret.s3.us-west-2.amazonaws.com/assets/palladium/production/s3fs-public/media/files/LSDS-1619_Landsat8-9-Collection2-Level2-Science-Product-Guide-v6.pdf)

The downloader caches the existing seven required bands as city windows. Shared Landsat QA
and pixel tests remove invalid reflectance and temperature, water, cloud, shadow, cirrus and
saturated pixels. The pilot's pixel thresholds apply unchanged. A tract needs at least 30 valid
pixels and at least 50% valid coverage. On an overlapping pass, choose the qualifying tile
with the larger valid fraction for each tract, with the stable scene ID breaking ties. Each
published date needs qualifying measurements for at least 75% of city tracts. This threshold
helps preserve a common city reference across dates and does not make the retained sample
representative of all summer weather.

Land cover and shoreline geometry retain their 2023 source vintages. The 2022 national SVI
describes vulnerability across hazards. These context datasets are considered static during the
study, and they do not measure when or where cover changed. Airport weather is the last
available station reading at or before each scene, within 75 minutes, after screening quality
codes. NOAA Global Hourly supplies 2022–2024. NOAA GHCN-hourly supplies 2025–2026 at the same
Long Beach Airport station, using reports with blank or passed quality codes. The Global Hourly
mirror did not have a 2026 file and missed two 2025 dates. GHCN-hourly supplies September 19,
2025 and all accepted 2026 dates. September 3, 2025 remains without a qualifying station report.
Air and dew point matched for 97 of 99 used scene products. Wind matched for 79. Air reports
were 25–36 minutes before overpass. The one unmatched date stays in the observation archive.
[Physical context provenance](ENVIRONMENT.md) · [NOAA Global Hourly](https://www.ncei.noaa.gov/products/land-based-station/integrated-surface-database) · [NOAA GHCN-hourly](https://www.ncei.noaa.gov/products/global-historical-climatology-network-hourly)

## Released coverage

| Summer | Candidate dates | Accepted dates |
|---|---:|---:|
| 2022 | 16 | 12 |
| 2023 | 17 | 11 |
| 2024 | 18 | 9 |
| 2025 | 15 | 11 |
| 2026 | 16 | 8 |
| **Total** | **82** | **51** |

The archive contains **5,608 accepted tract-date readings**. Across the 9,348 candidate-date
and tract pairs, 2,267 did not meet the tract pixel rules, 561 met them on dates below the
city threshold, and 912 pairs had no Tier 1 full-footprint scene to process. In total, 99
scene products contributed accepted data, 24 had no qualifying tract, and 20 contributed only
to dates below the city coverage threshold. All 143 scenes eligible for processing succeeded.
Weather coverage is reported separately from thermal data acceptance.

## Reproduce and audit

From the repository root after setup:

```sh
make history
.venv/bin/python -m coolblocks.data.historical --output /tmp/coolblocks-history-replay
diff -qr data/historical /tmp/coolblocks-history-replay
```

A cold run needs access to the catalog, Azure raster assets and NOAA archives. The seven city
crops take about 3 MB per processed scene. This run used roughly 419 MB including checkpoints. The tracked release snapshot is loaded when starting
with an empty local cache. Use `--refresh-catalog` to explicitly query the live catalog, or
`--rebuild` to recalculate tract results from cached bands. A success checkpoint contains scene
metadata, crop hashes and tract statistics. Reruns retry failed scenes and skip completed scenes
with matching geometry and aggregation settings. The archive publishes one scene audit row per
candidate, one quality row per city tract and candidate date, and source hashes. The earlier
2023 pilot and nine-date research archive have separate paths.

- [Selected observations](../../data/historical/observations.csv)
- [All scene outcomes](../../data/historical/scenes.csv)
- [Date coverage and inclusion decisions](../../data/historical/dates.csv)
- [Tract coverage audit](../../data/historical/coverage.csv)
- [Weather matches](../../data/historical/weather.csv)
- [Catalog snapshot and source fingerprints](../../data/historical/provenance.json)

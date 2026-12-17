# Historical heat indicators, 2022–2026

The app first compares each accepted tract reading with the equal-tract Long Beach mean on
that date. It calculates a same-date midpoint percentile and flags the hottest fifth of
measured tracts, rounded down, with GEOID breaking temperature ties. Relative heat is the
departure in °C from the measured city mean. Citywide reference tracts may differ by date.

A tract-season qualifies if the tract was observed on at least three of the published dates
and at least half the published dates that summer. A historical indicator requires at least
two qualifying seasons. For each qualifying season, calculate mean relative heat, mean
percentiles, the fraction of readings in the hottest fifth, and mean valid-pixel fraction.
Average the seasonal values with equal weight across qualifying years. Also report the
number of hot dates and available readings, including how many entered the summary. The
year-balanced frequency can differ from the raw hot count divided by the raw date count.

The summary covers 114 tracts. A typical tract was measured on 50 of 51 dates, and the
range was 21–51. All tracts qualified for historical indicators. Tracts 5702.04 and 5702.03
had the largest average relative departures (both about +2.6°C). In 5702.04, 45 of 48
readings fell within the hottest fifth, and the equal-year frequency was 94%. Per-season
tables expose incomplete coverage. The spectral profile summarizes annual mean same-date
percentiles for NDVI, NDBI, and NDWI. Independently mapped canopy and imperviousness are
2023 estimates. Neither source measures land-cover changes over the study years.

## Sensitivity checks

| Change from the main method | Relative heat top-20 overlap | Recurrence top-20 overlap | Relative heat rank correlation | Recurrence rank correlation |
|---|---:|---:|---:|---:|
| Give each individual observation equal weight | 20/20 | 20/20 | 0.9997 | 0.9997 |
| Remove the six hottest city-mean dates | 20/20 | 20/20 | 0.9989 | 0.9989 |
| Restrict to the 45 dates with at least 90% of tracts | 18/20 | 20/20 | 0.9968 | 0.9952 |

All 114 tracts remained comparable in each check. The stricter city coverage rule moved
some tracts farther down the individual ranks, with a maximum shift of 11 positions for
relative heat and 28 for recurrence (using average ranks for ties). The hottest groups are
broadly stable in these checks. Close priorities and some middle ranks remain sensitive to
which dates qualify. Rank stability among measured scenes cannot rule out selective
missingness from clouds or water masks. The sampled dates do not describe continuous,
all-weather or long-term personal heat exposure.

For a two-tract comparison, start from the exact dates measured in both tracts. Keep the
original citywide reference for those dates, then apply the tract-season coverage rules to
their shared dates. For example, 5702.04 and 5440.02 have 47 shared dates across five
qualifying summers, out of 48 and 50 independent readings. On the shared dates, 5702.04
averaged 1.3°C warmer.

## Reproduce

From the repository root:

```sh
.venv/bin/python analysis/historical_heat/run.py
```

The generated [tract](results/tracts.csv), [season](results/summers.csv), and
[sensitivity](results/sensitivity.csv) tables use the same [analytics](../../src/coolblocks/history.py)
as the Streamlit workspace. See [historical inputs and quality checks](../../docs/mvp/HISTORICAL-DATA.md).

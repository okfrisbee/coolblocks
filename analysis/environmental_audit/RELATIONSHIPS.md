# CoolBlocks environmental relationships and model explainability

Increment 1.2 · December 16, 2026

**Lead with measured surface heat and same-date environmental context.** The indices add modest predictive value on the measured dates, but the models did not improve the example field-investigation shortlist over a simple low-NDVI ranking. Keep the Random Forest in the existing app for now. Use the date-aware NDVI linear model as the benchmark for future validation, and defer what-if estimates.

## How much do the indices add?

The analysis reused the 338 accepted tract-date observations, the five published tract-grouped folds, the existing model registry, and the published out-of-fold predictions. Each same-date model starts with the mean temperature of **other tracts in its training fold from that date**. The indices are centered on those same training tracts. Models use the centered indices to estimate how far the held-out tract is above or below that day's training mean. For example, a 46°C baseline and a +1°C estimate produce 47°C. The date baseline is useful here because other tracts from the observation day are available. Using it for a new date would require measurements from that date. Increment 1.1 already evaluated transfer to unseen dates. [Previous audit](FINDINGS.md)

| Model | Pooled MAE (°C) | Pooled RMSE (°C) | R² | MAE gain over date mean (°C) | Folds with gain |
|---|---:|---:|---:|---:|---:|
| Same-date training mean | 1.698 | 2.245 | 0.336 | — | — |
| Date + NDVI linear | 1.539 | 2.155 | 0.388 | 0.159 | 4/5 |
| Date + NDBI linear | 1.586 | 2.220 | 0.351 | 0.112 | 4/5 |
| Date + NDWI linear | 1.543 | 2.160 | 0.386 | 0.155 | 4/5 |
| Date + all indices, linear | 1.601 | 2.156 | 0.388 | 0.097 | 3/5 |
| Date + all indices, forest | 1.532 | 2.190 | 0.368 | 0.166 | 4/5 |

MAE is the mean absolute miss. RMSE weights larger misses more heavily. The published models without date context scored **2.100°C** for the training mean, **1.990°C** for linear and **1.987°C** for the forest. Adding date context to the baseline alone reduced MAE by **0.403°C**. Once date was accounted for, adding all three indices improved pooled MAE by **0.097–0.166°C**, depending on the model. These paired comparisons measure the group's added prediction value on the exact same held-out rows. They preserve the observed feature combinations and assign no individual shares of importance. [Paired comparisons by fold and date](relationship_results/validation.csv)

Every date-aware model reduced MAE against the date mean on all three dates when pooled over folds. The NDVI-only gain was **0.213°C, 0.159°C, and 0.107°C** in date order. The date-aware forest beat NDVI linear on **3/5 folds** and **1/3 dates**. Its pooled MAE advantage was **0.007°C**, while NDVI linear had the lower RMSE. The simpler NDVI model is a sensible benchmark. The five reused folds and three dates give limited evidence for a production model switch.

## What the models learned on observed inputs

This comparison groups unmodified held-out tracts by their same-date NDVI quartile. The measured and predicted temperatures each subtract the corresponding training-fold date mean so the lines describe tract differences within a day. The other indices retain their observed values. These curves summarize groups of real tracts and give no estimate of the effect of changing NDVI.

- **Stable pattern.** The highest-NDVI quartile was the coolest measured group on every date. Its mean was **0.76–2.86°C** below the lowest-NDVI quartile in the date-centered comparison. Both the linear model and the forest reproduced the direction of that contrast on all three dates.
- **Where the pattern broke down.** On August 29, the lowest-NDVI quartile was cooler than the two middle quartiles in the observations. The forest also ranked it below the middle quartiles. The two linear fits ranked it warmest. On July 12 the forest instead put the third quartile slightly above the lowest-NDVI quartile. The three indices are highly correlated, so these shapes describe the joint observed conditions.
- **Agreement and error.** The date-aware all-index predictions had a median absolute gap of **0.78°C**. Of the 200 rows where they agreed within 1°C, both still missed by at least 2°C on **44**. For the 34 rows in the highest-disagreement decile (gap at least **1.78°C**), MAE was **2.39°C** for linear and **2.19°C** for the forest. On August 29, tract `06037980011` had a **6.13°C** gap at **97% coverage**. Linear missed by 0.36°C and the forest by 6.49°C. On that same date, the forest was much closer for tract `06037980033`.
- **Where to qualify results.** In the 19 accepted observations below 90% coverage, linear and forest MAE were **5.28°C** and **4.66°C**, compared with **1.38°C** and **1.35°C** among the other 319. Both models also overpredicted 31 of the 33 coolest-decile observations. Coverage and the cold tail are useful review cues. These are small, overlapping groups, so the observed error gaps do not establish their causes or validate a new coverage threshold.

[Relationship chart](relationship_results/observed_relationships.png) · [Quartile values](relationship_results/observed_profiles.csv) · [Error cohorts](relationship_results/error_cohorts.csv) · [Held-out tract results](relationship_results/held_out_predictions.csv)

## What planners could use

**Show heat and environmental context side by side.** The earlier audit found that the hottest observed quarter had lower NDVI and higher NDBI on every date. A tract card can show LST, degrees above the same-date mean, NDVI and NDBI percentiles, valid-pixel coverage, and the number of measured tracts used in the comparison. Keep NDWI as optional spectral context given its near redundancy with NDVI. A percentile compares a tract with the accepted observations across Long Beach that day, weighting each tract equally. The measured values and percentiles come directly from the observations. [Example tract chart](relationship_results/tract_context.png) · [All tract contexts](relationship_results/tract_context.csv) · [Observed hot/cool means](generated/hot_cool.csv)

**Add recurrence as a way to narrow field investigation.** Ten tracts appeared in the observed hottest fifth on all three dates, and 12 more did so twice. Of those 10 recurring tracts, only six were in the lowest NDVI fifth on all three dates. For example, tract `06037570203` had **48.2°C** LST on August 29, **2.9°C above that date's mean**, at the **95th** temperature percentile, **8th** NDVI percentile, and **91st** NDBI percentile among 114 measured tracts. It also ranked in the hottest fifth on the other two dates. The four tracts without July measurements have only two dates in their summaries. Label recurrence as a count across available snapshots. [Tract recurrence counts](relationship_results/tract_persistence.csv)

**Test the limited-resource decision directly.** As an illustrative budget, the analysis picked 22 tracts per date from each candidate list and counted how many actually appeared among the 22 hottest observed tracts. Ties are resolved by tract GEOID. The random reference is the mathematical expectation `22 × 22 / number measured`. Predicted values come from held-out tracts, though fold-specific date means can shift their ordering across folds.

| Shortlist ordered by | July 12 | August 5 | August 29 | Entries captured out of 66 |
|---|---:|---:|---:|---:|
| Low observed NDVI | 9 | 11 | 7 | 27 (41%) |
| Date + NDVI linear | 7 | 9 | 6 | 22 (33%) |
| Date + all indices, linear | 3 | 6 | 5 | 14 (21%) |
| Date + all indices, forest | 8 | 10 | 4 | 22 (33%) |
| Published forest | 6 | 10 | 5 | 21 (32%) |
| Random selection, expected | 4.4 | 4.2 | 4.2 | 12.9 (20%) |

These totals count tract-date entries, including repeat appearances by the same tract. Low NDVI beat each tested model on this budget on all three dates and still missed 39 of the 66 entries. Use **measured heat** for priority when available, and low vegetation as context for where to investigate and what to check. ML adds a small temperature-estimation signal here. Its added value for user-facing prioritization remains unproven. This test uses accepted observations where both LST and the indices are present. Performance where thermal coverage is missing remains untested. [Shortlist chart](relationship_results/shortlists.png) · [Ranking results](relationship_results/shortlists.csv)

## Recommendation for the next increment

1. **Build the observed tract comparison first.** Prioritize date, observed LST rank, recurring high ranks, NDVI/NDBI context, and coverage. Keep the product language tied to satellite-observed surface temperature at the overpass and the selected tracts. Treat rankings as prompts for investigation. Air temperature, daily peak heat, heat exposure, and site suitability require additional evidence.
2. **Keep the NDVI linear fit as an internal benchmark before considering replacement.** Evaluate on additional dates and spatially separated tracts, comparing MAE, larger errors, and shortlist capture at several budgets against date or weather means and low-NDVI rank. Look for gains stable across dates, coverage levels, and intended use. The current pilot data do not establish a model worth switching to for those uses.
3. **Add physical land-cover measures and weather before model complexity.** Start with 2023-aligned tree-canopy cover and impervious surface fraction to distinguish actual canopy and hardscape from shared spectral signals. Pair more Landsat overpasses with hourly air temperature, wind and humidity or dew point, and add coastal and land/water context for the mixed-surface tracts. Local tree inventories can help investigate planting assets. A tract-wide canopy layer is needed to compare canopy fractions. [US Forest Service tree canopy cover](https://www.mrlc.gov/data/nlcd-tree-canopy-cover-conus-54) · [USGS fractional impervious surface](https://www.usgs.gov/centers/eros/science/usgs-eros-archive-land-cover-annual-nlcd-collection-1-fractional-impervious) · [NOAA Global Hourly observations](https://www.ncei.noaa.gov/products/land-based-station/integrated-surface-database) · [Long Beach Tree Inventory](https://data.longbeach.gov/explore/dataset/tree-inventory/api/?flg=en-us)
4. **Set an evidence threshold before what-if estimates.** Define a physically measurable change, such as an increase in canopy fraction, and check whether comparable joint conditions exist in the data. Validate predictions and uncertainty on dates and areas held out before selecting a model. For claims about expected intervention cooling, validate against observed interventions with comparable untreated sites or another design that addresses confounding. Use observed tract analogs for near-term exploration.

## Reproduce and verify

Run from the repository root. If the environment already includes the audit dependencies, run the last three commands directly. The recorded versions and input hashes are in the [run summary](relationship_results/run_summary.json).

```sh
make setup
.venv/bin/python -m pip install matplotlib
.venv/bin/python analysis/environmental_audit/relationships.py --output /tmp/coolblocks-relationships
make test
make lint
.venv/bin/python -m ruff check analysis
```

[relationships.py](relationships.py) reads the checked-in observations, published held-out predictions and fold metadata. It reuses the previous audit's date-aware fit through `same_date_predictions` and verifies the original pooled MAEs. It adds the date-aware forest, fold-level comparisons, error diagnostics, tract percentiles, and the shortlist test. For a different tract figure, append `--tract 06037570203 --date 2023-07-12`. Without `--output`, the script writes to the checked-in results directory. Training here uses in-memory fits and original model settings. Running requires the checked-in tables and results. Neither a local model binary nor downloaded imagery is required.

The new analysis ran on all 338 accepted rows. A clean-checkout run reproduced all eight CSVs within floating-point tolerance and generated the alternate July 12 tract figure. The previous audit reran after the shared function was extracted, and its CSVs matched numerically within floating-point tolerance. All 44 existing tests passed with one upstream deprecation warning, and repository and audit lint passed.

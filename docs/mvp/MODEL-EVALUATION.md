# Retrospective model evaluation

## Question and design

Can measured land cover, proximity to coastal water, and a nearby airport observation improve screening in places or years the model has not seen? The evaluation uses 1,008 accepted tract observations from nine selected summer overpasses in Long Beach, including the 338 pilot observations. Inputs are versioned in the [environment archive](ENVIRONMENT.md). The 2023 land-cover map is treated as fixed across 2022–2024. Results for 2022 are retrospective and cannot be read as a historical forecast from data that would have been available in 2022.

| Protocol | What is held out | Decision it tests |
|---|---|---|
| Area | Each of five geographic bands, with all dates for their tracts | Transfer to a different part of Long Beach when dates elsewhere are available |
| Year | All observations from one year, repeated for 2022, 2023, and 2024 | Transfer to a different year in the same study area |
| Joint | A geographic band and a year are both excluded from all training rows | Transfer to a new local area and year together |

Bands are contiguous north–south groups constructed from projected tract positions; boundaries of adjacent bands can still touch. Whole tracts stay out whenever geography is held out. In the year protocol, the 2024 slice is a forward test trained on 2022–2023. A station measurement within 75 minutes **before** the overpass is available to airport-based models. The test estimates observed Landsat surface temperature. It is not a weather forecast.

The comparison reuses the existing standardized linear regression and random forest. Models use spectral indices, airport temperature and physical context, or both. Additional linear comparisons separate coastal distance from percentage cover. Simple baselines use a training mean, a city/date mean where same-date measurements elsewhere are available, and airport temperature with either a fitted slope or a training offset. Screening baselines are low NDVI, low canopy, and the tract's hot-date fraction among training observations where the same tract has a history. SVI is excluded from all thermal models. Held-out labels and IDs never enter the fit.

Regression uses MAE, RMSE, signed bias, and a centered error after separately removing predicted and observed date means. Ranking uses mean within-date Spearman correlation and expected hottest-fifth capture. For each date the shortlist size is the observed hottest-fifth count, rounded down. When scores tie at the cutoff, hits receive fractional credit according to the fraction of that tied set selected. GEOID breaks observed temperature ties when establishing the actual hottest fifth. This prevents a constant score from benefiting from alphabetical or geographic ordering.

## Results

Pooled MAE is in °C. Hot capture is the share of the observed hottest-fifth shortlist identified on each date, aggregated across nine dates (196 slots).

| Model or rule | Area MAE | Year MAE | Joint MAE | Joint hot capture |
|---|---:|---:|---:|---:|
| Training mean | 2.65 | 2.55 | 2.65 | 0.8% |
| Available date mean | 1.85 | — | — | — |
| Airport linear | 2.37 | 2.38 | 2.49 | 1.0% |
| Spectral linear | 2.66 | 2.65 | 2.81 | 17.9% |
| Coast plus airport linear | 2.15 | 2.22 | 2.30 | 60.7% |
| Land cover plus airport linear | 2.36 | 2.28 | 2.48 | 15.8% |
| **Physical plus airport linear** | **2.09** | **2.02** | **2.23** | **65.8%** |
| Physical plus airport forest | 1.28 | 2.56 | 2.88 | 27.6% |
| Combined linear | 2.16 | 2.10 | 2.38 | 64.3% |
| Combined forest | 1.30 | 2.63 | 2.97 | 26.5% |
| Low NDVI rule | — | — | — | 34.2% |

**The physical-plus-airport linear fit is the research candidate.** Its joint error was 2.23°C MAE and 2.76°C RMSE, improving on the spectral linear fit by 0.58°C MAE. It recovered 129 of 196 hot slots in joint validation, compared with 67 for low NDVI. The coast-and-airport fit alone recovered 119 and was only 0.07°C MAE worse. Adding spectral indices to the physical model did not improve joint absolute error. The forest had the smallest held-out-area error when familiar dates were available but transferred poorly in joint absolute error. A low in-area error and useful hot-tail ordering are separate objectives.

**Observed history remains strong for known tracts.** In the 2024 forward slice, physical plus airport linear averaged 1.75°C absolute error and recovered 45 of 65 hot slots. A historical hot-count fraction using 2022–2023 observed histories recovered an expected 50.2 slots after tie credit. That history rule needs prior readings for the same tract and cannot be applied to a previously unseen tract without a fallback. It shows why a simpler historical view still belongs in the product.

**The candidate is least reliable near sparse valid-pixel coverage.** In joint validation the physical-plus-airport linear fit had 2.09°C MAE among 972 accepted readings with at least 75% coverage, and 5.96°C among the 36 accepted readings below 75%. It was warm-biased by 5.96°C in the latter group. This descriptive comparison mixes surface type and coverage. It is not a correction or an uncertainty interval. Airport-only estimates are constant within a date in the year protocol. Under geographic holdout they vary between band fits, and that variation has no meaningful tract-level interpretation.

**Measured context helps explain the ranking.** After centering by date, the Pearson correlations with observed LST were about +0.48 for marine distance, +0.36 for impervious cover, −0.31 for canopy, and −0.33 for NDVI. The predictor-group comparison shows the strongest contribution in the coastal context with additional value from mapped cover. These are observed relationships. Neither the correlations nor the group comparisons isolate a change caused by changing land cover.

See the paired [protocol scores](../../results/environment-ml/scores.csv), [date-level scores](../../results/environment-ml/by-date.csv), [split inventory](../../results/environment-ml/folds.csv), and [run fingerprints](../../results/environment-ml/run.json).

## Use and limitations

Keep the 2023 production predictions and their separate checks. The physical-plus-airport result supports further testing for two uses: relative surface-heat screening in a part of the city with little tract history, and a same-overpass estimate when mapped physical characteristics and the airport reading are available. Production use needs prospective validation on additional dates and nearby cities, including the intended missing-data and low-coverage settings, and calibrated uncertainty. Error on accepted thermal measurements does not establish accuracy in cloudy or otherwise missing tracts. Users can access this research through Data & methods. The main map and screening continue to use observed surface temperatures whenever available.

## Reproduce

From a clean checkout with the project dependencies installed, the following uses the small bundled real data and needs no satellite download.

```sh
.venv/bin/python -m coolblocks.evaluation.environment_models --output /tmp/coolblocks-environment-ml
diff -qr /tmp/coolblocks-environment-ml results/environment-ml
```

The experiment writes metrics, fold membership summaries, static geographic bands, and large-error examples. It writes no fitted product model and does not change production training configuration. Exact floating-point replay uses the scikit-learn release recorded in `run.json`.

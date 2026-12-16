# CoolBlocks environmental data and model audit

Increment 1.1 · December 16, 2026

## Decision

**Use the existing data for descriptive, same-date tract comparisons. Defer model-based what-if temperature estimates.** The pilot shows a vegetation-related pattern worth surfacing as context for investigation. The associations vary by scene, and the three indices move together too closely to isolate independent drivers. The saved forest runs locally, but its accuracy and training data provide too little support for interpreting one-index edits as plausible temperature changes.

| Question | Finding |
|---|---|
| Is the dataset sufficient for environmental factor analysis? | Yes, for observed associations and tract comparisons in the three Long Beach scenes. Driver attribution and long-term patterns require more evidence. |
| Is the forest suitable for exploratory what-if analysis? | Use it for internal sensitivity diagnostics only. For user-facing exploration, compare real same-date tracts and their observed conditions. Keep modeled intervention temperatures out of scope. |
| Which predictors are most informative? | NDVI is the clearest starting point. NDWI contains nearly the same information in the opposite direction. NDBI shows a weaker linear relationship and a comparable rank association on some dates. |
| Is more data or retraining necessary? | Existing outputs suffice for descriptive comparisons. Before introducing modeled scenarios, collect more observation dates and relevant context, then refit and validate the existing model types against simple baselines. |
| What is the smallest product change with value? | Show observed LST, NDVI, and their within-date percentiles using the existing tract/date table. Offer an observed hotter/cooler comparison with coverage and date visible. |
| What should users know? | Results describe clear-land, late-morning surface conditions across three satellite overpasses. Air temperature, human heat exposure, causal effects, and expected cooling from proposed interventions are outside the evidence. |

## How the pipeline works

1. The [download step](../../src/coolblocks/data/download.py) caches Landsat 8/9 Collection 2 Level 2 bands for the three configured scenes and the 2023 Census tract and place boundaries. The [feature step](../../src/coolblocks/features/build.py) clips tracts to Long Beach and applies a common pixel mask to the four reflectance bands and the thermal retrieval. It excludes cloud, shadow, snow, flagged water, saturated and invalid pixels, then uses pixel centers to assign pixels to tracts. A tract-scene passes with at least 30 valid pixels and at least 50% valid coverage, using all grid centers inside the clipped tract as the denominator.
2. Each accepted row contains the mean of each [pixel-level spectral index](../../src/coolblocks/features/indices.py) and the mean satellite-retrieved **land surface temperature** (LST) in °C from ST_B10. NDVI uses near-infrared (NIR) and red and is a vegetation proxy. NDBI uses shortwave infrared and NIR and is a built-up surface proxy. This implementation of NDWI uses green and NIR and reflects a water-related spectral signal over the retained land pixels. All three share NIR. The index values describe spectral responses. A change of 0.05 cannot be directly translated into acres of trees, percent pavement, or added water.
3. The [training step](../../src/coolblocks/models/train.py) compares a training-mean baseline, standardized linear regression, and a 300-tree random forest with minimum leaf size 3. Only the three indices enter the models. Date, geography, coverage, and thermal bands are excluded as inputs. The model with the lowest mean fold MAE is refit on all 338 rows and saved.
4. The [evaluation step](../../src/coolblocks/evaluation/run_eval.py) checks the saved predictions against fold assignments and reproduces the pooled metrics and residual summaries. The [app](../../app/streamlit_app.py) reads the checked-in tract geometry and observations or spatially held-out predictions. The checked-in Parquet also includes the final forest's fitted predictions for the rows it trained on.

| Artifact | Availability and role |
|---|---|
| Raw raster windows, Census archives and manifest | Present locally and Git-ignored. The manifest records source scenes, timestamps and checksums. |
| Feature Parquet, coverage CSV and feature metadata | Present locally and Git-ignored. The audit confirmed exact equality between the local feature values and the observation columns of the published Parquet. The local feature file also matched the published SHA-256. |
| Tract geometry, prediction Parquet, OOF and metric CSVs, run metadata | Checked in. These are sufficient to rerun the main audit without downloading imagery. The local coverage CSV adds pixel counts and rejection details for the four missing tract-dates. |
| `results/model.joblib` | Present locally and Git-ignored. Only the final selected forest is serialized. Baseline and linear results are available through held-out predictions and evaluation tables. |

**Live inference smoke test.** The local Joblib bundle loaded with scikit-learn 1.9.1 and accepted a one-row DataFrame ordered `ndvi`, `ndbi`, `ndwi`. For tract `06037544002` on July 12 it returned **47.350538°C**. Across the 338 rows, the maximum absolute difference against stored fitted predictions was **1.42 × 10⁻¹⁴°C**. This verifies local execution and artifact consistency. Accuracy comes from the held-out tests below. The bundle matched the historical settings in the run metadata. The current YAML additionally specifies the STAC endpoint in its Landsat section, so the audit uses the historical settings for replay. [Run evidence](generated/run_summary.json)

## Data quality and observed relationships

Of 342 candidate tract-dates, **338 passed** across **114** tracts. July 12 has 110 rows, and each August date has 114. Four July rows failed the 50% valid fraction threshold, with valid fractions from **17.8% to 49.5%**. All four passed the pixel-count threshold. The 338 retained rows contain zero missing or nonfinite index or LST values. Valid pixel counts range from 43 to 13,623, and median valid coverage is 100%. The same tract can have different retained pixels on different dates. [Date summaries](generated/date_summary.csv) · [Missing tract-dates](generated/missing_tract_dates.csv)

| Variable | Min | Median | Max | IQR flags |
|---|---:|---:|---:|---:|
| NDVI | 0.078 | 0.235 | 0.471 | 2 |
| NDBI | −0.150 | −0.054 | 0.040 | 8 |
| NDWI | −0.463 | −0.273 | −0.129 | 2 |
| LST (°C) | 35.60 | 46.91 | 51.99 | 10 |

IQR flags mark values more than 1.5 interquartile ranges beyond the first or third quartile. All ten pooled LST flags are in the cool tail, below 40.89°C. Tract `06037577504` had the two coolest observations (35.60°C and 36.57°C), with August valid fractions of roughly 60–62% and a July coverage rejection. The four July exclusions include the three tracts with the largest published mean forest errors. Coverage selection or coastal mixed surfaces are possible explanations for some extremes. The audit retains every accepted observation and leaves their causes unresolved. [Histograms](generated/distributions.png) · [Pooled distributions](generated/distributions.csv) · [Date distributions](generated/distributions_by_date.csv) · [Flagged rows](generated/iqr_flags.csv) · [Published errors by tract](../../results/error_by_unit_id.csv)

### Environmental associations

Pearson's (r) measures linear association. Spearman's rank correlation measures whether values tend to move in the same order and is useful when a few unusually cold tracts pull the linear relationship. Date-centered correlations subtract each day's sample mean from each variable before pooling. For example, a 47°C tract on a 45°C-average date contributes a +2°C deviation. This focuses the comparison on how tracts differ from others on the same day.

| Scope | Rows | NDVI–LST Pearson (r) | NDBI–LST Pearson (r) | NDWI–LST Pearson (r) |
|---|---:|---:|---:|---:|
| Pooled | 338 | −0.267 | +0.224 | +0.254 |
| Date-centered | 338 | −0.305 | +0.224 | +0.297 |
| July 12 | 110 | −0.516 | +0.457 | +0.512 |
| August 5 | 114 | −0.295 | +0.192 | +0.285 |
| August 29 | 114 | −0.151 | +0.068 | +0.141 |

The signs are stable across dates. The magnitudes depend on the date, the correlation measure, and which tracts are included. On August 5, for example, NDVI–LST Spearman was −0.495 versus Pearson −0.295. With the same 110 tracts present on all dates, NDVI–LST Pearson was **−0.516, −0.557, and −0.355**, respectively. Restricting the sample changes the August estimates considerably, so the raw per-date trend should be read with the coverage differences in mind. [All correlations](generated/correlations.csv) · [Date scatterplots](generated/relationships_by_date.png)

| Index pair | Pooled Pearson (r) | Per-date range |
|---|---:|---:|
| NDVI–NDWI | −0.997 | −0.9975 to −0.9967 |
| NDVI–NDBI | −0.911 | −0.918 to −0.904 |
| NDBI–NDWI | +0.901 | +0.893 to +0.908 |

The dataset has very few examples in which one index moves independently of the others. A higher NDWI was associated with higher LST in each snapshot, while NDWI was almost the inverse of NDVI. Interpreting this as a water or moisture effect would overstate the evidence.

### Hotter and cooler tracts

Within each date, the script orders tracts on observed LST and takes the highest and lowest quarter, rounded down. This gives 27 tracts per group in July and 28 per group on each August date. The table gives the mean of the hotter group minus the mean of the cooler group. Groups are recomputed each day.

| Date | Δ LST (°C) | Δ NDVI | Δ NDBI | Δ NDWI |
|---|---:|---:|---:|---:|
| July 12 | +5.15 | −0.097 | +0.043 | +0.084 |
| August 5 | +5.13 | −0.089 | +0.037 | +0.077 |
| August 29 | +5.98 | −0.047 | +0.017 | +0.040 |

The hotter groups consistently had lower vegetation-index values and higher built-up-index values. This supports investigating tracts in context. The differences depend on defining the groups by observed temperature and cannot establish what would happen if their land cover changed. [Group means and differences](generated/hot_cool.csv)

## Model checks

### Published evaluation and date effects

Five-fold GroupKFold assigned all rows from a tract to the same fold, so evaluation predictions come from models trained on other tract IDs. Nearby tracts can land on opposite sides of a fold boundary, and each fold sees the same dates in training. The same folds were used to choose and report the winner, so the forest's small margin could reflect model-selection noise.

| Model | Mean fold MAE ± SD (°C) | Pooled MAE (°C) | Pooled RMSE (°C) | Pooled R² |
|---|---:|---:|---:|---:|
| Training mean | 2.100 ± 0.188 | 2.100 | 2.761 | −0.004 |
| Standardized linear | 1.989 ± 0.154 | 1.990 | 2.666 | 0.064 |
| Random forest | 1.984 ± 0.269 | 1.987 | 2.621 | 0.095 |

The forest improved pooled MAE over the linear fit by only **0.003°C** and over the mean baseline by **0.113°C**. Its fold R² ranged from −0.249 to +0.438. The audit recomputed pooled scores from the per-row predictions and checked them against the run metadata. [Published fold scores](../../results/cv_metrics_by_fold.csv) · [Audit evaluation results](generated/model_evaluation.csv)

Mean observed LST was **49.11°C** on July 12, **46.21°C** on August 5, and **45.33°C** on August 29. Between-date differences account for **34.1%** of the total observed LST sum of squares. The July-to-late-August gap stays large at **3.54°C** using only fully observed tracts. The held-out forest's mean observed-minus-predicted residual was **+2.05°C, −0.80°C, and −1.23°C**, respectively. It generally missed July warmth and ran too warm in August. The data cannot isolate the roles of weather, acquisition conditions, sensor, or other scene-specific factors. [Temperature and residual plot](generated/temperature_and_bias.png)

### Same-date signal and transfer to unseen dates

**Same-date signal.** Using the published spatial folds, a baseline predicts each held-out tract using the mean LST of training tracts on that date. The audit then subtracts corresponding training-date means from the indices and LST, fits the existing standardized linear model to those deviations, and adds the date mean back for predictions. For example, July training tracts establish the July mean and the model estimates how far a held-out July tract differs from it. This design uses other tract observations from the test date and is intended to assess within-date signal.

| Same-date diagnostic | Pooled MAE (°C) | Pooled R² |
|---|---:|---:|
| Date mean | 1.698 | 0.336 |
| Date mean + NDVI | 1.539 | 0.388 |
| Date mean + NDBI | 1.586 | 0.351 |
| Date mean + NDWI | 1.543 | 0.386 |
| Date mean + all three | 1.601 | 0.388 |

The NDVI model reduced pooled MAE by **0.159°C** against the date-only mean. NDWI was within **0.004°C** of NDVI. Dropping any single index from the three-index model did not worsen pooled MAE (1.556–1.580°C across the three omissions). Some indices help predict temperature on measured dates, but they carry overlapping information. Individual coefficients or forest split scores cannot establish which environmental driver matters most. Ordinary one-feature permutation can also create unobserved combinations. A grouped held-out comparison can describe how much the three indices add together. [All same-date diagnostics](generated/model_evaluation.csv)

**Unseen dates.** The audit refit each existing model on two dates and tested it on the third. The same tract can occur in training on other dates, so this tests transfer to a different observation date within the study area. Three held-out dates give limited evidence for broader temporal generalization.

| Model | July 12 MAE (°C) | August 5 MAE (°C) | August 29 MAE (°C) | Pooled MAE (°C) | Pooled R² |
|---|---:|---:|---:|---:|---:|
| Training mean | 3.606 | 1.570 | 2.465 | 2.534 | −0.418 |
| Standardized linear | 3.467 | 1.567 | 2.363 | 2.454 | −0.354 |
| Random forest | 3.214 | 1.753 | 2.256 | 2.398 | −0.147 |

The forest's R² was negative on each held-out date. Its within-date Spearman correlations of **0.595, 0.637, and 0.354** suggest some ability to order tracts even when absolute temperature is poorly calibrated. The held-out July mean residual was **+3.05°C**. Models used the original architectures and seed, and all audit refits were in memory. [Leave-date-out metrics](generated/model_evaluation.csv)

### One-index edits exceed the data's support

For each observed row, the script adds **0.05** to a single index, holds the other two fixed, and checks the result against observed rows from the same date. This is an arbitrary stress test of the fitted forest and input coverage. It has no physical intervention mapping. The distance check measures how far a point is from its closest observed three-index combination after scaling each index by its same-date standard deviation. The threshold is the 95th percentile of the observed points' distances to their nearest *other* observed point. Even a value inside its own historical range can have a rare combination. The threshold is a descriptive warning rule with no validated link to prediction accuracy.

| Fixed +0.05 edit | Above observed date range | Inside range but farther than distance threshold | Farther than threshold, all edits | Forest Δ °C, median (10th to 90th percentile) |
|---|---:|---:|---:|---:|
| NDVI | 9/338 | 314/338 | 323/338 | −0.36 (−2.59 to +0.59) |
| NDBI | 44/338 | 210/338 | 254/338 | −1.17 (−6.23 to +1.86) |
| NDWI | 25/338 | 309/338 | 334/338 | −0.38 (−2.38 to +0.42) |

For example, higher NDBI was positively associated with observed LST on every date, yet its one-index edit produced a negative median fitted delta. The forest predicts by averaging learned leaf values, so it can still return a plausible-looking number for a rare combination or an input beyond the observed range. These deltas characterize model behavior on deliberately perturbed inputs. Predicted cooling and any apparent precision are unsupported. [Joint-support plot](generated/joint_support.png) · [Stress-test summary](generated/input_probe_summary.csv) · [Row-level probes](generated/input_probes.csv)

## Product recommendations and limits

- **Use measured data first.** Reuse the existing tract-date records to give users same-date LST and NDVI ranks and a comparison to actual tracts. Show the observation date and valid pixel coverage. Use the table's existing observed LST for this purpose. Let the comparison prompt investigation, with NDBI and NDWI available as related context and clearly labeled as spectral proxies.
- **Keep independent sliders and degree-change estimates out of this pilot.** A later exploratory comparison could start with actual same-date combinations or physically motivated paired changes. Testing inputs against joint data coverage would screen unfamiliar combinations. It would still take independent validation to turn a modeled difference into a credible estimate.
- **Collect more dates before investing in model complexity.** Use more scenes spanning different heat and weather conditions and years, and test held-out dates and spatially separated tracts. Compare against a date-aware or weather-informed baseline and reuse the current model types first. Evaluate existing rooftop, pavement, vegetation and shoreline differences with independent canopy, impervious cover, coastal, and weather information. For causal intervention estimates, design an independent comparison or validation study with measured changes.
- **Communicate the limits with each use.** The pilot covers three selected late-morning, clear-sky overpasses in one city during summer 2023. The thermal measurements are delivered on a 30 m grid from roughly 100 m native thermal resolution. Within-tract variation, shaded and cloudy areas, daily peak conditions, longer-term patterns, and vulnerability or exposure need other evidence. Repeated tracts and spatial neighbors also limit statistical independence. This audit reports descriptive comparisons and no significance tests or uncertainty intervals. [Existing data sheet](../../docs/data_sheet.md) · [Existing project limitations](../../docs/limitations.md)

## Reproduce the audit

Run from the repository root with Python 3.12 recommended. If the project environment is already set up, only Matplotlib is an audit-specific dependency. The versions used in the verified run are in [run_summary.json](generated/run_summary.json).

```sh
make setup
.venv/bin/python -m pip install matplotlib
.venv/bin/python analysis/environmental_audit/audit.py --output /tmp/coolblocks-audit
make test
make lint
.venv/bin/python -m ruff check analysis
```

[audit.py](audit.py) reads the checked-in pilot artifacts and writes CSV, JSON and PNG outputs into the specified directory. Omitting `--output` regenerates the checked-in audit outputs. The data summary uses published tract-level observations. The evaluation rechecks the archived splits and scores, then runs same-date and leave-one-date-out diagnostics. The final step loads the trusted local `results/model.joblib` when available and compares its predictions to the published fitted values before probing the input combinations. For a different trusted bundle path, supply `--model /path/to/model.joblib`. Only load Joblib files from trusted sources.

A clean checkout needs no imagery downloads. If the local model is absent, the script fits the same full-data forest in memory and checks it against the published fitted values. The JSON explicitly records whether the binary was loaded or the forest was refit. Without local coverage data, the missing-tract table contains IDs and dates only. If a clean rerun hits a version-related replay mismatch, use the versions in the recorded run summary, especially the training version of scikit-learn.

The full audit ran with the local coverage and original model. The audit also ran from a tracked-file-only checkout with the in-memory fallback. The 44 existing tests passed, with one dependency deprecation warning from `planetary_computer`. Repository and audit lint passed. All added files are under `analysis/environmental_audit/`.

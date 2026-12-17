# Historical heat model evaluation

## Which products could benefit from ML?

The experiment evaluates 5,494 accepted tract observations on 50 June–September 2022–2026
dates. The observation archive contains one additional date, September 3, 2025, with no qualifying
airport reading. All model and baseline comparisons share the same 50 dates, retaining every
accepted tract on those dates. These are retrospective overpass estimates. No weather forecast
or new production model was released. [Historical data and coverage](HISTORICAL-DATA.md)

We tested five geographically contiguous north-to-south bands, five leave-one-year-out
splits, and 25 joint band/year splits. The forward 2026 slice uses only 2022–2025 for training.
Neighboring tracts on band boundaries can still be close. Physical cover uses the fixed 2023
maps, so 2022 results are retrospective and would have required data unavailable at that time.

Linear and forest models reused the project registry. Inputs include spectral indices, mapped
canopy and impervious cover, marine distance, and a pre-overpass airport thermometer. The
availability of same-scene spectral indices limits uses when an overpass is missing or cloudy.
SVI never enters the fit. Scaling and fitting occur inside each fold. For relative-heat
models, the training target is centered on the **training tracts'** daily mean. Test outcomes
are centered only for scoring. Historical baselines use only tracts and dates in the training
fold, with a neutral relative-heat or frequency score for a tract without eligible history.

## Findings

Pooled absolute-temperature MAE is in °C. Heat capture evaluates the measured hottest fifth on
each date, with fractional credit for tied scores at the cutoff. Relative models also report
absolute error of the predicted departure from the observed city mean.

| Candidate | Held-out area MAE | Held-out year MAE | Joint MAE | Joint hot capture |
|---|---:|---:|---:|---:|
| Training mean | 2.90 | 2.91 | 2.98 | — |
| Available same-date mean | 1.67 | — | — | — |
| Airport plus training offset | 2.73 | 2.72 | 2.79 | — |
| Spectral linear | 2.75 | 2.72 | 2.86 | 151/1,075 |
| Coast plus airport linear | 2.32 | 2.32 | 2.38 | 542/1,075 |
| Land cover plus airport linear | 2.47 | 2.35 | 2.52 | 188/1,075 |
| **Physical plus airport linear** | **2.15** | **2.12** | **2.21** | **683/1,075** |
| Combined linear | 2.12 | 2.06 | 2.26 | 615/1,075 |
| Combined forest | 1.76 | 2.16 | 2.48 | 381/1,075 |
| Physical relative linear | — | — | 1.26 relative MAE | 699/1,075 |
| Coastal distance rule | — | — | — | 625/1,075 |

Airport and geographic context improve estimates with an unseen area and year. The linear model
using physical cover plus coast and airport weather improved joint MAE by 0.17°C over coast
plus weather and by 0.65°C over spectral linear. Adding spectral inputs to that linear fit
did not improve joint absolute error. Daily centered associations with observed surface heat
include +0.45 for coastal distance, +0.36 for impervious cover, −0.32 for canopy, and −0.34
for NDVI. Geography may stand in for other coast-to-inland differences and the inputs are
correlated. These comparisons do not isolate interventions.

The physical relative linear model achieved **1.26°C relative MAE** and 65.0% citywide hot-slot
capture in the joint holdout. The citywide ranking combines predictions from different area
fits. Within an individual held-out band, the same model captured **451 of 972** hot slots
(46.4%), compared with 415 for low mapped canopy and 172.3 expected for the constant rule.
Spatial-fold offsets can change pooled rankings. The within-band result is a stricter check
of local screening where the test tracts share one fit.

### Forward test and failure cases

For known tracts in 2026, the **past observed hot frequency** captured 137 of 173 daily hot slots
(79.2%). The combined forest captured 122 (70.5%). For the summer-level ranking, the history rule
found **21 of the 22** tracts with the highest observed seasonal relative heat. The best model,
the physical weather forest, found **20 of 22**. Historic observations are the strongest product
default when comparable tract histories are available.

The physical-plus-airport linear model’s joint MAE was **2.09°C** for 5,253 readings with at
least 75% valid-pixel coverage and **4.91°C** for the 241 below that threshold. Its warm bias
for the latter group was 4.88°C. On September 22, 2023, one of the 50 evaluated dates, the
joint model averaged 9.79°C above the measured temperatures, including large errors in some
tracts with full valid coverage. Nearshore conditions, selection by valid pixels and
day-to-day surface–air differences warrant separate study. A single station reading cannot
resolve all local weather or explain this error. Performance on accepted pixels cannot validate
estimates for cloudy or unobserved tracts.

## Product decision and scenarios

Keep the historical workspace grounded in observations. Retain access to the existing 2023
pilot diagnostics. Use the new results to guide prospective research for poorly sampled areas
or areas without tract history. Test neighboring cities and additional summer periods,
including genuinely missing or poorly sampled locations with an independent reference, before
offering production gap-filling or model-based susceptibility.

The larger archive adds outcomes across years and keeps one 2023 land-cover snapshot. It still
contains no intervention-linked cover changes. Retain measured neighborhood comparisons. To
revisit scenarios, collect repeat land-cover estimates and credible before/after observations
with suitable comparison sites, check feasible joint changes and out-of-support inputs, and
validate uncertainty and predictions at held-out sites and times. [Scenario rationale](SCENARIOS.md)

## Reproduce

Run from the repository root after setup. This uses bundled real data without imagery downloads:

```sh
.venv/bin/python -m coolblocks.evaluation.historical_models --output /tmp/coolblocks-ml-check
diff -qr results/historical-ml /tmp/coolblocks-ml-check
```

[Model scores](../../results/historical-ml/scores.csv) · [Daily results](../../results/historical-ml/by-date.csv) ·
[Fold inventory](../../results/historical-ml/folds.csv) · [Within-band rankings](../../results/historical-ml/within-band-capture.csv) ·
[Seasonal rankings](../../results/historical-ml/seasonal-ranking.csv) · [Failure cohorts](../../results/historical-ml/error-cohorts.csv).
The manifest records input and output fingerprints and the scikit-learn version.

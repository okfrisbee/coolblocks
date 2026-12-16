# CoolBlocks: Long Beach land surface temperature

CoolBlocks helps planning teams investigate measured surface heat in Long Beach, compare
Census tracts, and build a shortlist for field visits. The app pairs Landsat observations
with mapped environmental context and provides separate access to evaluated model estimates.

The primary map uses **338 tract/date observations across 114 city-clipped Census tracts**
on July 12, August 5, and August 29, 2023. Census tracts are neighborhood proxies, not named
neighborhoods. Surface temperature is **not air temperature, heat index, or personal exposure**.

## A. Run the included demonstration

Use Python **3.11 or newer** (verified on Linux with Python 3.12). From a terminal:

```bash
git clone --branch analysis/environmental-audit https://github.com/okfrisbee/coolblocks.git
cd coolblocks
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m streamlit run app/streamlit_app.py
```

Open the local URL printed by Streamlit, normally `http://localhost:8501`.
No Landsat download, model training, account, or API key is needed to run this demonstration.
Dependency installation needs Internet access; browser map tiles and map JavaScript/CSS also load
from external services. This is not a fully offline browser application.

If you already cloned the repository, the Make equivalent is `make setup` followed by `make app`.
The Makefile uses `.venv/bin/python`, so activation is optional. On Windows, use
`py -3 -m venv .venv`, activate with `.venv\Scripts\Activate.ps1` in PowerShell, then use the
same `python -m pip` and `python -m streamlit` commands. Conda is optional: `make setup-conda`,
`conda activate coolblocks`, then `make app PYTHON=python`.

### What is included

The demo uses the existing application and its normal file paths:

| Included file | Purpose | Approximate size |
|---|---|---:|
| `data/processed/units.geojson` | 114 real Census tracts clipped to Long Beach | 64 KB |
| `results/predictions.parquet` | 338 observed/predicted tract-date rows and associated features | 32 KB |
| `results/run_metadata.json` | Source provenance, configuration, package versions, metrics, fold audit | 28 KB |

These are actual outputs of `make data features train`, not fabricated sample data. The two small
boundary/prediction files are explicitly included in Git; there is no duplicate demo dataset or
separate demo application. Published CSV evaluation outputs are also included. Raw imagery,
intermediate features, and the serialized model remain local and are recreated by the full workflow.

Follow the [field-investigation demo](docs/mvp/DEMO.md) to build and export a three-tract shortlist.

### Investigate a neighborhood

1. Start at **Observed surface temperature** and choose **Aug 29, 2023**. Use the **Hotspots**
   list beside the map, or switch to **Difference from city mean** to see how far each tract
   differs from the mean of all tracts measured that day. **Fit to city** restores the initial extent.
2. Click the map, choose a ranked tract, or use **Find tract** to select **Census tract 5702.03**. Its observed
   surface temperature was **48.2°C**, about **2.9°C above the citywide mean** and at the
   **95th percentile**. The environmental profile shows its vegetation signal (NDVI) at the
   **8th percentile**. The tract qualified for the hottest fifth on **3 of 3** observed dates.
3. Use **Compare this tract** and choose **Census tract 5440.02** as Tract B. The map marks both
   tracts, and the panel compares temperature, coverage, and environmental percentiles.
   Expand **Citywide environmental reference** for the same-date city distribution.
   Open **Find observed peers** to find measured tracts with more mapped canopy or less
   mapped impervious cover. Selecting a result fills Tract B.
4. Switch to **Recurring hotspots** for hot-date counts across all three overpasses. The
   **Hotspots** panel and **Observation history** show the available-date counts. Changing the
   profile date retains the tract and comparison selections. Missing readings are shown
   as unavailable and enter neither the hot-date total nor the available-date total.
5. In **Tract**, open **Environmental relationships** to see measured tracts on the selected date.
   **Data & methods** contains evaluation, coverage notes, and the date's CSV. Model layers are
   labeled separately in **Layer**. Tract and comparison panels also retain model estimates.

On a phone the map and active panel stack. Use **Go to tract panel** and **Back to map controls**
to move between them. The [workspace implementation notes](docs/ux-review/IMPLEMENTATION.md)
include browser screenshots and validation details.

### Build a field-investigation shortlist

Open **Shortlist** to rank tracts by the selected date's observed heat, repeat hot dates, and the
lower vegetation signal (NDVI). Under **Screening settings**, adjust the total heat weight and
split it between the selected date and recurrence. The remaining weight goes to vegetation.
That split uses one heat budget and one vegetation measure.

Set the number of tracts you can investigate. Select a result to highlight it on the map and see
its measured inputs, per-criterion points, and available dates. The CSV exports the selected
shortlist with its weights, scores, and observations. Missing inputs exclude a tract when the
corresponding criterion has a positive weight. Recurrence uses hot dates divided by dates with
qualifying observations. Rankings are relative to the eligible tracts and current settings.
Use them to screen candidates for follow-up. Infrastructure decisions need evidence about
exposure, vulnerability, and feasibility.

Each measured tract has equal weight in the same-date city mean and distributions. Percentiles
use the midpoint of each tract's rank, averaging ties. The hottest fifth includes the top 20%
of measured tracts, rounded down, with Census GEOID breaking ties at the cutoff.

Spectral signals give environmental context. Tree canopy, paved area, water availability and
air temperature require other measurements. The three summer snapshots can flag tracts for
follow-up. A long-term heat pattern needs more observations, and a causal cooling estimate
needs independent validation. See the [data and model audit](analysis/environmental_audit/FINDINGS.md)
and [relationship analysis](analysis/environmental_audit/RELATIONSHIPS.md) for the evidence.

Error in the app/download is **predicted minus observed**. Evaluation CSVs instead label their
signed residual as **observed minus predicted**; MAE and RMSE are unaffected by that sign convention.

## B. Reproduce the ML experiment

After installation, run these commands **from the repository root**, in order:

```bash
make data       # Download public Census boundaries and cropped Landsat rasters
make features   # Mask unsuitable pixels and aggregate by tract/date
make train      # Compare models with spatial CV, refit, and save all predictions
make eval       # Check saved held-out scores and summarize tract/date errors
```

Without Make, use the same active virtual environment:

```bash
python -m coolblocks.data.download --config configs/config.yaml
python -m coolblocks.features.build --config configs/config.yaml
python -m coolblocks.models.train --config configs/config.yaml
python -m coolblocks.evaluation.run_eval --config configs/config.yaml
```

The download needs Census, Planetary Computer, and Azure Blob Storage access; signing of public
Landsat asset URLs is automatic. Three fixed scene IDs, coverage thresholds, the predictor list,
model list, seed, and relative paths are in [configs/config.yaml](configs/config.yaml).
Changing the study area requires a new raw cache directory. After downloading,
`make features train eval` runs without network access. Running this workflow regenerates the
included demo outputs at their existing paths; it does not create another copy of the dataset.

The original environment and source fingerprints are recorded in
[results/run_metadata.json](results/run_metadata.json). Dependencies are declared in
[pyproject.toml](pyproject.toml) and [environment.yml](environment.yml). Versions are not locked:
use the recorded versions on Python 3.12 when investigating numerical differences. Upstream
product changes or package/platform differences may prevent bit-for-bit reproduction; compare
row counts, tract/date keys, and numeric values within tolerance, not only binary file hashes.

To recheck the included evaluation without downloading or training, run `make eval`.
To run verification:

```bash
make test lint
```

The suite checks bundled predictions and environmental calculations against the published
audits. It exercises date and map selection, simulated tract clicks, missing observations,
comparison, and environmental indicator selection. These checks run on a clean checkout
without imagery downloads. Small artificial fixtures test software behavior only.

## Submission verification

Verified on Linux with Python 3.12.3 in a fresh virtual environment from tracked files:

- `make setup` and `pip check` succeeded. The app started on bundled data and its health
  endpoint returned HTTP 200.
- `make test lint eval` passed. All 60 tests passed, and `make eval` reproduced the
  pilot model's reported held-out scores.
- The supplemental data archive regenerated byte-for-byte from its verified source cache.
  The nine-date model evaluation regenerated identical result CSVs in both environments.
  The clean environment recorded its newer scikit-learn version in the run manifest.
- A live Chromium review checked desktop and 390 px / 320 px widths, tract selection,
  comparison, recurrence, shortlist export, and the map overlay when base tiles were blocked.
  See the [desktop workspace](docs/mvp/workspace.jpg), [observed peers](docs/mvp/observed-peers.jpg),
  and [phone map](docs/mvp/mobile.jpg). This was an implementation walkthrough without stakeholder sessions.

The tests emit a deprecation warning from the planetary-computer dependency. The browser still
needs access to external resources for the basemap and map components. The application itself
uses the bundled tables without fetching Landsat imagery.

## How it works

```mermaid
flowchart LR
    Sources["Public Landsat + Census"] --> Prepare["download.py + build.py"]
    Prepare --> Features["Tract/date feature table"]
    Features --> Train["train.py: spatial CV + final fit"]
    Train --> Outputs["Predictions, metrics, run metadata"]
    Outputs --> App["Streamlit map + tract comparison"]
    Prepare --> Boundaries["Clipped tract polygons"]
    Boundaries --> App
    Outputs --> Verify["run_eval.py: verify held-out metrics"]
```

The included outputs enter directly at the map stage; reproduction starts at public source data.

1. [`download.py`](src/coolblocks/data/download.py) resolves three scene IDs pinned in
   [`config.yaml`](configs/config.yaml), downloads Census 2023 generalized place/tract boundaries,
   and caches only the Landsat raster windows around Long Beach. A manifest records source URLs,
   scene timestamps, and SHA-256 checksums (file fingerprints).
2. [`build.py`](src/coolblocks/features/build.py) clips Los Angeles County tracts to Long Beach,
   removes empty and line-only intersections, applies Landsat scaling and quality masks, and
   averages LST, NDVI, NDBI, and NDWI over the **same pixels** in each tract/date. Observations
   need at least 30 valid pixels and 50% valid coverage. Coverage includes water in its denominator;
   water pixels cannot contribute to the means.
3. [`train.py`](src/coolblocks/models/train.py) compares mean, linear, and Random Forest models.
   The existing five-fold `GroupKFold` approach holds out entire tracts, including all their dates.
   Only NDVI, NDBI, and NDWI enter the model. It saves every held-out prediction, selects the model
   with lowest mean fold MAE, and refits that model on all observations.
4. [`run_eval.py`](src/coolblocks/evaluation/run_eval.py) checks the spatial audit and recomputes
   pooled held-out metrics, then summarizes the selected model's errors by tract and date.
5. [`streamlit_app.py`](app/streamlit_app.py) reads the outputs.
   [`environmental.py`](src/coolblocks/environmental.py) calculates same-date ranks, hot-tract
   counts, and hotter/cooler group means from the observed rows. The app and audit scripts
   share these calculations. The app keeps one Leaflet map mounted and updates the thematic
   overlay and selection outlines separately. Tract and comparison panels use the same citywide
   reference. Predicted and observed maps share a fixed temperature scale across dates.
   Prediction error uses a cool-to-warm scale centered on zero.

The canonical pilot training pipeline retains the original masking, spectral indices, model
constructors, metrics, and spatial splitting. Supplemental land cover, SVI and weather feed
separate research and context tables. The app's screening score uses observed heat, recurrence
and NDVI. See [supplemental data and research](#supplemental-data-and-research).

## Verified results

Five-fold spatial validation; mean ± sample standard deviation across folds:

| Model | MAE (°C) | RMSE (°C) | R² |
|---|---:|---:|---:|
| Mean baseline | 2.100 ± 0.188 | 2.748 ± 0.291 | −0.010 ± 0.016 |
| Linear regression | 1.989 ± 0.154 | 2.652 ± 0.280 | 0.050 ± 0.150 |
| Random Forest | 1.984 ± 0.269 | 2.594 ± 0.395 | 0.079 ± 0.264 |

Random Forest is selected by mean fold MAE. Its improvement over linear regression is tiny;
these results do not establish a meaningful superiority. Low R² indicates limited predictive
explanation. The same folds are used for selection and reporting, so this is exploratory evaluation.

See [fold metrics](results/cv_metrics_by_fold.csv), [pooled metrics](results/pooled_oof_metrics.csv),
[run provenance and fold memberships](results/run_metadata.json). Pooled metrics combine all held-out rows;
they differ from averaging fold scores. No future-date accuracy has been measured.

## Outputs and temperature labels

| File | Meaning |
|---|---|
| `data/raw/MANIFEST.json` | Sources, scene timestamps, cached-file checksums |
| `data/processed/features.parquet` | Observed LST and predictor means per tract/date |
| `data/processed/coverage.csv` | All candidate tract/dates and acceptance status |
| `data/processed/units.geojson` | City-clipped tract polygons |
| `results/oof_predictions.csv` | All models' **spatially held-out** predictions used for evaluation |
| `results/predictions.parquet` | Observations, selected model's fitted estimates, and held-out estimates |
| `results/model.joblib` | Final fitted model, ordered predictor names, and settings |
| `results/error_by_*.csv` | Selected model's held-out errors by date and tract |
| `data/processed/neighborhoods.geojson` | Latest date's joined observations/estimates, for export |

`observed_lst_celsius` is the mean USGS satellite retrieval, not a thermometer reading.
`oof_predicted_lst_celsius` is predicted without training on that tract.
`predicted_lst_celsius` in `predictions.parquet` comes from the final model fitted on all rows:
its `prediction_type` is **fitted_in_sample** and it is not used to report accuracy or shown on the map.
All estimates use same-date satellite predictors; they are not forecasts.

Only the small demo boundaries and prediction table are included from generated geographic/binary
outputs. Raw imagery, other processed datasets, and the serialized model are ignored by Git.
Small CSV results and run metadata are retained for review. There is no database or hosted backend.

## Scientific boundaries

The pilot model uses three summer dates, clipped Census tracts and coarse thermal resolution. Its
spatial evaluation holds out tracts and uses no geographic buffer or temporal holdout. The
separate nine-date research adds area and year holdouts. Both evaluations lack field validation
and calibrated uncertainty. The app supports planning follow-up and has no validated estimates
of intervention effects.
See the [data sheet](docs/data_sheet.md), [model card](docs/model_card.md),
[evaluation plan](docs/evaluation_plan.md), and [limitations](docs/limitations.md).

## Team

Kevin Luu, Fristine Sok, Eric Lee, Yasasvi Kotagiri

## Supplemental data and research

The app includes 2023 mapped canopy and impervious-cover estimates, coastal context, and
airport weather matched before the overpass. Open a tract's observation history to see
additional summer 2022 and 2024 readings. These supplemental scenes do not change the three
2023 dates used by the main map and recurrence screening. See the
[environment archive and reproduction instructions](docs/mvp/ENVIRONMENT.md).

The [retrospective model evaluation](docs/mvp/MODEL-EVALUATION.md) compares area, year, and joint
holdouts on the nine dates. The strongest research candidate uses mapped physical context and
airport temperature. **Data & methods → Nine-date research evaluation** summarizes the result.
The [observed comparison rationale](docs/mvp/SCENARIOS.md) documents the peer screening method
and the evidence needed before offering hypothetical cooling estimates.

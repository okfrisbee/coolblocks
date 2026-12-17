# CoolBlocks · Long Beach surface heat

CoolBlocks helps planning teams find neighborhoods with relatively hot surfaces, investigate
environmental context, compare candidates and build a field-visit shortlist. The historical map
uses **5,608 measured tract observations across 51 June–September dates from 2022 through 2026**.
The study area has 114 city-clipped Census tracts.

## Run the bundled demo

Use Python 3.11+ (verified on Python 3.12). From a terminal:

```bash
git clone --branch analysis/environmental-audit https://github.com/okfrisbee/coolblocks.git
cd coolblocks
make setup
make app
```

Open the local URL printed by Streamlit, normally `http://localhost:8501`. The app starts on
bundled real data and a local Census basemap. It requires no imagery download, retraining or
API key. Installation and the Leaflet browser libraries use the network.

Without Make, create and activate a virtual environment, run `python -m pip install -e .`,
then `python -m streamlit run app/streamlit_app.py`. On Windows the PowerShell activation
command is `.venv\Scripts\Activate.ps1`.

## Investigate historical heat

- **Identify tracts.** Start with **Historical relative heat** to see average surface heat
  above or below the same-date city mean. Switch to **Recurring hotspots** for the share of
  qualifying observations in the hottest fifth. Other layers show mapped 2023 canopy and
  impervious cover and 2022 national CDC/ATSDR SVI.
- **Inspect and compare.** Select a tract for heat, observation counts and environmental
  context. Open **Seasonal summaries and individual readings** for date-level detail. In
  **Compare**, both tracts use the shared readings that qualify under the same seasonal
  coverage rules. On phones, **Go to tract panel** and **Back to map controls** link the two
  parts of the stacked workspace.
- **Rank and export.** In **Shortlist**, set the number of tracts you can investigate and
  adjust the weights. One heat budget is split between historical relative heat and
  recurrence. The remainder goes to low mapped canopy. Expand **Why this rank** for the
  measured inputs and points, then download the CSV.
- **Open pilot and model details.** Go to **Data & methods** at the bottom of the information
  panel for coverage, the historical summary CSV, and model evaluation. Choose **Open 2023 pilot
  data and model diagnostics** for the earlier date maps, observed peers and prediction layers.

Read the [field-investigation demo](docs/mvp/DEMO.md) for a three-tract example, and
[Scientific and product limitations](docs/limitations.md) for the proper interpretation.
Choose **Light**, **Dark**, or **System** from the upper-right menu.
[Basemap, visual design and desktop captures](docs/cartography/DESIGN.md)

## Reproduce the historical archive and analysis

```bash
make history
.venv/bin/python analysis/historical_heat/run.py
.venv/bin/python -m coolblocks.evaluation.historical_models
make test lint eval
```

`make history` is the only step above that needs satellite access on a cold cache. It uses
the pinned candidate catalog and crops seven bands to the city window. The other analyses
read bundled tract tables. All model outputs remain separate from the canonical pilot.
[Archive, coverage and sources](docs/mvp/HISTORICAL-DATA.md) ·
[Historical aggregation and sensitivity checks](analysis/historical_heat/README.md) ·
[Expanded model evaluation](docs/mvp/HISTORICAL-MODELS.md)

## Reproduce the 2023 pilot ML experiment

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

## Verification

Clean-install and browser evidence is recorded in [PROGRESS.md](PROGRESS.md). The
[cartographic review](docs/cartography/DESIGN.md) shows the historical workspace, comparison,
and shortlist in both desktop themes. The walkthrough was an internal design review.

## How the canonical pilot pipeline works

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

## Verified pilot model results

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

## Earlier supplemental research

The app includes 2023 mapped canopy and impervious-cover estimates, coastal context, and
airport weather matched before the overpass. Open a tract's observation history to see
additional summer 2022 and 2024 readings in the 2023 pilot workspace. The separate historical
archive now drives the default map and screening. See the
[environment archive and reproduction instructions](docs/mvp/ENVIRONMENT.md).

The [retrospective model evaluation](docs/mvp/MODEL-EVALUATION.md) compares area, year, and joint
holdouts on the nine dates. The strongest research candidate uses mapped physical context and
airport temperature. **Data & methods → Nine-date research evaluation** summarizes the result.
The [observed comparison rationale](docs/mvp/SCENARIOS.md) documents the peer screening method
and the evidence needed before offering hypothetical cooling estimates.

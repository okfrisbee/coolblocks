# CoolBlocks

**Which parts of Long Beach get hottest, and can a model estimate it from satellite images?**

CoolBlocks uses public Landsat satellite data and machine learning to estimate land surface
temperature for 114 Long Beach census tracts. The results are shown on an interactive map.

![Predicted temperature, observed temperature, and prediction error maps for Long Beach](docs/images/temperature-maps.png)

> **Surface temperature** is how hot the ground and rooftops are. It is not the air temperature
> people feel, and CoolBlocks does not forecast the weather.

## Run the demo

You need Python **3.11 or newer** and an internet connection. The data and results are included,
so there is nothing to train and no account or API key to set up.

**Mac / Linux**

```bash
git clone https://github.com/okfrisbee/coolblocks.git
cd coolblocks
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m streamlit run app/streamlit_app.py
```

**Windows (PowerShell)**

```powershell
git clone https://github.com/okfrisbee/coolblocks.git
cd coolblocks
py -3 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e .
python -m streamlit run app/streamlit_app.py
```

The map opens at `http://localhost:8501`.

### Try this first

1. Choose **Aug 29, 2023** and **Predicted temperature**.
2. Select **Census tract 5440.02**. You should see **48.4°C** predicted, **46.5°C** observed, and
   an error of **+1.9°C**.
3. Switch to **Observed temperature**, then **Prediction error**.
4. Click **Compare this tract** and set **Tract B** to **Census tract 5775.04**, one of the
   model's largest misses.

## How it works

```mermaid
flowchart LR
    A["Landsat images +<br/>census tracts"] --> B["Remove clouds<br/>and water"]
    B --> C["Average each tract:<br/>vegetation, buildings, water"]
    C --> D["Train and compare<br/>3 models"]
    D --> E["Interactive map"]
```

The model sees three satellite measures for each tract:

| Measure | What it responds to |
|---|---|
| NDVI | Vegetation |
| NDBI | Built-up surfaces |
| NDWI | Water and moisture |

The dataset has **338 observations** from three dates: July 12, August 5, and August 29, 2023.
We test with five-fold cross-validation that holds out whole tracts, so every prediction on the map
comes from a model that never saw that tract.

## Results

| Model | Average error (MAE, °C) | RMSE (°C) | R² |
|---|---:|---:|---:|
| Mean baseline | 2.100 ± 0.188 | 2.748 ± 0.291 | −0.010 ± 0.016 |
| Linear regression | 1.989 ± 0.154 | 2.652 ± 0.280 | 0.050 ± 0.150 |
| **Random Forest** | **1.984 ± 0.269** | **2.594 ± 0.395** | **0.079 ± 0.264** |

Values are the mean ± standard deviation across the five folds.

**What this means:** Random Forest had the lowest error, but it only slightly beat always guessing
the average. These three measures alone explain little of the difference in temperature between tracts.
CoolBlocks is a working prototype, not an accurate predictor.

## Limitations

- It covers only three clear summer days in 2023.
- It has not been tested on future dates, other cities, or ground measurements.
- The same folds were used to choose and score the model, so the scores may be optimistic.
- It does not show that trees cause cooling, and should not be used to rank neighborhoods for funding.

See the full [limitations](docs/limitations.md).

## Project structure

```text
coolblocks/
├── app/streamlit_app.py    Interactive map
├── configs/config.yaml     Dates, features, and model settings
├── data/                   Census tract boundaries
├── docs/                   Detailed documentation
├── results/                Predictions and scores
├── src/coolblocks/
│   ├── data/               Download and clean satellite images
│   ├── features/           Build the tract table
│   ├── models/             Train and compare models
│   ├── evaluation/         Split the data and score models
│   └── prioritization/     Early experiment, not used by the app
└── tests/                  Automated tests
```

## Learn more

| Document | What it covers |
|---|---|
| [Reproducing the project](docs/reproducing.md) | Rerun the download, training, and evaluation |
| [Data sheet](docs/data_sheet.md) | Data sources and cleaning rules |
| [Model card](docs/model_card.md) | Model details and where it fails |
| [Evaluation plan](docs/evaluation_plan.md) | How we tested it |
| [References](docs/references.md) | Papers and data sources |

To run the tests: `python -m pytest`

## Team

Kevin Luu, Fristine Sok, Eric Lee, Yasasvi Kotagiri

CECS 458/558, California State University, Long Beach, Fall 2026

## License

See [LICENSE](LICENSE).

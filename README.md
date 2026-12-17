# CoolBlocks

**Which parts of Long Beach tend to have the hottest surfaces?**

CoolBlocks maps **5,608 Landsat observations** across **114 Census tracts** from **51 summer
dates in 2022–2026**. Explore recurring hotspots, compare neighborhoods, and export a shortlist
for field investigation. The bundled map runs without a tile service or API key.

![Historical surface heat across Long Beach](docs/mvp/history-workspace.jpg)

Surface temperature describes the ground and rooftops measured during satellite overpasses.
CoolBlocks supports field screening. Air exposure, intervention effects, and funding decisions
require additional evidence. [Study limitations](docs/limitations.md)

## Run the demo

Use Python **3.11 or newer**. Install dependencies once, then open the local URL printed by Streamlit.

```bash
git clone https://github.com/okfrisbee/coolblocks.git
cd coolblocks
make setup
make app
```

On Windows or without Make, set up a virtual environment and run `python -m pip install -e .`
followed by `python -m streamlit run app/streamlit_app.py`. On Windows PowerShell, activate it
with `.venv\Scripts\Activate.ps1`. The app uses bundled observations, so startup requires no
imagery download or model training. Installation and the Leaflet browser libraries use the network.

## Investigate historical heat

1. Start with **Historical relative heat** to see warmer and cooler surfaces relative to the
   same-date city average. Open **Recurring hotspots** to look for repeat heat.
2. Open a Census tract to see its observation coverage, seasonal readings, canopy, impervious
   cover and community context. Compare two tracts using their shared dates.
3. In **Shortlist**, adjust the weights for relative heat, recurrence, and low canopy. Open
   **Why this rank** to see the inputs and download the shortlist as CSV.
4. Open **Data & methods** at the bottom of the panel for historical research, data downloads,
   and the 2023 pilot maps and model diagnostics. Choose **Light**, **Dark**, or **System**
   from the upper-right menu.

[Field-investigation demo](docs/mvp/DEMO.md) · [Cartographic design and sources](docs/cartography/DESIGN.md)

## Research and verification

- [Historical data and coverage](docs/mvp/HISTORICAL-DATA.md) explains the 2022–2026 archive.
- [Indicator methods and sensitivity](analysis/historical_heat/README.md) explains how rankings
  account for uneven sampling.
- [Historical model evaluation](docs/mvp/HISTORICAL-MODELS.md) compares predictions with observed
  history. The historical map and shortlist use observed data.
- [Reproducing the 2023 pilot](docs/reproducing.md) covers its download, training, and evaluation.
  [Pilot result maps](docs/images/temperature-maps.png) · [Model card](docs/model_card.md) ·
  [References](docs/references.md)

Run `make test lint` to verify the code. The
[environmental audit branch](https://github.com/okfrisbee/coolblocks/tree/analysis/environmental-audit)
contains the exploratory analyses and design iterations.

## Team

Kevin Luu, Fristine Sok, Eric Lee, Yasasvi Kotagiri

CECS 458/558, California State University, Long Beach, Fall 2026

## License

See [LICENSE](LICENSE).

# Map workspace implementation

Increment 1.3.1

CoolBlocks opens on observed land surface temperature. The toolbar holds one layer selector, one observation date, and one tract finder. In the desktop workspace the ranked list, tract profile, comparison, and methods share the panel beside the map. On phones the map and active panel stack, with links between the map controls and panel.

## Reading the workspace

- **Hotspots** ranks the selected day's hottest fifth. In **Recurring hotspots**, that list ranks all tracts by hot dates, then available dates. The map legend shows hot-date count. The panel and observation history show availability.
- **Tract** can be opened from the map, a ranked row, the tract finder, or the panel navigation. It puts temperature, the same-date city difference, temperature percentile, and coverage first. The citywide environmental reference and observed relationship chart are expandable.
- **Compare** keeps both tracts on the same observation date and marks them as A and B on the map. The selectors retain a tract with a missing reading and the corresponding table entries say unavailable. The citywide environmental reference and held-out model estimates are available underneath.
- **Data & methods** contains the selected-day CSV, source and coverage definitions, limitations, and spatial validation metrics. The layer selector uses the **Model** prefix for the two diagnostics, and the methods panel links directly to each one.

The live map uses Leaflet through Streamlit. One map instance owns zoom and pan. Layer/date changes and selections update a separate thematic overlay with persistent outlines. The on-map **Fit to city** resets the viewport. The basemap uses the existing attributed OpenStreetMap tiles in a muted style, and the tract overlay and legend retain their data and color when the tile requests fail.

## Screenshot review

- [Default observed workspace](screenshots/workspace.jpg)
- [Selected tract and environmental profile](screenshots/tract.jpg)
- [Comparison with A and B marked on the map](screenshots/compare.jpg)
- [Recurring hotspots](screenshots/recurrence.jpg)
- [Mobile layout at 390 px](screenshots/mobile-390.jpg)
- [320 px tile fallback](screenshots/mobile-320.jpg)

The live-browser review covered the initial 1366 × 768 desktop viewport and the complete workflow at desktop width. It checked map clicks, zoom and map-instance continuity, pair selection, ranked-row keyboard focus, July missing observations, the NDWI plot, model diagnostics, and CSV export. At 390 px and 320 px the map fit without horizontal page overflow. Blocking basemap requests left the tract geometry visible at 320 px.

## Repeat the browser check

Run `make app` in one terminal. In a second terminal, install Playwright in a temporary directory and run the [browser smoke test](../../tests/browser/workspace.cjs) from the repository root. It defaults to the same local URL as `make app`. Use `COOLBLOCKS_APP_URL` to check a different local port.

```sh
npm install --prefix /tmp/coolblocks-browser-test playwright
/tmp/coolblocks-browser-test/node_modules/.bin/playwright install chromium
NODE_PATH=/tmp/coolblocks-browser-test/node_modules node tests/browser/workspace.cjs /tmp/coolblocks-captures
```

The observations and predictions still come from the bundled pipeline outputs. Temperature is satellite-observed land surface temperature, and recurrence describes three overpasses. The validation here checks application behavior. Planner usability sessions and the additional evidence needed for prioritization or scenario modeling remain separate follow-up work.

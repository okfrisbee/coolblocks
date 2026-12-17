# CoolBlocks cartographic refinement

The historical map remains the main workspace. A thin layer and search bar connects the header
to the map. Ranked results, tract profiles, comparison and screening share a bordered context
panel. **Data & methods** is at the foot of that panel below the scrolling detail area. Choose
**Light**, **Dark**, or **System** from the upper-right Streamlit menu. The appearance controls
support keyboard navigation.

## Basemap choice

| Approach | Assessment |
|---|---|
| Standard OpenStreetMap raster tiles | Good surrounding context. Even after desaturation, the street grid, feature labels and thematic fill competed at the scale of the study. [OpenStreetMap tile policy](https://operations.osmfoundation.org/policies/tiles/) |
| CARTO Positron and Dark Matter | The restrained palette and splits for map detail and labels are useful references. CARTO requires an issued API key and attribution to CARTO and OpenStreetMap. Free use is subject to the provider's terms and quotas. [Styles and endpoints](https://carto.com/location-data-services/basemaps/) · [CARTO terms](https://carto.com/legal/basemap-terms/) |
| Bundled Census vectors | The selected design. The roughly 155 KB bundle includes the study boundary, coast and major water features, Interstate and state primary routes, and a few place names. It needs no tile service, account or API key. The map credits the U.S. Census Bureau. [TIGER/Line downloads](https://www.census.gov/geographies/mapping-files/time-series/geo/tiger-line-file.html) · [Census citation guidance](https://www.census.gov/about/policies/citation.html) |

The bundle uses public 2023 Census cartographic place boundaries and TIGER/Line geography for
the southern Los Angeles County area. The downloaded files and generated bundle are fingerprinted
in [provenance.json](../../data/cartography/provenance.json). The generation command reads local
source archives if available and obtains the published archives otherwise.

```sh
.venv/bin/python -m coolblocks.data.cartography
```

## Rendering

Leaflet draws water and roads first. The regional mask is the rectangular atlas extent minus the
actual Long Beach municipal geometry. It follows interior and exterior rings, including the
Signal Hill enclave. The mask is behind tract data. A light water tint over the tract fills
helps identify the harbor and the broad coastal edge. Labels and the municipal perimeter
are separate from tract fills. A foreground selection pane carries solid A and dashed B
outlines and comparison badges. The mask, labels and selection outlines allow pointer
events to pass through to the tract layer.

The initial full-detail map was reviewed against intermediate and nearly opaque masks. We
compared 0%, 28%, 47%, and 94% in light and 47% and 94% in dark. The near-opaque mask hid the
coast and useful road connections. The current 57% mask and subtle blur on regional roads,
water and labels keep the surroundings visible. The city boundary and tract layer stay sharp.
Light and dark map palettes use the same bins. The relative-heat
scale separates cool blues, a neutral band, and warm tones. Dashed gray features indicate
missing data. [Nearly hidden light variant](https://github.com/okfrisbee/coolblocks/blob/9a590f9/docs/cartography/mask-heavy-light.jpg) · [Nearly hidden dark variant](https://github.com/okfrisbee/coolblocks/blob/9a590f9/docs/cartography/mask-heavy-dark.jpg)

Theme changes repaint CSS colors on an existing map. Streamlit handles native controls,
tables and charts and supplies appearance colors to the embedded frame. Tests cover
selection, pan and zoom continuity, comparison and shortlist weights during theme switching.
The desktop map height adapts to shorter viewports. Ranked rows use aligned labels and
stronger measurement text, with presentation changes only to the rankings.

## Desktop review

| Workspace | Light | Dark |
|---|---|---|
| Historical map | [Map](../mvp/history-workspace.jpg) | [Map](dark-workspace.jpg) |
| Tract profile | [Profile](https://github.com/okfrisbee/coolblocks/blob/9a590f9/docs/cartography/light-tract.jpg) | [Profile](https://github.com/okfrisbee/coolblocks/blob/9a590f9/docs/cartography/dark-tract.jpg) |
| Seasonal readings | [Chart](https://github.com/okfrisbee/coolblocks/blob/9a590f9/docs/cartography/light-series.jpg) | [Chart](https://github.com/okfrisbee/coolblocks/blob/9a590f9/docs/cartography/dark-series.jpg) |
| Comparison | [Comparison](https://github.com/okfrisbee/coolblocks/blob/9a590f9/docs/mvp/history-compare.jpg) | [Comparison](https://github.com/okfrisbee/coolblocks/blob/9a590f9/docs/cartography/dark-compare.jpg) |
| Shortlist | [Shortlist](https://github.com/okfrisbee/coolblocks/blob/9a590f9/docs/mvp/history-shortlist.jpg) | [Shortlist](https://github.com/okfrisbee/coolblocks/blob/9a590f9/docs/cartography/dark-shortlist.jpg) |
| Supporting evidence | [Methods](https://github.com/okfrisbee/coolblocks/blob/9a590f9/docs/cartography/light-methods.jpg) | [Methods](https://github.com/okfrisbee/coolblocks/blob/9a590f9/docs/cartography/dark-methods.jpg) |

We inspected desktop widths of 1366 and 1440 px, including the pilot at 1366×768. Chromium
checked keyboard theme selection, map pan and selection through the layered panes, data and
methods navigation, recurrence, comparisons, pilot diagnostics, and CSV export. The browser
checks enforce 4.5:1 contrast for the tested legend and attribution text in both themes.
This was an internal design walkthrough. Mobile-specific review and adjustments were deferred
at the user's request. [Contrast criterion](https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum)

The atlas is a generalized local orientation map. It includes a small selection of roads and
labels and omits street-level detail. External basemap tile failures have no impact on this
bundle. The standard Folium/Leaflet browser libraries still load over the network.

## Browser regression checks

Start the app with `make app`. Install Playwright separately and use its Chromium browser.
Set `NODE_PATH` to the directory containing the Playwright package if it is installed outside
the checkout. The scripts accept a screenshot output directory as their first argument and
`COOLBLOCKS_APP_URL` when the server uses a different port.

```sh
COOLBLOCKS_BROWSER_DESKTOP_ONLY=1 node tests/browser/historical.cjs /tmp/coolblocks-light
COOLBLOCKS_BROWSER_DESKTOP_ONLY=1 COOLBLOCKS_BROWSER_THEME=dark \
  node tests/browser/historical.cjs /tmp/coolblocks-dark
COOLBLOCKS_BROWSER_DESKTOP_ONLY=1 node tests/browser/workspace.cjs /tmp/coolblocks-pilot
```

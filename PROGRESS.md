# CoolBlocks MVP progress

## Stage 1 · Product experience review

- Baseline is `cb86523` on `analysis/environmental-audit`. The redesigned Streamlit and Leaflet workspace already links the map, hotspot list, tract evidence, and comparison. It uses the bundled Long Beach pilot.
- In progress — rerun a first-time browser walkthrough and address significant friction before adding screening.
- Review references — Tree Equity Score and Felt patterns in [the UX proposal](docs/ux-review/PROPOSAL.md). Previous browser results and screenshots are in [the implementation notes](docs/ux-review/IMPLEMENTATION.md).
- Design constraints — retain the working map shell and analysis code. Treat all rankings as screening using measured tract context. Keep observational, predictive, and causal statements distinct.
- Known limits — three summer 2023 overpasses, four missing tract-date observations, and limited predictive evidence from the current spectral-only model. No stakeholder sessions have been conducted in this thread.
- Next action — launch the current app, rerun the Chromium workflow, inspect captures, and verify first-time purpose, navigation, and evidence discoverability.
- Resume — read this file and check `git status --short --branch` and `git log -5 --oneline`. Continue from the latest verified checkpoint below. The six-stage submission scope was provided in the project conversation.

### Stage 1 review and iteration

- Inspected baseline desktop map, tract/compare/recurrence screens, and phone capture from a live Chromium replay. The preserved map shell supports investigation and comparison. Remaining friction was the lack of a plain-language first action, a percentile label wrapping away from its value, and model layers repeating observational context.
- Added a short invitation to investigate from the hotspot list, tightened the percentile label, and labeled model layers as spatial-validation estimates at the map. No scientific calculations changed. Files: `app/streamlit_app.py`, `PROGRESS.md`.
- Next action: rerun Chromium and the tests, then record verification and commit this checkpoint before implementing Stage 2.
- Verified the refined workflow in Chromium, including the observed map, comparison at retained zoom, recurrence, keyboard focus, missing observations, model diagnostics, CSV, 390 px and 320 px layouts, and a blocked-tile fallback. Inspected the new [workspace](docs/mvp/workspace.jpg) and [tract](docs/mvp/tract.jpg) captures. All 48 tests passed and lint passed, with one existing dependency warning. This is an expert walkthrough rather than stakeholder feedback. The geographic context and progressive disclosure are cohesive enough to proceed.

## Stage 2 · Configurable neighborhood screening

- Next action — use the existing weighted scoring primitive. Create a two-part weighting control so current heat and recurrence share one heat budget, while vegetation deficit receives the remainder. Use one vegetation indicator, explain per-criterion points and exclusions, and synchronize map, ranking, and CSV. Validate the full workflow before beginning data expansion.

### Stage 2 implementation

- Added a Shortlist state to the same map workspace, with settings for a total heat budget and the current-heat/recurrence split. Defaults allocate 49% to current heat, 21% to observed recurrence, and 30% to low NDVI. Only one vegetation signal enters the score. The map, selectable ranks, per-criterion explanation, and downloadable list share the same result table.
- Missing weighted inputs produce an unranked tract with a reason. Recurrence-only settings retain tracts when that day's LST is missing but repeat history exists. Recurrence uses the fraction of available dates and shows its numerator and denominator. Min-max scaling is among eligible tracts. GEOID resolves ties at the export limit. The map score is a screening score with no validated intervention or funding interpretation.
- Files: `src/coolblocks/prioritization/screening.py`, `app/streamlit_app.py`, `tests/test_screening.py`, `tests/test_streamlit_app.py`, `tests/browser/workspace.cjs`, `README.md`.
- Focused tests passed for weights and component points, missing inputs, recurrence-only eligibility, ties and shortlist size, shared map state, and UI explanation. Full browser workflow is running before the Stage 2 commit.
- Stage 2 verified. All 52 tests and lint passed. Chromium exercised the July exclusion, recurrence-only reweighting, linked rank selection, preserved viewport, explanation, and 10-row CSV. The first visual pass showed the breakdown pushing results down, so it now opens on demand. The final [shortlist capture](docs/mvp/shortlist.jpg) shows the eligible count, selected rank and nearby results. Browser results from the earlier workflows also passed.

## Stage 3 · Targeted environmental data expansion

- Next action — find authoritative, reproducible 2023 percent canopy and imperviousness for the existing tract geography. Investigate nearby shoreline geometry, overpass weather, vulnerability data, and extra comparable Landsat scenes. Use small reproducible extracts rather than overwriting verified production artifacts. Record licensing, temporal alignment, quality, effort, contribution, and blockers by candidate.

### Stage 3 implementation

- Downloaded six isolated Landsat crop sets and reused the production feature builder. All six yielded coverage, producing 670 supplemental rows. The original app layers, pilot dates, and predictions remain distinct.
- Integrated 2023 canopy and impervious cell means, TIGER ocean/bay distance, 2022 national SVI rank, and Long Beach Airport overpass weather. All 114 tracts have physical cover and coast distance. SVI has 109 valid tracts. Air temperature and dew point cover all nine dates, with one wind value unavailable. The tract profile exposes cover and context, and history exposes additional observed readings.
- MRLC WCS 2.0 temporal requests returned XML errors. WCS 1.0 gave native-scale 2023 values distinct from 2022 for both rasters. The attempted state-specific CDC filename returned 404 and was replaced by the official national table, explicitly labeled as national.
- Ran the archive builder from the verified cache and compared every output, including provenance, byte-for-byte. Source/window licensing and expected limitations are in `docs/mvp/ENVIRONMENT.md`. Tests verify geographies, scene keys, hashes, NOAA QC, range limits, UI provenance, and that only the three pilot dates appear in the selector.
- Next action — finish the full tests and live test of tract archive access, then commit Stage 3 before model evaluation.
- Verified Stage 3 in Chromium, including mapped land cover in the [environment profile](docs/mvp/environment-profile.jpg), archived history, the unchanged 2023 primary workflow, and shortlist CSV. Offline regeneration matched the checked-in bundle byte-for-byte. All 55 tests and lint passed, with the existing dependency warning. The isolated Landsat downloads and crop builder completed for all six requested scenes.

## Stage 4 · Evaluate meaningful ML improvement

- Next action — evaluate the nine observed scenes with held-out tracts, held-out years, and joint geographic/year holdouts. Compare simple mean, airport, low NDVI, and measured-history rules with existing linear/forest architectures on spectral, physical, and combined predictor groups. Quantify both temperature error and capture of observed hot tracts. Do not replace production artifacts without evidence for the deployment use case.

### Stage 4 evaluation

- Added `src/coolblocks/evaluation/environment_models.py`. It prepares 1,008 paired observations over nine dates, keeping neighboring tracts in north–south geographic bands. Protocols hold out each band, each year, and each year/band jointly. Every candidate is scored exactly once per row within a protocol.
- Models reuse the production registry and compare spectral, physical-plus-airport, and combined inputs. No model includes SVI. Baselines include training mean, airport plus a training offset, date mean where same-date observations are known, low vegetation rules, and same-tract historical recurrence where prior observations are available. Report both regression and daily hottest-fifth shortlist capture. Report feature associations after centering by observation date.
- Next action — inspect results, verify the artifact hashes and split isolation, and decide if any candidate merits production use. Keep the validated pilot predictions until this review is complete.
- Verified all 58 tests, lint, the complete Chromium flow including the research diagnostics, and byte-for-byte regeneration of the nine-date evaluation. Physical-plus-airport linear regression led the joint holdout with 2.23°C MAE and 129 of 196 observed hottest-fifth slots captured. The 2024 forward check and low-coverage errors did not justify replacing the pilot model or claiming missing-area accuracy. Details and alternatives are in [the model evaluation](docs/mvp/MODEL-EVALUATION.md).

## Stage 5 · Evaluate scenarios and observed alternatives

- Next action — document why cross-sectional land-cover measurements and retrospective validation cannot support intervention estimates. Add an optional, same-date observed peer comparison to the existing Compare panel. Use actual accepted measurements, show matching criteria and any missing/no-peer states, and verify the browser interaction before committing.
- Implemented same-date observed peers for more mapped canopy or less mapped impervious cover in Compare. Eligible peers have complete mapped context and accepted surface observations. Fixed screening tolerances use the other cover measure and distance from marine waters. Selection updates Tract B and keeps the shared map/date. Short examples and a coverage replay are in [the scenario rationale](docs/mvp/SCENARIOS.md).
- Peer coverage across three dates was 94/110, 98/114, and 98/114 for mapped canopy and 92/110, 96/114, and 96/114 for impervious cover. These are screening choices, and there are no before/after cover measurements to validate a hypothetical temperature response. No scenario estimate was added.
- Next action — finish the tests and inspect the browser peer workflow before committing Stage 5.
- Stage 5 verified. All 60 tests and lint passed. Chromium selected a lower-impervious peer for tract 5702.03, updated the B marker, preserved the viewport, and passed the earlier workflows. Visual review showed the peer results fit beside the map. Empty search and missing reference cases are covered by automated tests.

## Stage 6 · Final validation and demo

- Next action — check desktop and phone captures end to end, including the discoverability of measured peers. Verify a fresh tracked checkout with a new environment, health check, complete browser run and reproducibility checks. Prepare a field-investigation demo with verified values and link it from the README.
- Refined the final comparison layout after reviewing the clean-install browser captures. The navigation fits the desktop context panel in one row. Peer search appears next to the comparison controls, and the measured temperature difference appears above its optional details. Added phone navigation and measured peer assertions to the browser replay.
- A fresh `git archive` checkout with a new Python 3.12.3 environment passed `make setup`, `pip check`, `make test lint eval`, and the local health check. All 60 tests passed with the existing dependency warning. The environmental archive replay matched the four published files. The nine-date evaluation regenerated all seven CSVs byte-for-byte, with the fresh environment recording scikit-learn 1.10.0 instead of 1.9.1 in the manifest. Stage 4 also verified an exact replay with 1.9.1.
- The [field-investigation demo](docs/mvp/DEMO.md) follows a planner checking observed heat, recurrence and cover, choosing a measured peer, and ranking and exporting a three-tract field shortlist. Verified the example scores and rank changes against the bundled data using the same screening functions.
- Verified the final Chromium run on the fresh install. Map selection, viewport continuity, measured peer selection, recurrence, environmental evidence, missing data, technical diagnostics, exports, mobile anchor navigation and the tile fallback passed. Inspected the [workspace](docs/mvp/workspace.jpg), [observed peer](docs/mvp/observed-peers.jpg), [shortlist](docs/mvp/shortlist.jpg) and [phone map](docs/mvp/mobile.jpg) captures. The review was an expert walkthrough with no stakeholder sessions.
- Durable checkpoints: Stage 1 `b540ab4`, Stage 2 `3d31a8e`, Stage 3 `7d841f2`, Stage 4 `30487d9`, Stage 5 `114636d`. The final validation commit closes Stage 6 on the audit branch. No work is pending for the six-stage goal.
- Remaining product limits: three dates drive the pilot map and recurrence, missing measurements can change shortlist eligibility, and accepted-observation model accuracy does not establish accuracy for missing tracts. Scenario estimates remain deferred. Resume future work from the demo and model/source documentation when requested.

## Increment 1.9 · Historical heat

### 1.9.1 · Discovery and acquisition in progress

- Started from clean audit branch at `258cdb7`. The existing nine-scene archive and three-date pilot remain available.
- Queried five June–September seasons using the Long Beach boundary bounding box. The catalog listed 154 Landsat 8/9 L2SP items on 82 dates. All advertise the seven required assets. Path 041 rows 036 and 037 overlap the city completely. Seven path 040 items intersect at most 0.2% of city area and cannot provide a representative city comparison.
- Existing archived city crops take about 2.9 MB per scene. A whole-season cache for roughly 150 scenes is feasible at about 0.43 GB against 900+ GB free, before overhead. Download only windows and retain identifiers and checksums.
- Next action — isolate the cache from the pilot, process catalog items with existing raster/tract quality rules, group overlapping acquisitions by date, and count accepted and rejected observations. Retain the catalog snapshot so a failed download can be retried without rediscovery.
- Acquisition is running in a separate raw cache with per-scene atomic checkpoints. The first 24 full-footprint scenes processed with the pilot's pixel masks and tract thresholds. Four Tier 2 products are excluded for lower positional quality at tract scale. Neighboring Tier 1 tiles are both processed to retain better-coverage tract readings. Candidate dates require qualifying measurements for at least 75% of the 114 tracts to support relative city comparisons.
- While acquisition continues, prepare and test the aggregation methods against small explicit fixtures. Publish the indicators only after the archive passes coverage, provenance, and replay checks. Keep the app on the existing verified bundle until the historical workflow is validated.
- **1.9.1 validated.** All 143 full-footprint Tier 1 products processed. 99 products contributed to 51 accepted dates and 5,608 tract readings. The 31 rejected dates and each tract and scene outcome are retained in the separate historical archive. The early NOAA Global Hourly mirror had incomplete 2025 coverage and no 2026 file. NOAA GHCN-hourly from the same station recovered all 2026 dates and one more 2025 date. September 3, 2025 remains without airport weather. The release includes a pinned public catalog, source hashes, and quality tables.
- Rebuilt every scene serially from cached raster bands. The first comparator exposed different CSV column order between checkpoint reload and rebuild, with every numeric value identical. Fixed the release schema and verified a byte-for-byte serial replay. The prior datasets are preserved. See [archive methods and counts](docs/mvp/HISTORICAL-DATA.md).
- Next milestone — verify the completed year-balanced summaries on these released data and record how alternate date weighting, extreme dates, and coverage affect the rankings.

### 1.9.2 · Indicators validated

- Reused same-date city means, percentile ranks and hottest-fifth logic. Summarized each tract-season before weighting qualifying years equally. Require at least three and half the city dates per tract-season and at least two qualifying seasons. Expose counts, included seasons, mean valid pixel coverage and spectral percentiles.
- All 114 tracts qualified. Median availability was 50/51 dates, with a range of 21–51. Alternative date weighting and removing the hottest six dates retained all 20 of each top group. Requiring 90% of city tracts retained 18 of the 20 relative-heat leaders and all 20 recurrence leaders. Individual recurrence ranks moved by up to 28 places, so fine ordering remains sensitive.
- Replayed the [indicator tables and sensitivity checks](analysis/historical_heat/README.md) byte-for-byte and tested unequal seasons, missing dates, and shared-date comparisons.
- Next milestone — finish verifying the historical workspace and legacy pilot mode, then record the product increment.

### 1.9.3 · Historical planning workspace validated

- Historical relative heat is the default map. Alternate layers cover recurrence, mapped canopy, impervious cover and 2022 national SVI. Profiles show counts, percentile, covered summers, mapped cover, seasonal summaries and a chart of individual readings. The adjacent Compare panel uses only shared observation dates with their original citywide references.
- Reused one Leaflet map and the existing scoring functions. Historical screening splits one heat budget between relative heat and recurrence, uses low mapped canopy as the single vegetation criterion and exports a date-independent shortlist with weights, points and coverage. The existing date selector, observed peers and diagnostic layers remain available under 2023 pilot dates.
- Chromium exercised the historical workflow, preserved the map viewport across selection and layers, exported a three-tract shortlist, and passed the 390 px and 320 px phone navigation and blocked-tile checks. The full pilot Chromium replay also passed. Inspection prompted compact comparison coverage copy, header alignment and enough phone top spacing for the title. All 65 automated tests and lint passed.
- Next milestone — reconcile the held-out model results with seasonal and within-band ranking baselines, verify split isolation and decide what to expose.

### 1.9.4 · Historical model evaluation

- Evaluated 5,494 observations on 50 common weather-matched dates. The September 3, 2025 observation remains in the app; models and baselines use the same remaining dates. Splits held out five geographic bands, five whole years, and all 25 joint band/year combinations. The 2026 forward slice used only 2022–2025 to fit. Automated checks confirm disjoint outcomes, split completion and that perturbing held-out target labels leaves estimates unchanged.
- Physical-plus-airport linear regression led joint absolute estimates at 2.21°C MAE. The best joint relative fit achieved 1.26°C relative MAE and captured 699/1,075 citywide hot slots. It captured 451/972 when only comparing tracts from the same held-out area. Below 75% valid coverage, the absolute candidate averaged 4.91°C error. September 22, 2023 showed a 9.79°C mean overestimate.
- The measured past-hot-frequency rule outperformed model candidates in 2026 for the known tracts, capturing 137 of 173 daily hot slots and 21 of the 22 hottest relative-heat tracts across that summer. Kept the observed history as the planning default and the 2023 production estimates intact. The archive lacks intervention-linked changes to validate scenarios. Results and prospective validation requirements are in [historical model evaluation](docs/mvp/HISTORICAL-MODELS.md).
- All 68 tests and lint passed. Next milestone — finish the clean-archive browser and demo verification, inspect final screenshots, and record the submission checkpoint.
- Re-executed the published experiment from bundled observations and weather. Every results table and the manifest matched byte-for-byte under the recorded scikit-learn version.

### 1.9.5 · Final validation and demo

- Started the app in a fresh virtual environment from a clean tracked checkout with no imagery. `make setup`, `pip check`, the Streamlit health endpoint, the tests, lint, and canonical evaluation replay passed. Indicator CSVs matched the checked-in copies under the fresh dependencies.
- Used the clean install to test the complete historical workflow. Chromium verified the default map, stable viewport, historical profiles, comparison on shared dates, four contextual layers, a sparsely sampled tract with 21 of 51 measured dates, reweighted three-row shortlist export, and model explanation. Phone widths of 390 px and 320 px supported the same tract navigation, including with blocked tiles at 320 px. Reviewed the [default map](docs/mvp/history-workspace.jpg), [comparison](docs/mvp/history-compare.jpg), [shortlist](docs/mvp/history-shortlist.jpg), and [phone map](docs/mvp/history-mobile.jpg).
- Condensed shortlisted rows so three candidates and the export action fit without nested scrolling. Direct export now avoids forcing a Streamlit rerun, which could cancel a download immediately after changing weights. The browser test waits for the new rank before exporting.
- Found a numerical artifact in the fresh-environment model replay. Subtracting the mean from mathematically constant seasonal baseline scores sometimes left floating-point residuals, falsely giving tied tracts an ordering. Normalized near-zero residuals to zero before ranking and added a regression test. This does not change main model metrics or planning conclusions.
- Updated the [README](README.md), [observational limitations](docs/limitations.md), [model card](docs/model_card.md), and [field-investigation demo](docs/mvp/DEMO.md). No stakeholder sessions were held. Next action — complete the corrected model replay and final pilot/automated checks and commit the validated changes on this branch.
- Final clean run passed **69 tests**, lint and the pilot evaluation replay. Both the historical and 2023 pilot Chromium walkthroughs passed after the export refinement. The historical aggregation and all eight corrected model CSVs matched byte-for-byte across the development and fresh environments. The model manifests differ only in the truthful recorded scikit-learn version (1.9.1 versus 1.10.0). The Landsat archive exactly reproduced from cached bands in a separate serial replay.
- Rechecked the demo values and both three-tract orderings directly from bundled observations, verified all local links in the updated docs and checked the catalog’s asset URLs for unsigned endpoints.
- Durable checkpoints: 1.9.1 archive `2951739`, 1.9.2 indicators `a7fc65a`, 1.9.3 workspace `6571033`, 1.9.4 evaluation `cb0b7fe`. The final verification commit completes 1.9.5 on this branch. No work is pending for Increment 1.9. Use [the demo](docs/mvp/DEMO.md) and [scientific limitations](docs/limitations.md) to resume later product work.

## Increment 1.10 · Cartographic and visual refinement

- Started at clean branch head `c0be573`. Inspected the historical landing map and a selected tract in Chromium at 1440 and 390 px. The street names and subdivisions competed with data, the interface surfaces blended together, and the technical entry occupied the header. The map selection itself was quick to understand. Review based on an internal walkthrough.
- Reviewed the prior UX proposal, Tree Equity Score Analyzer and Felt. CARTO Positron and Dark Matter are relevant visual references. CARTO now requires an issued API key even for its free tier. Next action is to compare a small bundled Census geography treatment and municipal masking intensities in light and dark mode. Keep the map instance, geometry, analytical outputs and CSV paths stable.
- Bundled a 155 KB atlas from the same Census municipal vintage as the pilot, nearby Census places, selected Interstate and state primary roads, and TIGER water geometry. The boundary preserves both municipal holes and agrees with the study tracts. Regenerated the bundle byte-for-byte from cached public sources.
- First desktop pass compared mask strength at 0%, 28%, 47% and 94% in light mode and 47% and 94% in dark mode. The heaviest treatment obscured water and orientation roads. The intermediate treatment preserves context, and the latest iteration uses 43%, improves water/background separation and dark attribution, and tightens the shortlist and evidence footer.
- Latest user steering removes mobile validation from the priority for this increment. Next action is to finish desktop light/dark workflow tests, validate contrast and map state during native theme switching, and capture the final desktop views.

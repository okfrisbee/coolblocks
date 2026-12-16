# CoolBlocks MVP progress

## Stage 1 · Product experience review

- Baseline is `cb86523` on `analysis/environmental-audit`. The redesigned Streamlit and Leaflet workspace already links the map, hotspot list, tract evidence, and comparison. It uses the bundled Long Beach pilot.
- In progress — rerun a first-time browser walkthrough and address significant friction before adding screening.
- Review references — Tree Equity Score and Felt patterns in [the UX proposal](docs/ux-review/PROPOSAL.md). Previous browser results and screenshots are in [the implementation notes](docs/ux-review/IMPLEMENTATION.md).
- Design constraints — retain the working map shell and analysis code. Treat all rankings as screening using measured tract context. Keep observational, predictive, and causal statements distinct.
- Known limits — three summer 2023 overpasses, four missing tract-date observations, and limited predictive evidence from the current spectral-only model. No stakeholder sessions have been conducted in this thread.
- Next action — launch the current app, rerun the Chromium workflow, inspect captures, and verify first-time purpose, navigation, and evidence discoverability.
- Resume — read this file and check `git status --short --branch` and `git log -5 --oneline`. Continue Stage 1 unless a later checkpoint below records its verification. Read the [full goal](/home/sokf/.codex/attachments/87e84a99-18c0-48ee-8ca1-0dda25c5ac5f/pasted-text-1.txt) for the sequential scope.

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

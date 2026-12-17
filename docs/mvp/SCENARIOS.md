# Comparing observed neighborhoods

CoolBlocks defers hypothetical cooling estimates. The nine-date research uses one set of
2023 canopy and impervious-cover maps as tract context. It has no measured before/after cover
changes. The area-and-year holdouts test retrospective temperature estimates for accepted
Landsat observations. They do not test responses to changing cover, predictions where
qualifying Landsat measurements are unavailable, or the effects of investments at individual sites.

## How observed peers are chosen

Open **Compare → Find observed peers** once Tract A is selected. The app uses real nearby-in-context
tracts with qualifying temperatures from the same overpass and complete mapped context.

| Goal | Minimum contrast to A | Matching tolerances |
|---|---|---|
| More mapped canopy | At least 2 percentage points more canopy | Impervious cover within 10 points and marine distance within 2 km |
| Less mapped impervious cover | At least 5 percentage points less impervious cover | Canopy within 3 points and marine distance within 2 km |

These exploratory thresholds were chosen for tract-scale screening. Among eligible peers,
the app ranks by squared differences in the two matching variables divided by their respective
tolerances squared, resolves ties by GEOID, and shows up to three. Picking one fills Tract B.
The app does not relax the thresholds if no peers match. Temperature is shown alongside both
physical cover estimates. The match does not control for all differences between tracts,
including building form, wind, soil, and local land use.

| Selected date | Measured tracts | With a more-canopy peer | With a less-impervious peer |
|---|---:|---:|---:|
| July 12, 2023 | 110 | 94 | 92 |
| August 5, 2023 | 114 | 98 | 96 |
| August 29, 2023 | 114 | 98 | 96 |

For example, on August 29 tract 5702.03 measured 48.2°C. The higher-canopy peer 5701.00 also
measured 48.2°C at the shown precision. The first lower-impervious peer 5703.05 measured
46.4°C. These contrasts give planners comparisons to investigate without attributing the
temperature difference to mapped cover alone.

To reproduce the coverage counts offline from the repository root after setup:

```bash
.venv/bin/python - <<'PY'
import pandas as pd
from coolblocks.observed_peers import PEER_RULES, measured_profiles, observed_peers

observations = pd.read_parquet("results/predictions.parquet")
context = pd.read_csv("data/environment/tract_context.csv", dtype={"unit_id": str})
for date, rows in observations.groupby("date"):
    profiles = measured_profiles(context, rows)
    counts = {
        rule: sum(not observed_peers(profiles, tract, rule).empty for tract in profiles.index)
        for rule in PEER_RULES
    }
    print(date, len(profiles), counts)
PY
```

## Evidence needed before revisiting scenarios

Collect repeated cover measurements and comparable pre/post overpasses across changed and
reference locations. Record feasible land-cover changes and local weather, confirm which cover
combinations are observed or physically possible, and test predictions on held-out sites and
times with uncertainty estimates and an explicit out-of-support rule. A causal intervention
claim would require a credible comparison design that addresses other concurrent changes.
See the [archive provenance](ENVIRONMENT.md) and [retrospective model evaluation](MODEL-EVALUATION.md).

The 2022–2026 historical evaluation adds 42 qualifying dates beyond the earlier nine-date
research and retains the fixed 2023 canopy and impervious maps. It improves the observed heat
reference for comparisons. The additional scenes cannot validate the temperature response
to an intervention. [Historical model findings](HISTORICAL-MODELS.md)

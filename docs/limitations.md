# Scientific and product limitations

## What the heat maps measure

CoolBlocks summarizes 51 qualifying June–September overpasses in Long Beach from 2022 to 2026.
Each reading measures the surface of ground and rooftops at overpass time. Surface temperature
does not directly indicate air temperature, heat index, pedestrian exposure or health risk.
These days sample some summer weather and times of day and cannot establish continuous
conditions. [Historical archive and coverage](mvp/HISTORICAL-DATA.md)

Landsat thermal observations are approximately 100 m at native resolution, resampled on a
30 m grid. Small Census tract fragments, shorelines and mixed pixel surfaces can influence
averages. Tracts are consistent screening units, and conclusions need finer local evidence
before they can support decisions at individual sites.

Weather and data quality affect which places and dates are measured. The pixel mask removes
water, cloud, shadow and other invalid values. A tract needs at least 30 valid pixels and 50%
valid coverage, and a date needs at least 75% of tracts. The valid fraction includes water in
its denominator. Missing readings cannot be treated as cool or extrapolated from the archive.
The reference population may change day to day. Equal-year weighting and shared-date
comparisons reduce some sampling imbalances. The coverage sensitivity check moved individual
recurrence ranks by as much as 28 positions. [Indicator methods and checks](../analysis/historical_heat/README.md)

## Environmental context and decisions

NDVI, NDBI and NDWI are spectral signals. Independent 2023 mapped canopy and impervious
coverage, plus coast distance, provide physical context. Those maps describe conditions from
one period, with no annual cover estimates in CoolBlocks. The 2022 CDC/ATSDR national SVI
rank provides vulnerability context across hazards. It does not measure an individual's
exposure or enter the thermal model or screening score. [Data provenance](mvp/ENVIRONMENT.md)

Shortlists help plan site visits, outreach and complementary measurements. The heat and
recurrence components share a single weight because they summarize related observations.
Weights are planning preferences. Additional evidence about exposure, vulnerability,
feasibility and community priorities is needed before allocating funds. No stakeholder or
field validation has been conducted in this project.

## Model applicability

The 2023 pilot reports spatially held-out estimates for three dates. The separate historical
research evaluated 50 dates with held-out geographic bands and years. Adjacent tracts can
remain close across a fold boundary, and no outside-city validation or calibrated uncertainty
is available. Across paired historical results, the physical-plus-airport model averaged
2.21°C absolute error in joint validation and 4.91°C among accepted low-coverage readings.
No independent reference tests performance in areas that lacked qualifying temperatures.
[2023 model card](model_card.md) · [Historical model evaluation](mvp/HISTORICAL-MODELS.md)

These are observational data. More dates improve estimates of the sampled surface-heat
pattern. The archive lacks measured cover changes, suitable comparison sites and prospective
validation of temperature responses. Intervention scenarios remain deferred.
[Scenario evidence requirements](mvp/SCENARIOS.md)

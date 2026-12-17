# CoolBlocks field-investigation demo

**Use case.** A Long Beach sustainability team can visit three neighborhoods. It needs a
shortlist of tracts that were often warmer than the city on sampled summer dates, with
enough context to plan what to investigate.

1. **Find historically hotter tracts.** Start CoolBlocks with `make app`. The default
   **Historical relative heat** layer covers 51 sampled dates from the summers of 2022–2026.
   Select **Census tract 5702.04** from the map or list. Its observed surfaces averaged
   **2.6°C above the same-date city mean**. The tract had readings on **48 of the 51 dates**
   and was in the hottest fifth on 45 readings, or **94%** with equal summer weighting.
2. **Inspect context.** Switch to **Recurring hotspots** to see where heat recurred.
   The selected tract's profile reports **4.7% mapped tree canopy** and **65.9% mapped
   impervious cover** from 2023. Open **Coastal distance and community vulnerability**
   for the 2022 national SVI context. Open **Seasonal summaries and individual readings**
   to see the number of dates each summer and the gaps in usable readings.
3. **Compare a candidate.** Use **Compare this tract** with **Census tract 5440.02** as B.
   The two tracts have **47 shared dates across five summers**. On comparable dates, tract A
   was **1.3°C warmer** on average. The comparison includes both cover estimates. Consider
   which surfaces, hours and street conditions to check during a visit. Tract differences
   alone cannot identify a cooling intervention.
4. **Rank and export.** Open **Shortlist → Screening settings**. Set **Maximum tracts to
   investigate** to 3. The defaults allocate 49% to relative heat, 21% to recurrence and
   30% to low canopy. The resulting shortlist is 5702.03, 5706.03 and 5705.02. For a
   recurrence-heavy screen, change **Heat weight** to 90 and **Relative heat share of heat
   weight** to 30. This puts 27% on relative heat, 63% on recurrence and 10% on canopy.
   The revised order is 5702.03, 5705.02 and 5702.04. Select a result, open **Why this rank**,
   and download the CSV with the team's settings and observation coverage.
5. **Explain evidence.** Open **Data & methods → Historical model evaluation**. The best
   joint area/year temperature estimate averaged 2.21°C absolute error. The measured
   history rule identified 137 of 173 daily hot slots in the 2026 forward test and ranked
   21 of that summer's 22 hottest relative-heat tracts in its shortlist. From **Data & methods**,
   choose **Open 2023 pilot data and model diagnostics** for daily layers and measured peers.

The shortlist is a starting point for field visits and outreach. These observations describe ground
and rooftop surfaces during satellite overpasses. They do not measure pedestrian exposure,
select infrastructure investments, or estimate the effect of changing cover.

[Historical archive and coverage](HISTORICAL-DATA.md) ·
[Aggregate methods and sensitivity](../../analysis/historical_heat/README.md) ·
[Historical model evaluation](HISTORICAL-MODELS.md)

# CoolBlocks field-investigation demo

**Use case.** A Long Beach sustainability team has time to visit three neighborhoods. It wants
to find tracts with relatively hot surfaces on the observed dates, understand their environmental
context, and export a list for follow-up.

1. **Find heat.** Open the app with `make app`. In **Hotspots**, use the default August 29, 2023
   observation. Switch between **Observed surface temperature** and **Difference from city mean**
   to see the measured surface heat and local reference. Select **Census tract 5702.03**.
   It measured 48.2°C, about 2.9°C above the mean, at the 95th percentile of 114 measured
   tracts. It had full valid-pixel coverage for the clipped tract on that date.
2. **Check recurrence and context.** Switch the layer to **Recurring hotspots**. Tract 5702.03
   appears in the hottest fifth on all three qualifying pilot dates. Open its observation
   history to see when readings were taken. In its profile, compare NDVI against the citywide
   distribution and review the independent land-cover estimates (1.4% mapped canopy and
   79.3% mapped impervious cover). Use **Environmental relationships** to see how the measured
   tracts vary on the selected date.
3. **Compare measured peers.** Keep August 29 selected. Use **Compare this tract**, then
   **Find observed peers → Less mapped impervious cover**. Select tract 5703.05 for slot B.
   It measured 46.4°C, and has about 70.3% mapped impervious cover. Both map markers remain
   visible at city extent. The comparison suggests field questions about shade and hard
   surfaces. Other differences between the tracts can influence their temperatures.
4. **Rank and export.** Open **Shortlist → Screening settings** and set **Maximum tracts to investigate** to 3.
   With the defaults the order is 5706.03, 5702.03, and 5713.00. To favor repeat heat, set
   **Heat weight (%)** to 90 and **Current heat share of heat weight (%)** to 30. Those settings
   allocate 27% to current heat, 63% to recurrence, and 10% to low NDVI. Tract 5702.03 moves
   to first. Select that row, open **Why this rank**, and download the CSV for the team.
5. **Explain uncertainty.** Choose July 12 and search for tract 5775.04 to show what a missing
   observation looks like. Open **Data & methods** to explain the separate model layers and
   the nine-date research. The candidate linear model reached 2.23°C mean absolute error
   and captured 129 of 196 hot slots in the joint area/year holdout. For previously measured
   tracts, the simpler history rule identified more hot slots in the 2024 forward test.

Tract signals describe ground and roof surfaces during individual satellite overpasses. The
shortlist supports outreach, field visits, or placement of complementary measurements. It does
not directly measure pedestrian exposure, predict benefits from an intervention, or allocate funds.
The three pilot observations cannot establish persistent long-term patterns. Use updated local
data and field knowledge to establish exposure, local feasibility, and priorities.

For a next validation step, ask planners to complete this walkthrough with a real field-visit
decision. Separately, collect new overpasses and independent measurements for low-coverage
areas before considering temperature estimates there. If intervention analysis is needed,
record and validate real cover changes with suitable comparison sites.

- [Archive and provenance](ENVIRONMENT.md)
- [Model evaluation and reproducibility](MODEL-EVALUATION.md)
- [Observed peer rules and evidence for revisiting scenarios](SCENARIOS.md)

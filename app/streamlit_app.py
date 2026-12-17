"""Investigate Long Beach surface heat using the bundled observations and model outputs."""

import json
from bisect import bisect_right
from pathlib import Path

import folium
import geopandas as gpd
import pandas as pd
import streamlit as st
from branca.element import MacroElement, Template
from shapely.geometry import Point
from streamlit_folium import st_folium

from coolblocks.environmental import (
    INDICES,
    TEMPERATURE,
    heat_quartile_summary,
    hotspot_recurrence,
    tract_context,
)
from coolblocks.history import (
    FREQUENCY,
    PERCENTILE,
    RELATIVE,
    annual_history,
    balanced_history,
    history_context,
    paired_history,
)
from coolblocks.observed_peers import (
    CANOPY,
    COAST_TOLERANCE_KM,
    IMPERVIOUS,
    MORE_CANOPY,
    PEER_RULES,
    measured_profiles,
    observed_peers,
)
from coolblocks.prioritization.screening import (
    CRITERIA,
    HISTORICAL_CRITERIA,
    RANK,
    SCORE,
    screen_history,
    screen_tracts,
    shortlist,
)

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = [
    ROOT / "data/processed/units.geojson",
    ROOT / "results/predictions.parquet",
    ROOT / "results/run_metadata.json",
]
ARCHIVE = {
    "tracts": ROOT / "data/environment/tract_context.csv",
    "weather": ROOT / "data/environment/overpass_weather.csv",
    "history": ROOT / "data/environment/additional_observations.csv",
    "ml_scores": ROOT / "results/environment-ml/scores.csv",
    "observations": ROOT / "data/historical/observations.csv",
    "historical_ml": ROOT / "results/historical-ml/scores.csv",
}
NO_DATA = "#a5afaa"
PREDICTION = "oof_predicted_lst_celsius"
ERROR = "prediction_error_celsius"
CITY_DELTA = "above_city_mean_c"
HEAT_PERCENTILE = f"{TEMPERATURE}_percentile"
HOT_DATES = "dates_in_hottest_fifth"
OBSERVED_DATES = "dates_observed"
VIEWS = {
    "Observed surface temperature": TEMPERATURE,
    "Difference from city mean": CITY_DELTA,
    "Recurring hotspots": HOT_DATES,
    "Screening score": SCORE,
    "Model · Predicted surface temperature": PREDICTION,
    "Model · Prediction error": ERROR,
}
HISTORY_VIEWS = {
    "Historical relative heat": RELATIVE,
    "Recurring hotspots": FREQUENCY,
    "Tree canopy coverage": CANOPY,
    "Impervious surface coverage": IMPERVIOUS,
    "Community vulnerability (SVI)": "svi_us_rank",
    "Screening score": SCORE,
}
INDEX_LABELS = {
    "ndvi": "Vegetation signal (NDVI)",
    "ndbi": "Built-up signal (NDBI)",
    "ndwi": "Water-related signal (NDWI)",
}
INDEX_GUIDE = (
    "NDVI describes how strongly the surface reflects a vegetation signal. NDBI describes a "
    "spectral pattern often seen on built-up or bare surfaces. NDWI describes a water-related "
    "reflectance pattern among the retained land pixels. These signals provide context. "
    "Canopy cover, pavement coverage and water availability require separate measurements."
)


@st.cache_data
def load_outputs(stamps):
    # Modification times invalidate the cache after a new pipeline run.
    units = gpd.read_file(REQUIRED[0])
    predictions = tract_context(pd.read_parquet(REQUIRED[1]))
    predictions[ERROR] = predictions[PREDICTION] - predictions[TEMPERATURE]
    archive = {
        name: pd.read_csv(path, dtype={"unit_id": str})
        for name, path in ARCHIVE.items() if path.is_file()
    }
    return units, predictions, json.loads(REQUIRED[2].read_text()), archive


@st.cache_data
def load_history(observations):
    context = history_context(observations)
    annual = annual_history(context)
    return context, annual, balanced_history(annual)


def build_map(units):
    """Keep the base map script stable so layer and panel updates retain the Leaflet view."""
    west, south, east, north = units.total_bounds
    bounds = [[south, west], [north, east]]
    chart = folium.Map(
        location=[(south + north) / 2, (west + east) / 2],
        zoom_start=12,
        min_zoom=10,
        zoom_snap=0.25,
        zoom_delta=0.5,
        max_bounds=True,
        min_lat=south,
        max_lat=north,
        min_lon=west,
        max_lon=east,
        max_bounds_viscosity=1.0,
        tiles="OpenStreetMap",
    )
    chart.fit_bounds(bounds, padding=(14, 14), max_zoom=12)
    chart.get_root().header.add_child(folium.Element("""
    <style>
        #map_div { background: #e7ece8; }
        .leaflet-tile-pane { filter: grayscale(.78) saturate(.5) contrast(.86) brightness(1.08); }
        .leaflet-tooltip { font: 13px system-ui; }
        .cb-fit {
            background: #fff; color: #28352c; border: 1px solid #b8c3bb;
            border-radius: 4px; padding: 7px 9px; font: 600 13px system-ui;
        }
        .cb-marker {
            color: #202820; background: #fff; border: 1px solid #202820;
            border-radius: 50%; text-align: center; font: 700 13px/19px system-ui;
        }
        @media (pointer: coarse) { .cb-fit { min-height: 44px; } }
    </style>
    """))
    reset = MacroElement()
    reset.bounds = [[float(coord) for coord in corner] for corner in bounds]
    reset._template = Template("""
    {% macro script(this, kwargs) %}
    const fitCity = L.control({position: "topright"});
    fitCity.onAdd = function(map) {
      const button = L.DomUtil.create("button", "cb-fit");
      button.type = "button";
      button.textContent = "Fit to city";
      L.DomEvent.disableClickPropagation(button);
      L.DomEvent.on(button, "click", () =>
        map.fitBounds({{ this.bounds | tojson }}, {padding: [14, 14], maxZoom: 12}));
      return button;
    };
    fitCity.addTo({{ this._parent.get_name() }});
    {% endmacro %}
    """)
    reset.add_to(chart)
    return chart


def map_scale(predictions, field, date_count):
    if field == SCORE:
        return ([20, 40, 60, 80], ["#edeaf5", "#d2c9e6", "#ac99cb", "#8069ad", "#4f367e"],
                ["0–<20", "20–<40", "40–<60", "60–<80", "80–100"], "Screening score (0–100)")
    if field == HOT_DATES:
        colors = ["#ecf2e9", "#abd3bc", "#5c9f85", "#28664e"]
        return (list(range(1, date_count + 1)), colors, [str(n) for n in range(date_count + 1)],
                "Dates in hottest fifth")
    if field == FREQUENCY:
        return ([.10, .25, .5, .75], ["#f5eee5", "#f3ceb0", "#e39c73", "#c66243", "#943720"],
                ["<10%", "10–<25%", "25–<50%", "50–<75%", "≥75%"], "Share of dates in hottest fifth")
    if field == CANOPY:
        return ([2, 5, 8, 11], ["#edf1e9", "#cee0c4", "#9fc498", "#689d69", "#316642"],
                ["<2%", "2–<5%", "5–<8%", "8–<11%", "≥11%"], "Mapped canopy · 2023")
    if field == IMPERVIOUS:
        return ([20, 40, 60, 80], ["#ede9e2", "#d8cbbf", "#bfa593", "#9c765f", "#724d3b"],
                ["<20%", "20–<40%", "40–<60%", "60–<80%", "≥80%"], "Mapped impervious cover · 2023")
    if field == "svi_us_rank":
        return ([.2, .4, .6, .8], ["#f1eaf3", "#dcd0e3", "#c0a8d0", "#a57ab2", "#734783"],
                ["<0.2", "0.2–<0.4", "0.4–<0.6", "0.6–<0.8", "≥0.8"], "National SVI rank · 2022")
    if field in (CITY_DELTA, ERROR, RELATIVE):
        title = {CITY_DELTA: "Difference from city mean (°C)",
                 RELATIVE: "Historical difference from city mean (°C)",
                 ERROR: "Prediction minus observation (°C)"}[field]
        extent = max(float(predictions[field].abs().max()), 0.1)
        cuts = [-2., -.5, .5, 2.] if field == RELATIVE else [
            extent * part for part in (-0.6, -0.2, 0.2, 0.6)
        ]
        colors = ["#37748a", "#9fc4ca", "#f1eee2", "#e9a167", "#a63f2c"]
        labels = [f"<{cuts[0]:+.1f}", f"{cuts[0]:+.1f}–<{cuts[1]:+.1f}",
                  f"{cuts[1]:+.1f}–<{cuts[2]:+.1f}", f"{cuts[2]:+.1f}–<{cuts[3]:+.1f}",
                  f"≥{cuts[3]:+.1f}"]
        return cuts, colors, labels, title
    title = ("Observed surface temperature (°C)" if field == TEMPERATURE
             else "Spatially held-out surface temperature (°C)")
    return ([38, 42, 46, 49], ["#ffebc7", "#f9cd8e", "#efa25d", "#cf6638", "#9e3828"],
            ["<38", "38–<42", "42–<46", "46–<49", "≥49"], title)


def thematic_layer(mapped, field, scale, selected, pair):
    cuts, colors, _, _ = scale
    features = mapped[["unit_id", "name", "geometry"]].copy()
    features["fill"] = mapped[field].map(
        lambda value: colors[bisect_right(cuts, value)] if pd.notna(value) else NO_DATA
    )
    features["outline"] = features.unit_id.map(
        {unit: label for label, unit in pair.items()} if pair else {selected: "selected"}
    ).fillna("")
    if field == HOT_DATES:
        features["value"] = [
            f"{hot:.0f} of {available:.0f} dates" if pd.notna(hot) else "No observations"
            for hot, available in zip(mapped[HOT_DATES], mapped[OBSERVED_DATES], strict=True)
        ]
    elif field == SCORE:
        features["value"] = [
            f"{score:.1f} / 100 · Rank {rank}" if pd.notna(score) else "Unranked"
            for score, rank in zip(mapped[SCORE], mapped[RANK], strict=True)
        ]
    else:
        fmt, suffix = {CANOPY: (".1f", "%"), IMPERVIOUS: (".1f", "%"), FREQUENCY: (".0%", ""),
                       "svi_us_rank": (".2f", ""), RELATIVE: ("+.1f", " °C")}.get(field, (".1f", " °C"))
        features["value"] = mapped[field].map(lambda value: format_measure(value, fmt, suffix))
    group = folium.FeatureGroup(name="Tracts")
    folium.GeoJson(
        features.to_json(),
        style_function=lambda feature: {
            "fillColor": feature["properties"]["fill"],
            "fillOpacity": 0.87,
            "color": "#202820" if feature["properties"]["outline"] else "#76685b",
            "weight": 3 if feature["properties"]["outline"] else 0.65,
            "dashArray": "6 3" if feature["properties"]["outline"] == "B" else None,
        },
        highlight_function=lambda _: {"weight": 2, "color": "#202820"},
        tooltip=folium.GeoJsonTooltip(
            fields=["name", "value"], aliases=["Tract", "Layer value"],
            sticky=False, direction="bottom",
        ),
    ).add_to(group)
    for label, unit in pair.items():
        if unit:
            point = mapped.loc[mapped.unit_id == unit, "geometry"].iloc[0].representative_point()
            folium.Marker(
                [point.y, point.x], interactive=False, keyboard=False,
                icon=folium.DivIcon(html=label, class_name="cb-marker",
                                    icon_size=(21, 21), icon_anchor=(10, 10)),
            ).add_to(group)
    return group


def show_legend(scale, context, missing_label="No data"):
    _, colors, labels, title = scale
    swatches = "".join(
        f'<span><i aria-hidden="true" style="background:{color}"></i>{label}</span>'
        for color, label in zip([*colors[:len(labels)], NO_DATA], [*labels, missing_label], strict=True)
    )
    st.html(f'<div class="cb-legend"><strong>{title}</strong><div>{swatches}</div>'
            f'<p>{context}</p></div>')


def environmental_table(sample, city):
    """Show the same index context for a single tract or a pair."""
    table = {}
    for label, tract in sample.iterrows():
        table[label] = [
            f"{tract[index]:.3f} · percentile {tract[f'{index}_percentile']:.0f}"
            if pd.notna(tract[index]) else "Unavailable"
            for index in INDICES
        ]
    middle = city[list(INDICES)].quantile([0.25, 0.50, 0.75])
    table["Citywide median"] = [f"{middle.at[0.50, index]:.3f}" for index in INDICES]
    table["Citywide middle 50%"] = [
        f"{middle.at[0.25, index]:.3f} to {middle.at[0.75, index]:.3f}" for index in INDICES
    ]
    return pd.DataFrame(table, index=[INDEX_LABELS[index] for index in INDICES])


def relationship_chart(city, index, selected):
    plots = city[["unit_id", "name", TEMPERATURE, index, "hottest_fifth"]].copy()
    plots["Group"] = plots.hottest_fifth.map({
        True: "Hottest fifth", False: "Other measured tracts",
    })
    plots.loc[plots.unit_id == selected, "Group"] = "Selected tract"
    colors = {"Other measured tracts": "#537f89", "Hottest fifth": "#b85124",
              "Selected tract": "#682798"}
    groups = [group for group in colors if group in set(plots.Group)]
    st.vega_lite_chart(
        plots,
        {
            "height": 310,
            "mark": {"type": "circle", "opacity": 0.82, "stroke": "white", "strokeWidth": 0.7},
            "encoding": {
                "x": {"field": index, "type": "quantitative", "title": INDEX_LABELS[index],
                      "scale": {"zero": False}, "axis": {"tickCount": 7}},
                "y": {"field": TEMPERATURE, "type": "quantitative",
                      "title": "Surface temperature (°C)", "scale": {"zero": False},
                      "axis": {"tickCount": 6}},
                "color": {"field": "Group", "type": "nominal",
                          "scale": {"domain": groups, "range": [colors[group] for group in groups]},
                          "legend": {"orient": "bottom", "title": None}},
                "size": {"condition": {"test": "datum.Group === 'Selected tract'", "value": 145},
                         "value": 69},
                "tooltip": [
                    {"field": "name", "type": "nominal", "title": "Census tract"},
                    {"field": index, "type": "quantitative", "format": ".3f",
                     "title": INDEX_LABELS[index]},
                    {"field": TEMPERATURE, "type": "quantitative", "format": ".1f",
                     "title": "Observed surface temperature (°C)"},
                    {"field": "Group", "type": "nominal", "title": "Map group"},
                ],
            },
        },
        width="stretch",
        key="environment_chart",
        alt=f"Measured surface temperature by {INDEX_LABELS[index]} for the selected date.",
    )


def show_relationships(city, predictions, day, dates, selected):
    st.caption("Each dot is one measured tract on the selected date.")
    index = st.selectbox("Environmental indicator", INDICES, format_func=INDEX_LABELS.get,
                         key="environment_index")
    relationship_chart(city, index, selected)
    summary = heat_quartile_summary(predictions)
    groups = summary.loc[summary.date == day].set_index("group")
    if groups.at["hottest", "n"]:
        st.write(
            f"The hottest quarter averaged **{groups.at['hottest', index]:.3f}** on "
            f"{index.upper()} and the coolest averaged **{groups.at['coolest', index]:.3f}** "
            f"({groups.at['hottest', 'n']} tracts per group)."
        )
    contrasts = summary.loc[summary.group == "hottest_minus_coolest"]
    if contrasts.ndvi.lt(0).all() and contrasts.ndbi.gt(0).all():
        st.caption(f"Across {len(dates)} overpasses, the hottest quarter had lower NDVI and "
                   "higher NDBI than the coolest quarter. The strength varied by date.")
    if index == "ndwi":
        st.caption("In the audit, tracts with a higher NDWI usually had lower NDVI. "
                   "The chart cannot isolate a separate water-related effect.")
    st.caption("Observed associations alone cannot establish why a tract is hotter.")
    st.caption(INDEX_GUIDE)


def show_methods(metadata, rows, dates, day, archive):
    st.subheader("Data & methods")
    st.write("Landsat measures the temperature of land surfaces at the time of an overpass. "
             "Air temperature and personal exposure require separate measurements.")
    st.caption("Observations · " + " · ".join(pd.Timestamp(d).strftime("%b %d, %Y") for d in dates))
    st.write(
        "Each observation needs at least 30 valid pixels and 50% valid coverage. City references "
        "use equal weights across measured tracts on the selected date. Missing readings enter "
        "neither the hot-date count nor the available observation count."
    )
    st.download_button(
        "Download this date's data (CSV)",
        rows[["unit_id", "date", PREDICTION, TEMPERATURE, ERROR, CITY_DELTA, HEAT_PERCENTILE,
              "hottest_fifth", "valid_fraction", *INDICES,
              *(f"{index}_percentile" for index in INDICES)]]
        .rename(columns={PREDICTION: "spatially_held_out_predicted_lst_celsius"})
        .to_csv(index=False),
        file_name=f"coolblocks_{day}.csv",
        mime="text/csv",
    )
    with st.expander("Model diagnostics and evaluation"):
        st.button("Show prediction layer", on_click=set_layer, args=("Model · Predicted surface temperature",))
        st.button("Show prediction error layer", on_click=set_layer, args=("Model · Prediction error",))
        model = metadata["selected_model"].replace("_", " ").title()
        st.write(f"**{model}** estimates same-date surface temperature from the three indices. "
                 "Each displayed prediction comes from a model trained without that tract or "
                 "any of its dates. Model selection used mean fold MAE.")
        st.dataframe(
            pd.DataFrame(metadata["pooled_oof_metrics"]).T.rename(
                columns={"mae": "MAE (°C)", "rmse": "RMSE (°C)", "r2": "R²"}
            ).round(3)
        )
        st.caption("MAE is the average absolute error. RMSE weights larger errors more. "
                   "R² describes explained variation. Map error is predicted minus observed.")
        st.write(
            "The environmental audit found a small temperature-estimation gain from the indices. "
            "The model-based shortlist did not improve on a low-NDVI ranking in the budget test. "
            "Heat percentiles and recurrence come directly from observations."
        )
    with st.expander("Sources and limitations"):
        st.write(
            "USGS Landsat surface temperature and Census tract boundaries clipped to Long Beach "
            "come from the bundled study outputs. Shorelines and masked pixels can affect tract "
            "averages. Thermal measurements have roughly 100 m native resolution, resampled to a "
            "30 m grid. Three overpasses are too few to establish long-term heat patterns."
        )
        st.write(
            "Nearby tracts can be split between training and test folds. Published accuracy "
            "uses the same dates and folds used for model selection. Held-out-date checks "
            "showed weaker accuracy. Intervention cooling, exposure, and equity conclusions "
            "require additional evidence."
        )
        audit_url = "https://github.com/okfrisbee/coolblocks/blob/analysis/environmental-audit"
        st.markdown(f"[Data sheet]({audit_url}/docs/data_sheet.md) · "
                    f"[Relationship audit]({audit_url}/analysis/environmental_audit/RELATIONSHIPS.md)")
        if "history" in archive:
            st.write("The supplemental archive provides six additional 2022 and 2024 overpasses "
                     "for tract history and research. Map and screening recurrence use the "
                     "three summer 2023 pilot overpasses.")
            st.markdown(f"[Supplemental data and provenance]({audit_url}/docs/mvp/ENVIRONMENT.md)")
    if "ml_scores" in archive:
        with st.expander("Nine-date research evaluation"):
            scores = archive["ml_scores"].set_index(["protocol", "model"])
            joint = scores.loc["joint", "physical_weather_linear"]
            spectral = scores.loc["joint", "spectral_linear"]
            st.write(
                f"Holding out both an area and a year, a research linear fit using mapped "
                f"land cover, coast distance and airport weather averaged {joint.mae:.2f} °C "
                f"absolute error. The spectral-only linear fit averaged {spectral.mae:.2f} °C."
            )
            st.caption("Research evaluation of accepted observations. The map uses the separately "
                       "validated 2023 predictions.")
            st.markdown(f"[Model comparison and limitations]({audit_url}/docs/mvp/MODEL-EVALUATION.md)")


def format_measure(value, fmt, suffix=""):
    return format(value, fmt) + suffix if pd.notna(value) else "Unavailable"


def set_layer(view):
    st.session_state.map_view = view


def change_mode(daily):
    st.session_state.daily_mode = daily
    st.session_state.show_methods = False


def open_pilot_methods():
    change_mode(True)
    st.session_state.show_methods = True


def open_panel(panel):
    st.session_state.active_panel = panel
    st.session_state.show_methods = False


def select_panel():
    panel = st.session_state.planning_panel
    open_panel(panel)
    if panel == "Shortlist":
        key = "history_layer" if historical_mode else "map_view"
        st.session_state[key] = "Screening score"


def choose_tract(unit, recenter=False, focus=False):
    st.session_state.active_tract = unit
    st.session_state.find_tract = unit
    if unit and st.session_state.active_panel == "Compare" and not st.session_state.show_methods:
        if not st.session_state.get("tract_a"):
            st.session_state.tract_a = unit
        elif unit != st.session_state.tract_a:
            st.session_state.tract_b = unit
    elif st.session_state.active_panel != "Shortlist" or st.session_state.show_methods:
        open_panel("Tract" if unit else "Hotspots")
    if unit and recenter:
        ensure_visible(unit)
    if focus:
        st.session_state.focus_panel = True


def ensure_visible(unit):
    bounds = st.session_state.get("heat_map", {}).get("bounds") or {}
    lower, upper = bounds.get("_southWest", {}), bounds.get("_northEast", {})
    if lower.get("lat") is None or upper.get("lat") is None:
        return
    point = by_id.at[unit, "geometry"].representative_point()
    if not (lower["lat"] <= point.y <= upper["lat"] and lower["lng"] <= point.x <= upper["lng"]):
        st.session_state.map_center = (point.y, point.x)


def map_clicked():
    event = st.session_state.get("heat_map", {})
    click = event.get("last_object_clicked")
    click_count = event.get("last_object_clicked_count")
    if click and click_count != st.session_state.get("last_map_click"):
        st.session_state.last_map_click = click_count
        matches = mapped.loc[mapped.geometry.covers(Point(click["lng"], click["lat"]))]
        if not matches.empty:
            choose_tract(matches.iloc[0].unit_id)


def choose_comparison(unit):
    st.session_state.tract_a = unit
    if st.session_state.get("tract_b") == unit:
        st.session_state.tract_b = None
    open_panel("Compare")
    st.session_state.focus_panel = True


def update_pair(slot):
    unit = st.session_state[f"comparison_{slot}"]
    st.session_state[f"tract_{slot}"] = unit
    if unit:
        ensure_visible(unit)


def choose_peer(unit):
    st.session_state.tract_b = unit
    ensure_visible(unit)


def show_hotspots(ranking, recurring, date_count):
    st.subheader("Recurring hotspots" if recurring else "Hottest measured tracts")
    if recurring:
        st.caption(f"{date_count} overpasses · Hot dates / available dates")
    else:
        st.caption("Find places to investigate. Select a tract to see its vegetation, built-up "
                   "surfaces, and observation history.")
    def show_rows(items, key):
        with st.container(key=key, gap=None):
            for tract in items.itertuples():
                value = (f"{tract.dates_in_hottest_fifth:.0f} / {tract.dates_observed:.0f}"
                         if recurring else f"{tract.observed_lst_celsius:.1f} °C")
                st.button(
                    f"{tract.name} · {value}", key=f"rank_{tract.unit_id}", width="stretch",
                    type="tertiary", on_click=choose_tract, args=(tract.unit_id, True, True),
                )
    show_rows(ranking.head(6), "hotspot-list")
    if len(ranking) > 6:
        with st.expander(f"More tracts ({len(ranking) - 6})"), st.container(height=320, border=False):
            show_rows(ranking.iloc[6:], "hotspot-more")
    if recurring:
        st.caption("Ranked by dates in the hottest fifth, then by available dates. "
                   "These snapshots cover too little time to establish long-term heat patterns.")
    else:
        st.caption("The hottest fifth is the highest-temperature 20% of measured tracts, rounded down.")


def shortlist_controls(historical=False):
    with st.expander("Screening settings"):
        for key, label, help_text in [
            ("heat_weight", "Heat weight (%)", "Vegetation deficit receives the remaining weight."),
            ("current_heat_share",
             "Relative heat share of heat weight (%)" if historical else "Current heat share of heat weight (%)",
             "Hotspot recurrence receives the remaining heat weight."),
            ("shortlist_size", "Maximum tracts to investigate", "The exported list uses this limit."),
        ]:
            widget = f"setting_{key}"
            st.session_state[widget] = st.session_state[key]
            st.slider(label, 1 if key == "shortlist_size" else 0,
                      30 if key == "shortlist_size" else 100, key=widget, help=help_text,
                      on_change=lambda key=key, widget=widget: st.session_state.update(
                          {key: st.session_state[widget]}))


def show_shortlist(ranked, names, selected, day, period=None, count=None):
    historical = period is not None
    criteria = HISTORICAL_CRITERIA if historical else CRITERIA
    st.subheader("Screen neighborhoods")
    st.caption("Rank tracts for field investigation using the weights you choose." if historical else
               "Build an exploratory list for field investigation. Investment decisions need "
               "additional evidence about exposure, vulnerability, and feasibility.")
    shortlist_controls(historical)
    picks = shortlist(ranked, st.session_state.shortlist_size)
    eligible = ranked[RANK].notna().sum()
    st.caption(f"{len(picks)} shortlisted · {eligible} ranked · {len(ranked) - eligible} unranked "
               "for missing weighted criteria")
    if selected:
        chosen = ranked.set_index("unit_id").reindex([selected]).iloc[0]
        if not historical or pd.isna(chosen[SCORE]):
            st.markdown(f"**{names[selected]}**")
        if pd.notna(chosen[SCORE]):
            prefix = f"**{names[selected]}** · " if historical else ""
            st.write(f"{prefix}Rank **{chosen[RANK]}** · **{chosen[SCORE]:.1f}** out of 100")
            with st.expander("Why this rank"):
                values = ({
                    RELATIVE: format_measure(chosen[RELATIVE], "+.1f", " °C"),
                    FREQUENCY: format_measure(chosen[FREQUENCY], ".0%"),
                    "vegetation_deficit": format_measure(chosen.canopy_pct, ".1f", "% canopy"),
                } if historical else {
                    TEMPERATURE: format_measure(chosen[TEMPERATURE], ".1f", " °C"),
                    "recurrence_fraction": (f"{chosen.dates_in_hottest_fifth:.0f} of "
                                            f"{chosen.dates_observed:.0f} dates"),
                    "vegetation_deficit": format_measure(chosen.ndvi, ".3f", " NDVI"),
                })
                st.table(pd.DataFrame([
                    {"Criterion": label, "Observed": values[key],
                     "Points": f"{chosen[f'{key}_points']:.1f} / "
                               f"{chosen[f'{key}_weight_pct']:.1f}"}
                    for key, label in criteria.items()
                ]))
                if historical:
                    st.caption(f"Measured on {format_measure(chosen.dates_observed, '.0f')} of "
                               f"{count} dates across the study period.")
                else:
                    st.caption(f"Available dates · {chosen.dates_observed:.0f}. Pixel coverage on the "
                               f"selected date · {format_measure(chosen.valid_fraction, '.1%')}.")
        elif pd.isna(chosen.dates_observed) and not historical:
            st.info("Unranked. No qualifying observations for this tract.")
        else:
            st.info(f"Unranked. Missing {chosen.missing_criteria}.")
        st.button("Open tract profile", on_click=open_panel, args=("Tract",))
    if not picks.empty:
        height = "content" if historical and len(picks) <= 5 else 255
        with st.container(height=height, border=False, gap=None if historical else "small"):
            for _, row in picks.iterrows():
                unit = row.unit_id
                st.button(f"{row[RANK]} · {names[unit]} · {row[SCORE]:.1f}",
                          key=f"screen_{unit}", type="tertiary", width="stretch",
                          on_click=choose_tract, args=(unit, True, True))
        period_columns = {"period": period, "city_observation_dates": count} if historical else {"date": day}
        export = picks.assign(tract=picks.unit_id.map(names), **period_columns).drop(
            columns=["vegetation_deficit", "missing_criteria"]
        )
        st.download_button("Download shortlist (CSV)", export.to_csv(index=False),
                           ("coolblocks_historical_shortlist.csv" if historical else
                            f"coolblocks_shortlist_{day}.csv"), "text/csv", key="download_shortlist",
                           on_click="ignore")
    with st.expander("How screening works"):
        criteria_text = ("mean relative surface heat and the hottest-fifth frequency. The rest "
                         "of the weight goes to low mapped canopy." if historical else
                         "measured heat today and the fraction of available dates in the hottest "
                         "fifth. The rest of the weight goes to low NDVI.")
        st.caption(f"The heat weight is shared by {criteria_text} Each active measure is scaled to "
                   "0–1 among eligible tracts and multiplied by its weight. A constant measure "
                   "contributes zero points. GEOID breaks ties at the shortlist limit.")
        if historical:
            st.caption("Final investments need evidence about exposure, vulnerability and feasibility.")


def show_archive_context(archive, selected, day):
    if "tracts" in archive:
        physical = archive["tracts"].set_index("unit_id").reindex([selected]).iloc[0]
        st.write(f"Mapped tree canopy **{format_measure(physical.canopy_pct, '.1f', '%')}** · "
                 f"Impervious surface **{format_measure(physical.impervious_pct, '.1f', '%')}**")
        st.caption("2023 NLCD estimates over the mapped land within this tract.")
        with st.expander("Coastal distance and community vulnerability"):
            st.write("Distance from a tract land-interior point to mapped ocean or bay "
                     f"**{format_measure(physical.marine_distance_km, '.2f', ' km')}**")
            st.write(f"2022 CDC/ATSDR national SVI rank **{format_measure(physical.svi_us_rank, '.2f')}**")
            st.caption("SVI is an area-level all-hazards indicator. The scale runs from 0 to 1 "
                       "with higher values indicating greater relative vulnerability.")
    if "weather" in archive:
        readings = archive["weather"].set_index("date")
        if day in readings.index:
            weather = readings.loc[day]
            st.caption("Long Beach Airport air temperature before the overpass · "
                       f"{format_measure(weather.airport_air_c, '.1f', ' °C')}")


def show_tract(tract, selected, rows, predictions, dates, day, date_text, archive):
    if tract is None:
        st.subheader("Select a tract")
        st.caption("Use the map, the hotspot list, or Find tract.")
        return
    st.subheader(tract["name"])
    st.caption(f"GEOID {selected} · {date_text}")
    st.caption(
        f"Hottest fifth on **{int(tract[HOT_DATES])} of {int(tract[OBSERVED_DATES])}** available dates."
        if pd.notna(tract[OBSERVED_DATES]) else "No qualifying observations across available dates."
    )
    if pd.isna(tract[TEMPERATURE]):
        st.info("No qualifying observation on this date. Choose an available date for the daily profile.")
    else:
        st.metric("Observed surface temperature", f"{tract[TEMPERATURE]:.1f} °C")
        st.write(f"**{tract[CITY_DELTA]:+.1f} °C** vs city mean · "
                 f"Heat percentile **{tract[HEAT_PERCENTILE]:.0f}**")
        st.caption(f"{tract.valid_fraction:.1%} valid pixel coverage")
    st.button("Compare this tract", key="compare_selected", on_click=choose_comparison, args=(selected,))
    if pd.notna(tract[TEMPERATURE]):
        st.markdown("**Environmental profile**")
        show_archive_context(archive, selected, day)
        for index in ("ndvi", "ndbi"):
            st.write(f"{INDEX_LABELS[index]} · **{tract[index]:.3f}** · "
                     f"Percentile {tract[f'{index}_percentile']:.0f}")
        with st.expander("City reference and water-related signal"):
            st.table(environmental_table(tract.to_frame(tract["name"]).T, rows))
            st.caption(INDEX_GUIDE)
        with st.expander("Model estimate for this tract"):
            st.write(f"Spatially held-out estimate **{tract[PREDICTION]:.1f} °C**")
            st.caption(f"Prediction minus observation {tract[ERROR]:+.1f} °C")
    history = predictions.loc[predictions.unit_id == selected].set_index("date").reindex(dates)
    with st.expander("Observation history"):
        st.dataframe(pd.DataFrame({
            "Date": dates,
            "Observed (°C)": history[TEMPERATURE].round(1).to_numpy(),
            "Hottest fifth": history.hottest_fifth.map({True: "Yes", False: "No"})
            .fillna("No qualifying observation").to_numpy(),
        }), hide_index=True)
        if "history" in archive:
            history = archive["history"]
            older = history.loc[history.unit_id == selected, ["date", TEMPERATURE, "valid_fraction"]]
            if not older.empty:
                st.markdown("**Additional 2022 and 2024 overpasses**")
                st.dataframe(older.rename(columns={
                    "date": "Date", TEMPERATURE: "Observed (°C)", "valid_fraction": "Valid fraction",
                }).round({"Observed (°C)": 1, "Valid fraction": 3}), hide_index=True)
                st.caption("These research observations supplement the history. Recurrence uses "
                           "the three 2023 pilot dates.")


def show_comparison(by_id, pair, names, rows, date_text, context):
    st.subheader("Compare tracts")
    st.caption(f"{date_text} · {len(rows)} measured tracts in the city reference")
    comparison_pickers(pair, names)
    if pair["A"] is None:
        st.caption("Choose tract A to start. You can also select a tract on the map.")
        return
    if pair["B"] is None:
        show_observed_peers(context, pair, names, rows)
        st.caption("Choose tract B from the map, the picker, or the observed peers.")
        return
    comparison = by_id.loc[list(pair.values())].set_axis(["A", "B"])
    show_pilot_comparison(comparison, pair, names, rows, context)


def comparison_pickers(pair, names):
    for label, unit in pair.items():
        slot = label.lower()
        st.session_state[f"comparison_{slot}"] = unit
        other = pair["B" if label == "A" else "A"]
        st.selectbox(f"Tract {label}", [key for key in names if key != other], index=None,
                     placeholder="Choose a Census tract", format_func=names.get,
                     key=f"comparison_{slot}", on_change=update_pair, args=(slot,))


def show_pilot_comparison(observations, pair, names, rows, context):
    a, b = observations.loc["A"], observations.loc["B"]
    if pd.notna(a[TEMPERATURE]) and pd.notna(b[TEMPERATURE]):
        difference = a[TEMPERATURE] - b[TEMPERATURE]
        st.write("Both tracts measured about the same surface temperature."
                 if abs(difference) < 0.05 else
                 f"**{abs(difference):.1f} °C {'warmer' if difference > 0 else 'cooler'}** in A than B.")
    else:
        st.info("At least one tract has no qualifying observation. Choose another date to compare them.")
    show_observed_peers(context, pair, names, rows)
    metrics = {
        "Surface temperature (°C)": (TEMPERATURE, ".1f", ""),
        "Difference from city mean (°C)": (CITY_DELTA, "+.1f", ""),
        "Temperature percentile": (HEAT_PERCENTILE, ".0f", ""),
        "Valid pixel coverage": ("valid_fraction", ".1%", ""),
        **{f"{index.upper()} percentile": (f"{index}_percentile", ".0f", "") for index in INDICES},
    }
    st.table(pd.DataFrame({
        label: {name: format_measure(tract[column], fmt, suffix)
                for name, (column, fmt, suffix) in metrics.items()}
        for label, tract in observations.iterrows()
    }))
    with st.expander("Citywide environmental reference"):
        st.table(environmental_table(observations, rows))
        st.caption(INDEX_GUIDE)
    with st.expander("Compare model estimates"):
        st.table(pd.DataFrame({
            label: {"Predicted surface temperature": format_measure(tract[PREDICTION], ".1f", " °C"),
                    "Prediction error": format_measure(tract[ERROR], "+.1f", " °C")}
            for label, tract in observations.iterrows()
        }))
        if pd.notna(a[PREDICTION]) and pd.notna(b[PREDICTION]):
            st.caption(f"Spatially held-out estimate for A minus B {a[PREDICTION]-b[PREDICTION]:+.1f} °C. "
                       "Error is predicted minus observed.")


def show_observed_peers(context, pair, names, rows):
    if context is None or pair["A"] is None:
        return
    with st.expander("Find observed peers"):
        profiles = measured_profiles(context, rows)
        reference = pair["A"]
        if reference not in profiles.index:
            st.caption("Tract A needs a qualifying surface temperature on this date and mapped land cover.")
            return
        comparison = st.radio("Look for", list(PEER_RULES), key="peer_comparison")
        _, change, _, tolerance = PEER_RULES[comparison]
        target, matching = ("more canopy", "impervious cover") if comparison == MORE_CANOPY else (
            "less impervious cover", "canopy"
        )
        st.caption(f"At least {abs(change)} percentage points {target}. Within {tolerance} points "
                   f"of A’s {matching} and {COAST_TOLERANCE_KM} km of A’s distance from marine waters.")
        a = profiles.loc[reference]
        st.write(f"**Tract A** · {a[TEMPERATURE]:.1f} °C · {a[CANOPY]:.1f}% canopy · "
                 f"{a[IMPERVIOUS]:.1f}% impervious")
        peers = observed_peers(profiles, reference, comparison)
        if peers.empty:
            st.caption("No measured matches on this date. Try the other comparison or select another date.")
        for unit, peer in peers.iterrows():
            st.button(
                f"{names[unit]} · {peer[TEMPERATURE]:.1f} °C · {peer[CANOPY]:.1f}% canopy · "
                f"{peer[IMPERVIOUS]:.1f}% impervious",
                key=f"peer_{unit}", on_click=choose_peer, args=(unit,), width="stretch",
                help="Use this tract as B",
            )
        st.caption("Select a peer to use it as tract B. Both temperatures were measured on the "
                   "selected date. Other neighborhood differences can affect surface temperature.")


def show_history_hotspots(mapped, field):
    recurring = field == FREQUENCY
    st.subheader("Recurring hotspots" if recurring else "Historically hotter tracts")
    st.caption("Ranked by share of dates in the hottest fifth." if recurring else
               "Ranked by how much warmer surfaces were than the same-date city average.")
    metric = FREQUENCY if recurring else RELATIVE
    ranked = mapped.loc[mapped[metric].notna()].sort_values(
        [metric, "dates_in_summary", "unit_id"], ascending=[False, False, True]
    )
    if not recurring:
        ranked = ranked.loc[ranked[metric].gt(0)]
    if ranked.empty:
        st.info("No tracts qualify for this ranking.")
        return

    def show_rows(items, key):
        with st.container(key=key, gap=None):
            for tract in items.itertuples():
                value = (f"{tract.hot_fraction:.0%}" if recurring else
                         f"{tract.mean_relative_lst_c:+.1f} °C")
                st.button(f"{tract.name} · {value}", key=f"history_rank_{tract.unit_id}",
                          width="stretch", type="tertiary", on_click=choose_tract,
                          args=(tract.unit_id, True, True))

    show_rows(ranked.head(6), "hotspot-list")
    if len(ranked) > 6:
        with st.expander(f"More tracts ({len(ranked) - 6})"), st.container(height=320, border=False):
            show_rows(ranked.iloc[6:], "hotspot-more")
    st.caption("Each qualifying summer gets equal weight.")


def show_history_tract(tract, active, context, annual, archive):
    if tract is None:
        st.subheader("Select a tract")
        st.caption("Use the map, the hotter-tract list, or Find tract.")
        return
    st.subheader(tract["name"])
    total = context.date.nunique()
    recorded = int(tract.dates_observed) if pd.notna(tract.dates_observed) else 0
    if pd.notna(tract[RELATIVE]):
        st.metric("Average difference from city mean", f"{tract[RELATIVE]:+.1f} °C")
        st.write(f"**{tract[FREQUENCY]:.0%}** in the hottest fifth · "
                 f"Average heat percentile **{tract[PERCENTILE]:.0f}**")
        st.caption(f"{int(tract.hot_dates_in_summary)} hot dates among "
                   f"{int(tract.dates_in_summary)} included readings across "
                   f"{int(tract.years_in_summary)} qualifying summers. The percentage weights summers equally.")
    else:
        st.info("This tract has fewer than two qualifying summers for a historical heat summary.")
    coverage = format_measure(tract.mean_pixel_coverage, ".0%")
    st.caption(f"Measured on {recorded} of {total} city dates."
               + (f" Average valid pixel coverage {coverage}." if pd.notna(tract.mean_pixel_coverage) else ""))
    st.button("Compare this tract", key="compare_selected", on_click=choose_comparison, args=(active,))
    st.markdown("**Environmental profile**")
    show_archive_context(archive, active, None)
    with st.expander("Vegetation and surface signals"):
        for index in INDICES:
            st.write(f"{INDEX_LABELS[index]} · Average city percentile "
                     f"**{format_measure(tract[f'mean_{index}_percentile'], '.0f')}**")
        st.caption(INDEX_GUIDE)
    with st.expander("Seasonal summaries and individual readings"):
        sample = annual.loc[annual.unit_id.eq(active)]
        st.caption("A summer qualifies with readings on at least half its city dates and at "
                   "least three dates. Each dot is an accepted reading.")
        series = context.loc[context.unit_id.eq(active)].set_index("date").reindex(
            sorted(context.date.unique())
        )
        if not series.empty and recorded:
            series.index = pd.to_datetime(series.index)
            st.scatter_chart(
                series.rename(columns={"above_city_mean_c": "Difference from city mean (°C)"}),
                y="Difference from city mean (°C)", height=205,
            )
        st.dataframe(sample.assign(
            **{RELATIVE: sample[RELATIVE].where(sample.eligible),
               FREQUENCY: (100 * sample[FREQUENCY]).where(sample.eligible)}
        ).rename(columns={
            "year": "Summer", "dates_observed": "Dates measured", "dates_available": "City dates",
            RELATIVE: "Relative heat (°C)", FREQUENCY: "Hot dates (%)",
        })[["Summer", "Dates measured", "City dates", "Relative heat (°C)", "Hot dates (%)"]]
            .round(1), hide_index=True)
        st.dataframe(series.rename(columns={
            TEMPERATURE: "Surface temperature (°C)", "above_city_mean_c": "Above city mean (°C)",
            "valid_fraction": "Valid pixel fraction",
        })[["Surface temperature (°C)", "Above city mean (°C)", "Valid pixel fraction"]]
            .round(2))
        st.caption("These are individual satellite readings of surface heat at overpass time.")


def show_history_comparison(mapped, pair, names, context, period):
    st.subheader("Compare tracts")
    st.caption(period)
    comparison_pickers(pair, names)
    if not all(pair.values()):
        st.caption("Choose two tracts using the pickers or the map.")
        return
    paired, common = paired_history(context, pair["A"], pair["B"])
    data = mapped.set_index("unit_id").loc[list(pair.values())].set_axis(["A", "B"])
    available = (f"Measured dates · A {format_measure(data.at['A', 'dates_observed'], '.0f')} · "
                 f"B {format_measure(data.at['B', 'dates_observed'], '.0f')}.")
    if not paired.empty and paired[RELATIVE].notna().all():
        comparable = paired.set_index("unit_id").loc[list(pair.values())].set_axis(["A", "B"])
        difference = comparable.at["A", RELATIVE] - comparable.at["B", RELATIVE]
        st.write("**Similar relative surface heat** across comparable summers."
                 if abs(difference) < .05 else
                 f"**{abs(difference):.1f} °C {'warmer' if difference > 0 else 'cooler'}** in A than B.")
        st.caption(f"{int(comparable.at['A', 'dates_in_summary'])} shared observation dates used "
                   f"across {int(comparable.at['A', 'years_in_summary'])} summers. {available}")
        data[[RELATIVE, FREQUENCY, PERCENTILE]] = comparable[[RELATIVE, FREQUENCY, PERCENTILE]]
    else:
        st.info("Fewer than two qualifying summers with shared dates. Historical heat comparison unavailable.")
        st.caption(f"{common} shared observation dates. {available}")
        data[[RELATIVE, FREQUENCY, PERCENTILE]] = float("nan")
    metrics = {
        "Relative surface heat": (RELATIVE, "+.1f", " °C"),
        "Hottest-fifth frequency": (FREQUENCY, ".0%", ""),
        "Average heat percentile": (PERCENTILE, ".0f", ""),
        "Mapped canopy · 2023": (CANOPY, ".1f", "%"),
        "Mapped impervious · 2023": (IMPERVIOUS, ".1f", "%"),
        "National SVI rank · 2022": ("svi_us_rank", ".2f", ""),
    }
    st.table(pd.DataFrame({
        label: {name: format_measure(tract[column], fmt, suffix)
                for name, (column, fmt, suffix) in metrics.items()}
        for label, tract in data.iterrows()
    }))
    st.caption("Cover and vulnerability provide context. Differences between tracts cannot establish cooling effects.")


def show_history_methods(context, summary, period, scores):
    st.subheader("Data & methods")
    st.write(f"{period} · {context.date.nunique()} sampled overpasses across Long Beach.")
    st.write("Each date is compared with the equal-tract mean of measured Census tracts. "
             "Each qualifying summer contributes equally. A tract needs readings on at least "
             "half its city dates and at least three dates in a summer, and at least two "
             "qualifying summers for a history summary.")
    st.write("Readings measure ground and rooftop surfaces at satellite overpass time. "
             "They do not measure air temperature, daily heat exposure, or how much an investment would cool a tract.")
    st.download_button("Download historical tract summaries (CSV)", summary.to_csv(index=False),
                       "coolblocks_historical_tracts.csv", "text/csv")
    st.markdown("[Historical archive and quality checks](https://github.com/okfrisbee/coolblocks/"
                "blob/analysis/environmental-audit/docs/mvp/HISTORICAL-DATA.md)")
    if scores is not None:
        with st.expander("Historical model evaluation"):
            model = scores.loc[scores.protocol.eq("joint") & scores.model.eq("physical_weather_linear")].iloc[0]
            history = scores.loc[scores.protocol.str.startswith("forward_")
                                 & scores.model.eq("past_hot_frequency_rule")].iloc[0]
            st.write(f"The strongest joint test estimated surface temperature with "
                     f"**{model.mae:.2f} °C average absolute error** in held-out areas and years.")
            st.write(f"Past observed hot frequency identified **{history.hot_tracts_captured:.0f} of "
                     f"{history.shortlist_capacity:.0f} hot slots** in the 2026 forward test. "
                     "The map and shortlist use historical observations.")
            st.caption("Estimation accuracy on measured surfaces does not establish reliability "
                       "for unobserved areas or predict cooling from a project.")
            st.markdown("[Review the model results](https://github.com/okfrisbee/coolblocks/"
                        "blob/analysis/environmental-audit/docs/mvp/HISTORICAL-MODELS.md)")
    st.button("Open 2023 pilot data and model diagnostics", on_click=open_pilot_methods)


st.set_page_config(page_title="CoolBlocks · Long Beach", layout="wide")
st.html("""
<style>
  .block-container { padding-top: 3.85rem; padding-bottom: 1.2rem; max-width: 1600px; }
  .st-key-workspace_header p { margin-bottom: 0; }
  .cb-legend { color:#445448; font-size:.79rem; }
  .cb-legend > div { display:flex; flex-wrap:wrap; gap:3px 11px; margin-top:3px; }
  .cb-legend span { white-space:nowrap; }
  .cb-legend i { display:inline-block; width:10px; height:10px; margin-right:4px; }
  .cb-legend p { margin:6px 0 0; }
  .cb-mobile { display:none; }
  .st-key-context_panel [data-testid="stTable"] { overflow-x:auto; }
  .st-key-context_panel [data-testid="stTable"] td { white-space:nowrap; }
  .st-key-context_panel h2, .st-key-context_panel h3 { font-size:1.2rem; }
  .st-key-planning_panel button { padding-inline:.62rem; min-width:0; }
  :is(.st-key-hotspot-list, .st-key-hotspot-more) button {
    justify-content:flex-start; border-bottom:1px solid #d7ded5; border-radius:0;
    text-align:left; min-height:38px;
  }
  :is(.st-key-hotspot-list, .st-key-hotspot-more) button [data-testid="stMarkdownContainer"] {
    width:100%; text-align:left;
  }
  :is(.st-key-hotspot-list, .st-key-hotspot-more) button p { text-align:left; }
  @media (pointer: coarse) {
    :is(.st-key-hotspot-list, .st-key-hotspot-more) button { min-height:44px; }
  }
  @media (min-width: 900px) {
    .st-key-context_panel {
      max-height: 630px; overflow-y: auto; padding-right:8px; scrollbar-gutter:stable;
    }
  }
  @media (max-width: 760px) {
    .block-container { padding-top: 3.8rem; }
    .cb-mobile { display:block; font-size:.86rem; }
  }
</style>
""")
if not all(path.exists() for path in REQUIRED):
    st.warning("The bundled demo files are missing. Restore them from Git, or regenerate them "
               "from the project root with `make data features train`.")
    st.stop()

units, predictions, metadata, archive = load_outputs(
    tuple(path.stat().st_mtime_ns if path.is_file() else None for path in [*REQUIRED, *ARCHIVE.values()])
)
dates = sorted(predictions.date.unique())
if not dates:
    st.info("No tracts passed the coverage checks.")
    st.stop()

has_history = "observations" in archive and "tracts" in archive
st.session_state.setdefault("daily_mode", not has_history)
historical_mode = has_history and not st.session_state.daily_mode
st.session_state.setdefault("active_panel", "Hotspots")
st.session_state.setdefault("show_methods", False)
for key, default in [("heat_weight", 70), ("current_heat_share", 70), ("shortlist_size", 10)]:
    st.session_state.setdefault(key, default)
names = units.sort_values("unit_id").set_index("unit_id").name.to_dict()
with st.container(key="workspace_header", horizontal=True, horizontal_alignment="distribute",
                  vertical_alignment="center"):
    st.html('<p id="map-controls"><strong style="font-size:1.2rem">CoolBlocks</strong>'
            ' <span style="color:#526158">· Long Beach, California</span></p>')
    with st.container(horizontal=True, gap="small", width="content"):
        if has_history:
            st.button("2023 pilot dates" if historical_mode else "Historical heat",
                      key="mode_toggle", on_click=change_mode, args=(historical_mode,))
        st.button("Back to workspace" if st.session_state.show_methods else "Data & methods",
                  key="methods_toggle", on_click=lambda: st.session_state.update(
                      show_methods=not st.session_state.show_methods))

def layer_picker(options, key):
    return st.selectbox(
        "Layer", options, key=key,
        on_change=lambda: open_panel("Shortlist") if st.session_state[key] == "Screening score" else None,
    )

if historical_mode:
    layer_control, finder = st.columns([1.35, 1.45], gap="small")
    with layer_control:
        view = layer_picker(HISTORY_VIEWS, "history_layer")
    field = HISTORY_VIEWS[view]
    history, annual, summary = load_history(archive["observations"])
    seasons = sorted(history.year.unique())
    period = f"June–September {seasons[0]}–{seasons[-1]}"
    history_count = history.date.nunique()
else:
    layer_control, date_control, finder = st.columns([1.35, 1, 1.45], gap="medium")
    with layer_control:
        view = layer_picker(VIEWS, "map_view")
    with date_control:
        day = st.selectbox("Observation date", dates, index=len(dates) - 1,
                           format_func=lambda value: pd.Timestamp(value).strftime("%b %d, %Y"),
                           key="observation_date")
    field = VIEWS[view]
with finder:
    st.session_state["find_tract"] = st.session_state.get("active_tract")
    st.selectbox("Find tract", names, index=None, placeholder="Search Census tract or GEOID",
                 format_func=lambda unit: f"{names[unit]} · {unit}", key="find_tract",
                 on_change=lambda: choose_tract(st.session_state.find_tract, recenter=True))

needs_ranking = field == SCORE or st.session_state.active_panel == "Shortlist"
ranked_screen = None
if historical_mode:
    physical = archive["tracts"]
    mapped = units.merge(summary, on="unit_id", how="left", validate="one_to_one").merge(
        physical, on="unit_id", how="left", validate="one_to_one")
    if needs_ranking:
        ranked_screen = screen_history(summary, physical, st.session_state.heat_weight,
                                       st.session_state.current_heat_share)
else:
    date_text = pd.Timestamp(day).strftime("%b %d, %Y")
    rows = predictions.loc[predictions.date == day]
    mapped = units.merge(rows, on="unit_id", how="left", validate="one_to_one").merge(
        hotspot_recurrence(predictions), on="unit_id", how="left", validate="one_to_one")
    if needs_ranking:
        ranked_screen = screen_tracts(predictions, day, st.session_state.heat_weight,
                                     st.session_state.current_heat_share)
mapped = mapped.sort_values("unit_id")
if ranked_screen is not None:
    mapped = mapped.merge(ranked_screen[["unit_id", SCORE, RANK]], on="unit_id",
                          how="left", validate="one_to_one")
by_id = mapped.set_index("unit_id")
active = st.session_state.get("active_tract")
pair = {label: st.session_state.get(f"tract_{label.lower()}") for label in ("A", "B")}
scale = map_scale(mapped if historical_mode else predictions, field, len(dates))

st.html('<div class="cb-mobile"><a href="#map-context">Go to tract panel</a></div>')
map_column, panel_column = st.columns([2.35, 1], gap="medium")
with map_column:
    if historical_mode:
        context = f"{period} · {history_count} sampled dates"
        if field == FREQUENCY:
            context += " · Summers weighted equally"
        elif field == SCORE:
            context += f" · {ranked_screen[RANK].notna().sum()} ranked tracts"
        elif field == "svi_us_rank":
            context = "Higher values indicate greater relative social vulnerability across hazards."
        elif field in (CANOPY, IMPERVIOUS):
            context = "2023 land cover estimates within the mapped land area of each tract."
    else:
        context = (f"Recurrence spans {len(dates)} overpasses · Daily profiles use {date_text}."
                   if field == HOT_DATES else f"{date_text} · {len(rows)} measured tracts · "
                   f"City mean {rows[TEMPERATURE].mean():.1f} °C")
        if field in (PREDICTION, ERROR):
            context = f"{date_text} · Model estimates from spatial validation · {len(rows)} measured tracts"
        elif field == SCORE:
            context = f"{date_text} · Exploratory screening · {ranked_screen[RANK].notna().sum()} ranked tracts"
    show_legend(scale, context, "Unranked" if field == SCORE else "No data")
    st_folium(
        build_map(units), key="heat_map", height=500, use_container_width=True,
        feature_group_to_add=thematic_layer(
            mapped, field, scale, active, pair if st.session_state.active_panel == "Compare" else {}
        ),
        center=st.session_state.pop("map_center", None),
        returned_objects=["last_object_clicked", "last_object_clicked_count", "bounds"],
        on_change=map_clicked,
    )
    if field not in (CANOPY, IMPERVIOUS, "svi_us_rank"):
        st.caption("Satellite-observed surface temperature describes the ground and rooftops.")

with panel_column:
    st.html('<div class="cb-mobile"><a href="#map-controls">Back to map controls</a></div>')
    with st.container(key="context_panel"):
        st.html('<div id="map-context" tabindex="-1" aria-label="Tract context panel"></div>')
        if st.session_state.pop("focus_panel", False):
            st.html('<script>requestAnimationFrame(() => document.getElementById("map-context")'
                    '?.focus());</script>', unsafe_allow_javascript=True)
        if st.session_state.show_methods:
            if historical_mode:
                show_history_methods(history, summary, period, archive.get("historical_ml"))
            else:
                show_methods(metadata, rows, dates, day, archive)
        else:
            st.session_state.planning_panel = st.session_state.active_panel
            panel = st.segmented_control(
                "Map context", ["Hotspots", "Tract", "Compare", "Shortlist"], key="planning_panel",
                required=True, label_visibility="collapsed",
                on_change=select_panel,
            )
            if historical_mode:
                if panel == "Hotspots":
                    show_history_hotspots(mapped, field)
                elif panel == "Tract":
                    show_history_tract(by_id.loc[active] if active else None, active, history, annual, archive)
                elif panel == "Shortlist":
                    show_shortlist(ranked_screen, names, active, None, period, history_count)
                else:
                    show_history_comparison(mapped, pair, names, history, period)
            elif panel == "Hotspots":
                if field == HOT_DATES:
                    ranked = mapped.loc[mapped[OBSERVED_DATES].notna()].sort_values(
                        [HOT_DATES, OBSERVED_DATES, "unit_id"], ascending=[False, False, True])
                else:
                    ranked = mapped.loc[mapped.hottest_fifth.eq(True)].sort_values(
                        [TEMPERATURE, "unit_id"], ascending=[False, True])
                show_hotspots(ranked, field == HOT_DATES, len(dates))
            elif panel == "Tract":
                show_tract(by_id.loc[active] if active else None, active, rows, predictions, dates,
                           day, date_text, archive)
                with st.expander("Environmental relationships"):
                    city = mapped.loc[mapped[TEMPERATURE].notna()]
                    show_relationships(city, predictions, day, dates, active)
            elif panel == "Shortlist":
                show_shortlist(ranked_screen, names, active, day)
            else:
                show_comparison(by_id, pair, names, rows, date_text, archive.get("tracts"))

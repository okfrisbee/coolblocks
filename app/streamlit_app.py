"""Investigate Long Beach surface heat using the bundled observations and model outputs."""

import json
from pathlib import Path

import folium
import geopandas as gpd
import pandas as pd
import streamlit as st
from shapely.geometry import Point
from streamlit_folium import st_folium

from coolblocks.environmental import (
    INDICES,
    TEMPERATURE,
    heat_quartile_summary,
    hotspot_recurrence,
    tract_context,
)

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = [
    ROOT / "data/processed/units.geojson",
    ROOT / "results/predictions.parquet",
    ROOT / "results/run_metadata.json",
]
PREDICTION = "oof_predicted_lst_celsius"
ERROR = "prediction_error_celsius"
CITY_DELTA = "above_city_mean_c"
HEAT_PERCENTILE = f"{TEMPERATURE}_percentile"
HOT_DATES = "dates_in_hottest_fifth"
OBSERVED_DATES = "dates_observed"
VIEWS = {
    "Observed temperature": TEMPERATURE,
    "Relative to city mean": CITY_DELTA,
    "Recurring hotspots": HOT_DATES,
    "Predicted temperature": PREDICTION,
    "Prediction error": ERROR,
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
    return units, predictions, json.loads(REQUIRED[2].read_text())


def build_map(units, mapped, predictions, field, date_count):
    west, south, east, north = units.total_bounds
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
    chart.fit_bounds([[south, west], [north, east]], padding=(12, 12), max_zoom=12)
    chart.get_root().header.add_child(folium.Element("""
    <style>
        .legend.leaflet-control {
            background: white;
            color: #222;
            padding: 8px 12px;
            border-radius: 6px;
            box-shadow: 0 1px 6px rgba(0, 0, 0, 0.3);
        }
        .legend.leaflet-control svg { display: block; }
        .legend.leaflet-control svg text { font-size: 11px; }
        .leaflet-tooltip { font-size: 12px; }
    </style>
    """))
    if field == HOT_DATES:
        bins = [step - 0.5 for step in range(max(date_count + 2, 4))]
        palette, legend = "YlGnBu", "Number of dates in the hottest fifth"
    elif field in (CITY_DELTA, ERROR):
        extent = max(float(predictions[field].abs().max()), 0.1)
        bins = [-extent + 2 * extent * i / 7 for i in range(8)]
        palette = "RdBu_r"
        legend = (
            "Observed minus citywide mean (°C)" if field == CITY_DELTA
            else "Prediction error: predicted − observed (°C)"
        )
    else:
        # Observed and predicted maps use the same temperature scale across dates.
        low = min(predictions[TEMPERATURE].min(), predictions[PREDICTION].min())
        high = max(predictions[TEMPERATURE].max(), predictions[PREDICTION].max(), low + 0.1)
        bins = [low + (high - low) * i / 7 for i in range(8)]
        palette, legend = "YlOrRd", "Land surface temperature (°C)"

    # Format tooltips separately from the unrounded numbers used to color the map.
    features = mapped[["unit_id", "name", "geometry"]].copy()
    tooltip_fields = {
        TEMPERATURE: ("Observed surface temperature (°C)", ".1f"),
        CITY_DELTA: ("Relative to city mean (°C)", "+.1f"),
        HEAT_PERCENTILE: ("Temperature percentile", ".0f"),
        "valid_fraction": ("Valid pixel coverage", ".0%"),
        HOT_DATES: ("Dates in hottest fifth", ".0f"),
        OBSERVED_DATES: ("Available observations", ".0f"),
        PREDICTION: ("Spatially held-out prediction (°C)", ".1f"),
        ERROR: ("Prediction error (°C)", "+.1f"),
    }
    for name, (_, formatting) in tooltip_fields.items():
        features[name] = mapped[name].map(
            lambda value, spec=formatting: format(value, spec) if pd.notna(value) else "Unavailable"
        )
    features["heat_group"] = mapped["hottest_fifth"].map(
        {True: "Hottest fifth on selected date", False: "Other measured tract"}
    ).fillna("Unavailable on selected date")
    layer = folium.Choropleth(
        geo_data=features.to_json(),
        data=mapped,
        columns=["unit_id", field],
        key_on="feature.properties.unit_id",
        bins=bins,
        fill_color=palette,
        fill_opacity=0.85,
        nan_fill_color="#8d969c",
        nan_fill_opacity=0.42,
        line_weight=0.6,
        line_color="#555555",
        legend_name=legend,
        highlight=True,
    ).add_to(chart)
    if field == HOT_DATES:
        layer.color_scale.tick_labels = list(range(date_count + 1))
        visible_fields = (HOT_DATES, OBSERVED_DATES, TEMPERATURE)
    elif field in (PREDICTION, ERROR):
        visible_fields = (PREDICTION, TEMPERATURE, ERROR)
    else:
        visible_fields = (TEMPERATURE, CITY_DELTA, HEAT_PERCENTILE, "valid_fraction")
    layer.color_scale.width = 270
    layer.color_scale.max_labels = 5
    folium.GeoJsonTooltip(
        fields=["name", "heat_group", *visible_fields],
        aliases=["Tract", "Heat group", *(tooltip_fields[name][0] for name in visible_fields)],
        direction="bottom",
        localize=True,
        sticky=False,
    ).add_to(layer.geojson)
    return chart


def environmental_table(sample, city):
    """Show the same index context for a single tract or a pair."""
    table = {}
    for label, tract in sample.iterrows():
        table[label] = [
            f"{tract[index]:.3f} · percentile {tract[f'{index}_percentile']:.0f}"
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


def choose_comparison(unit):
    st.session_state["comparison_a"] = unit


st.set_page_config(page_title="CoolBlocks · Long Beach", layout="wide")
st.title("CoolBlocks")
st.subheader("Investigate neighborhood surface heat in Long Beach")
st.write("Find the hottest measured Census tracts, inspect their environmental signals, "
         "and compare two tracts on the same date.")
st.caption("Landsat measures surface temperature from an overpass. Air temperature and "
           "personal heat exposure require other measurements.")

if not all(path.exists() for path in REQUIRED):
    st.warning("The bundled demo files are missing. Restore them from Git, or regenerate them "
               "from the project root with `make data features train`.")
    st.stop()

units, predictions, metadata = load_outputs(tuple(path.stat().st_mtime_ns for path in REQUIRED))
dates = sorted(predictions.date.unique())
if not dates:
    st.info("No tracts passed the coverage checks.")
    st.stop()

view_control, date_control = st.columns([3, 1])
with view_control:
    view = st.radio("Map view", list(VIEWS), horizontal=True, key="map_view")
with date_control:
    date = st.selectbox(
        "Satellite observation date", dates, index=len(dates) - 1,
        format_func=lambda value: pd.Timestamp(value).strftime("%b %d, %Y"),
        key="observation_date",
    )
date_label = pd.Timestamp(date).strftime("%B %d, %Y")
field = VIEWS[view]
rows = predictions.loc[predictions.date == date]
city_mean = rows[TEMPERATURE].mean()
recurrence = hotspot_recurrence(predictions)
mapped = units.merge(rows, on="unit_id", how="left", validate="one_to_one").merge(
    recurrence, on="unit_id", how="left", validate="one_to_one"
).sort_values("unit_id")
by_id = mapped.set_index("unit_id")
names = by_id.name.to_dict()
date_options = mapped.loc[mapped[TEMPERATURE].notna(), "unit_id"].tolist()
ranked_heat = mapped.loc[mapped.hottest_fifth.eq(True)].sort_values(
    [TEMPERATURE, "unit_id"], ascending=[False, True]
)
ranked_recurrence = mapped.loc[mapped[OBSERVED_DATES].notna()].sort_values(
    [HOT_DATES, OBSERVED_DATES, "unit_id"], ascending=[False, False, True]
)
options = ranked_recurrence.unit_id.tolist() if field == HOT_DATES else date_options
for key, valid_options in [
    ("selected_tract", options), ("comparison_a", date_options), ("comparison_b", date_options)
]:
    if st.session_state.get(key) not in valid_options:
        st.session_state[key] = None

st.subheader(view)
if field == HOT_DATES:
    st.caption(
        f"Each tract is colored by its count in the hottest fifth across {len(dates)} satellite "
        "dates. The available observation count can vary by tract. These snapshots can guide "
        "follow-up, and cover too little time to establish a long-term heat pattern."
    )
else:
    descriptions = {
        TEMPERATURE: "Darker red shows higher observed surface temperature.",
        CITY_DELTA: "Red shows temperatures above the same-date citywide mean. Blue shows below.",
        PREDICTION: "Each estimate comes from the spatial fold that held out that tract.",
        ERROR: "Error is predicted minus observed. Blue underestimates. Red overestimates.",
    }
    st.caption(descriptions[field])
st.caption(f"{date_label} · {len(rows)} measured tracts · Citywide mean {city_mean:.1f} °C. "
           "Gray means no qualifying data for the map view.")

map_column, detail_column = st.columns([2.6, 1.15])
with map_column:
    interaction = st_folium(
        build_map(units, mapped, predictions, field, len(dates)),
        key=f"tract-map-{date}-{view}",
        height=520,
        use_container_width=True,
        returned_objects=["last_object_clicked", "last_object_clicked_count"],
    ) or {}
    click = interaction.get("last_object_clicked")
    if click:
        click_key = (
            date, view, interaction.get("last_object_clicked_count"), click["lng"], click["lat"]
        )
        if click_key != st.session_state.get("last_map_click"):
            st.session_state["last_map_click"] = click_key
            selectable = mapped.loc[mapped.unit_id.isin(options)]
            hits = selectable.loc[selectable.geometry.covers(Point(click["lng"], click["lat"]))]
            if not hits.empty:
                st.session_state["selected_tract"] = hits.iloc[0].unit_id

    if field == HOT_DATES:
        with st.expander("Rank tracts by recurring heat", expanded=True):
            ranking = ranked_recurrence[["name", HOT_DATES, OBSERVED_DATES]].rename(columns={
                "name": "Census tract", HOT_DATES: "Dates in hottest fifth",
                OBSERVED_DATES: "Available observations",
            }).astype({"Dates in hottest fifth": "int", "Available observations": "int"})
            st.dataframe(ranking, hide_index=True, height=240)
            st.caption("Sorted by hot-date count, then available dates. You can sort any column "
                       "or use the ranked tract dropdown to investigate.")
    else:
        with st.expander(f"Hottest tracts on {date_label} ({len(ranked_heat)})"):
            ranking = ranked_heat[["name", TEMPERATURE, CITY_DELTA, HEAT_PERCENTILE]].rename(
                columns={
                    "name": "Census tract",
                    TEMPERATURE: "Observed (°C)",
                    CITY_DELTA: "Relative to city mean (°C)",
                    HEAT_PERCENTILE: "Temperature percentile",
                },
            ).round({"Observed (°C)": 1, "Relative to city mean (°C)": 1,
                     "Temperature percentile": 0})
            st.dataframe(ranking, hide_index=True, height=240)
            st.caption("The hottest fifth includes one in five measured tracts, rounded down.")

with detail_column:
    st.subheader("Tract details")
    selected = st.selectbox(
        "Click the map or choose a tract", options, index=None,
        placeholder="Select a Census tract…", format_func=names.get, key="selected_tract",
    )
    has_observation = selected in date_options
    if selected is None:
        st.write("Pick a tract to see its observed heat, data coverage, and recurring hot dates.")
    else:
        tract = by_id.loc[selected]
        st.write(f"**{names[selected]}**")
        st.caption(f"In the hottest fifth on **{int(tract[HOT_DATES])} of "
                   f"{int(tract[OBSERVED_DATES])}** available dates.")
        if has_observation:
            st.caption(f"{date_label} · {tract.valid_fraction:.1%} valid pixel coverage")
            st.metric("Observed surface temperature", f"{tract[TEMPERATURE]:.1f} °C")
            delta_metric, percentile_metric = st.columns(2)
            delta_metric.metric("Relative to citywide mean", f"{tract[CITY_DELTA]:+.1f} °C")
            percentile_metric.metric("Temperature percentile", f"{tract[HEAT_PERCENTILE]:.0f}")
            if tract.hottest_fifth:
                st.markdown("**Hottest fifth on this date**")
            st.button("Compare this tract", width="stretch", on_click=choose_comparison,
                      args=(selected,), key="compare_selected")
            with st.expander("Model estimate for this tract"):
                st.metric("Predicted surface temperature", f"{tract[PREDICTION]:.1f} °C")
                st.metric("Prediction error", f"{tract[ERROR]:+.1f} °C")
                st.caption("Spatially held-out estimate. Error is predicted minus observed.")
        else:
            st.info(f"No qualifying observation for this tract on {date_label}. "
                    "Choose an available date to see its environmental profile and compare it.")
        history = predictions.loc[predictions.unit_id == selected].set_index("date")
        with st.expander("Observation history"):
            st.dataframe(pd.DataFrame({
                "Date": dates,
                "Observed (°C)": history[TEMPERATURE].reindex(dates).round(1).to_numpy(),
                "Hottest fifth": history.hottest_fifth.map({True: "Yes", False: "No"})
                .reindex(dates, fill_value="No qualifying observation").to_numpy(),
            }), hide_index=True)

if has_observation:
    st.subheader("Environmental profile")
    st.caption(f"{names[selected]} · {date_label}. Higher percentiles indicate higher values "
               "relative to other tracts measured that day.")
    st.table(environmental_table(by_id.loc[[selected]].rename(index=names), rows))
    st.caption(INDEX_GUIDE)

st.divider()
st.subheader("Compare two tracts")
st.caption(f"Compare observed conditions on {date_label}. The citywide reference includes "
           f"the {len(rows)} measured tracts on that date.")
first, second = st.columns(2)
with first:
    tract_a = st.selectbox("Tract A", date_options, index=None, placeholder="Choose first tract…",
                           format_func=names.get, key="comparison_a")
second_options = [unit for unit in date_options if unit != tract_a]
if st.session_state.get("comparison_b") not in second_options:
    st.session_state["comparison_b"] = None
with second:
    tract_b = st.selectbox(
        "Tract B", second_options, index=None, placeholder="Choose second tract…",
        format_func=names.get, key="comparison_b",
    )
if tract_a and tract_b:
    a, b = by_id.loc[tract_a], by_id.loc[tract_b]
    difference = a[TEMPERATURE] - b[TEMPERATURE]
    if abs(difference) < 0.05:
        st.write("Both tracts had approximately the same observed surface temperature.")
    else:
        st.write(f"**{names[tract_a]}** measured **{abs(difference):.1f} °C "
                 f"{'warmer' if difference > 0 else 'cooler'}** than **{names[tract_b]}**.")
    pair = by_id.loc[[tract_a, tract_b]].copy()
    pair.index = [f"A · {names[tract_a]}", f"B · {names[tract_b]}"]
    st.table(pd.DataFrame({
        name: {
            "Observed surface temperature": f"{tract[TEMPERATURE]:.1f} °C",
            "Relative to citywide mean": f"{tract[CITY_DELTA]:+.1f} °C",
            "Temperature percentile": f"{tract[HEAT_PERCENTILE]:.0f}",
            "Valid pixel coverage": f"{tract.valid_fraction:.1%}",
        }
        for name, tract in pair.iterrows()
    }))
    st.table(environmental_table(pair, rows))
    st.caption("The index values describe observed differences between the tracts. "
               "Those differences alone cannot explain the temperature gap.")
    if not has_observation:
        st.caption(INDEX_GUIDE)
    with st.expander("Compare model estimates"):
        st.table(pd.DataFrame({
            name: {
                "Predicted surface temperature": f"{tract[PREDICTION]:.1f} °C",
                "Prediction error": f"{tract[ERROR]:+.1f} °C",
            }
            for name, tract in pair.iterrows()
        }))
        predicted_difference = a[PREDICTION] - b[PREDICTION]
        st.caption(
            f"The spatially held-out estimate for A minus B is {predicted_difference:+.1f} °C. "
            "Error is predicted minus observed."
        )
else:
    st.caption("Select both tracts to compare them.")

st.divider()
st.subheader("Environmental relationships")
st.caption(f"Observed satellite data · {date_label}. Each dot is a measured tract.")
index = st.selectbox("Environmental indicator", INDICES, format_func=INDEX_LABELS.get,
                     key="environment_index")
relationship_chart(mapped.loc[mapped[TEMPERATURE].notna()], index, selected)
summary = heat_quartile_summary(predictions)
date_groups = summary.loc[summary.date == date].set_index("group")
if date_groups.at["hottest", "n"]:
    st.write(
        f"On this date, the hottest quarter averaged **{date_groups.at['hottest', index]:.3f}** "
        f"on {index.upper()}, and the coolest quarter averaged "
        f"**{date_groups.at['coolest', index]:.3f}** "
        f"({int(date_groups.at['hottest', 'n'])} tracts per group)."
    )
contrasts = summary.loc[summary.group == "hottest_minus_coolest"]
if contrasts.ndvi.lt(0).all() and contrasts.ndbi.gt(0).all():
    st.write(f"Across the {len(dates)} observation dates, the hottest quarter consistently "
             "had a lower vegetation signal and a higher built-up signal than the coolest quarter. "
             "The strength of these differences varied by date.")
if not has_observation and not (tract_a and tract_b):
    st.caption(INDEX_GUIDE)
st.caption("Observed associations alone cannot establish why a tract is hotter.")
if index == "ndwi":
    st.caption("In the audit, tracts with a higher NDWI usually had a lower NDVI. "
               "The chart cannot isolate a separate water-related effect.")

with st.expander("About the model, data quality, and limitations"):
    st.markdown("**Model evaluation**")
    st.write(
        f"Selected model: **{metadata['selected_model'].replace('_', ' ').title()}**. "
        "The model estimates same-date surface temperature from the three indices. Each displayed "
        "prediction was made by a model trained without that tract or any of its dates. The table "
        "pools held-out predictions. Model selection used mean fold MAE."
    )
    st.dataframe(
        pd.DataFrame(metadata["pooled_oof_metrics"]).T.rename(
            columns={"mae": "MAE (°C)", "rmse": "RMSE (°C)", "r2": "R²"}
        ).round(3)
    )
    st.caption("MAE is the average absolute error. RMSE weights larger errors more. "
               "R² describes explained variation.")
    st.write(
        "The environmental audit found a small temperature-estimation gain from the indices. "
        "Its model-based shortlists did not improve on a low-NDVI ranking in the example budget "
        "test. The map's heat percentiles and recurrence counts come from the observations."
    )
    st.markdown("**Observation coverage**")
    st.write(
        "These are satellite surface temperature retrievals from Census tracts clipped to Long "
        "Beach. Observations must have at least 30 valid pixels and 50% valid coverage. Missing "
        "dates contribute neither a hot count nor an available observation. Shorelines and masked "
        "pixels can affect tract averages. Thermal measurements have roughly 100 m native "
        "resolution and are resampled to a 30 m grid."
    )
    st.write(
        "Nearby tracts can be split between training and test folds. Published accuracy uses "
        "the same dates and folds used for model selection. The audit's held-out-date checks "
        "showed weaker accuracy. Prediction uncertainty, intervention cooling, and exposure or "
        "equity conclusions require additional evidence."
    )
    st.download_button(
        "Download this date's data (CSV)",
        rows[["unit_id", "date", PREDICTION, TEMPERATURE, ERROR, CITY_DELTA, HEAT_PERCENTILE,
              "hottest_fifth", "valid_fraction", *INDICES,
              *(f"{index}_percentile" for index in INDICES)]]
        .rename(columns={PREDICTION: "spatially_held_out_predicted_lst_celsius"})
        .to_csv(index=False),
        file_name=f"coolblocks_{date}.csv",
        mime="text/csv",
    )

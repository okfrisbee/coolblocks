"""UI integration checks use bundled outputs and simulated Leaflet events."""

from pathlib import Path

import folium
import geopandas as gpd
import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest
from streamlit_folium import generate_js_hash

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app" / "streamlit_app.py"


@pytest.fixture
def investigation_app(monkeypatch):
    observations = pd.read_parquet(ROOT / "results/predictions.parquet")
    units = gpd.read_file(ROOT / "data/processed/units.geojson").set_index("unit_id")
    captured, event = [], {}

    def render_map(base, **kwargs):
        assert kwargs["returned_objects"] == ["last_object_clicked", "last_object_clicked_count", "bounds"]
        base.get_root().render()
        captured.append((base, kwargs))

        def dispatch_event():
            st.session_state[kwargs["key"]] = dict(event)
            kwargs["on_change"]()

        # The test button invokes the same pre-rerun callback as the browser component.
        st.button("Simulate Leaflet update", key="simulate_map", on_click=dispatch_event)
        return dict(event)

    monkeypatch.setattr("streamlit_folium.st_folium", render_map)
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    assert_ok(app)
    return app, event, captured, observations, units


@pytest.fixture
def live_app(investigation_app):
    app = investigation_app[0]
    app.button(key="methods_toggle").click().run()
    app.button(key="open_pilot").click().run()
    app.button(key="methods_toggle").click().run()
    assert_ok(app)
    return investigation_app


def assert_ok(app):
    assert not app.exception, [str(error) for error in app.exception]


def map_event(app, event, geometry, count):
    point = geometry.representative_point()
    event.update(last_object_clicked={"lng": point.x, "lat": point.y}, last_object_clicked_count=count)
    app.button(key="simulate_map").click().run()
    assert_ok(app)


def properties(captured, unit):
    group = captured[-1][1]["feature_group_to_add"]
    overlay = next(child for child in group._children.values() if isinstance(child, folium.GeoJson))
    return next(feature["properties"] for feature in overlay.data["features"]
                if feature["properties"]["unit_id"] == unit)


def test_historical_map_profile_comparison_and_shortlist(investigation_app):
    app, event, captured, _, units = investigation_app
    assert app.selectbox(key="history_layer").value == "Historical relative heat"
    assert not any(item.key == "observation_date" for item in app.selectbox)
    assert not any(item.key == "mode_toggle" for item in app.button)
    assert app.subheader[0].value == "Historically hotter tracts"
    for layer in ("Recurring hotspots", "Tree canopy coverage", "Impervious surface coverage",
                  "Community vulnerability (SVI)"):
        app.selectbox(key="history_layer").set_value(layer).run()
        assert_ok(app)
    tract_a, tract_b = "06037570203", "06037544002"
    map_event(app, event, units.at[tract_a, "geometry"], 1)
    assert app.metric[0].label == "Average difference from city mean"
    assert app.selectbox(key="find_tract").value == tract_a
    assert any("Mapped tree canopy" in item.value for item in app.markdown)
    assert any("Seasonal summaries" in item.label for item in app.expander)
    app.button(key="compare_selected").click().run()
    app.selectbox(key="comparison_b").set_value(tract_b).run()
    assert_ok(app)
    assert any("shared observation dates" in item.value for item in app.caption)
    assert properties(captured, tract_a)["outline"] == "A"
    assert properties(captured, tract_b)["outline"] == "B"
    assert app.table[0].value.at["Relative surface heat", "A"].endswith("°C")
    app.button_group(key="planning_panel").set_value("Shortlist").run()
    assert_ok(app)
    assert app.selectbox(key="history_layer").value == "Screening score"
    assert any("Why this rank" == item.label for item in app.expander)
    assert any(item.label == "Download shortlist (CSV)" for item in app.get("download_button"))
    app.button(key="methods_toggle").click().run()
    app.button(key="open_pilot").click().run()
    assert app.selectbox(key="observation_date").value == "2023-08-29"
    assert app.selectbox(key="find_tract").value == tract_a
    app.button(key="mode_toggle").click().run()
    assert not any(item.key == "mode_toggle" for item in app.button)


def test_missing_outputs_explain_how_to_prepare_data(tmp_path):
    source = APP.read_text().replace(
        "ROOT = Path(__file__).resolve().parents[1]", f"ROOT = Path({str(tmp_path)!r})"
    )
    app = AppTest.from_string(source, default_timeout=30).run()
    assert_ok(app)
    assert "make data features train" in app.warning[0].value


def test_default_observed_workspace_and_stable_map_across_layers(live_app):
    app, _, captured, data, _ = live_app
    assert app.selectbox(key="map_view").value == "Observed surface temperature"
    assert app.selectbox(key="find_tract").value is None
    assert app.button_group(key="planning_panel").value == "Hotspots"
    unit = "06037570203"
    map_keys = set()
    for date in sorted(data.date.unique()):
        app.selectbox(key="observation_date").set_value(date).run()
        base, kwargs = captured[-1]
        map_keys.add(generate_js_hash(base.get_root().script.render(), kwargs["key"]))
        for view, legend in (
            ("Observed surface temperature", "Observed surface temperature (°C)"),
            ("Difference from city mean", "Difference from city mean (°C)"),
            ("Model · Predicted surface temperature", "Spatially held-out surface temperature (°C)"),
            ("Model · Prediction error", "Prediction minus observation (°C)"),
        ):
            app.selectbox(key="map_view").set_value(view).run()
            assert_ok(app)
            assert any(legend in element.value for element in app.get("html"))
            assert "predicted_lst_celsius" not in properties(captured, unit)
    assert len(map_keys) == 1
    assert all(kwargs["key"] == "heat_map" for _, kwargs in captured)


def test_map_rank_and_search_share_selection_and_comparison(live_app):
    app, event, captured, predictions, units = live_app
    rows = predictions.loc[predictions.date == app.selectbox(key="observation_date").value]
    tract_a, tract_b = "06037570203", "06037544002"
    map_event(app, event, units.at[tract_a, "geometry"], 1)
    assert app.selectbox(key="find_tract").value == tract_a
    assert app.button_group(key="planning_panel").value == "Tract"
    assert app.metric[0].value == "48.2 °C"
    assert any("+2.9 °C" in item.value for item in app.markdown)
    assert any("3 of 3" in item.value for item in app.caption)
    profile = app.table[0].value
    assert profile.loc["Built-up signal (NDBI)", "Citywide median"] == f"{rows.ndbi.median():.3f}"
    assert properties(captured, tract_a)["outline"] == "selected"
    app.selectbox(key="find_tract").set_value(tract_b).run()
    app.run()
    assert app.selectbox(key="find_tract").value == tract_b
    map_event(app, event, units.at[tract_a, "geometry"], 2)
    assert app.selectbox(key="find_tract").value == tract_a
    app.button_group(key="planning_panel").set_value("Hotspots").run()
    app.button(key=f"rank_{tract_a}").click().run()
    assert app.selectbox(key="find_tract").value == tract_a
    app.button(key="compare_selected").click().run()
    app.selectbox(key="comparison_b").set_value(tract_b).run()
    assert_ok(app)
    assert app.selectbox(key="comparison_a").value == tract_a
    assert app.table[0].value.at["Surface temperature (°C)", "A"] == "48.2"
    assert app.table[0].value.at["Surface temperature (°C)", "B"] == "46.5"
    assert "Citywide middle 50%" in app.table[1].value
    assert app.table[2].value.at["Predicted surface temperature", "A"].endswith("°C")
    assert properties(captured, tract_a)["outline"] == "A"
    assert properties(captured, tract_b)["outline"] == "B"


def test_observed_peer_fills_slot_b_and_handles_no_matches(live_app):
    app, _, captured, _, _ = live_app
    app.selectbox(key="find_tract").set_value("06037570203").run()
    app.button(key="compare_selected").click().run()
    app.radio(key="peer_comparison").set_value("Less mapped impervious cover").run()
    app.button(key="peer_06037570305").click().run()
    assert_ok(app)
    assert app.selectbox(key="comparison_a").value == "06037570203"
    assert app.selectbox(key="comparison_b").value == "06037570305"
    assert properties(captured, "06037570305")["outline"] == "B"
    app.selectbox(key="comparison_a").set_value("06037574800").run()
    app.radio(key="peer_comparison").set_value("More mapped canopy").run()
    assert any("No measured matches on this date" in item.value for item in app.caption)
    app.selectbox(key="comparison_a").set_value("06037577504").run()
    app.selectbox(key="observation_date").set_value("2023-07-12").run()
    assert any("Tract A needs a qualifying surface temperature" in item.value for item in app.caption)
    assert_ok(app)


def test_missing_date_preserves_selected_tract_and_comparison(live_app):
    app, _, captured, _, _ = live_app
    missing, available = "06037577504", "06037544002"
    app.selectbox(key="find_tract").set_value(missing).run()
    app.button(key="compare_selected").click().run()
    app.selectbox(key="comparison_b").set_value(available).run()
    app.selectbox(key="observation_date").set_value("2023-07-12").run()
    assert_ok(app)
    assert app.selectbox(key="comparison_a").value == missing
    assert app.selectbox(key="comparison_b").value == available
    assert app.table[0].value.at["Surface temperature (°C)", "A"] == "Unavailable"
    assert app.table[0].value.at["Surface temperature (°C)", "B"] == "49.6"
    assert properties(captured, missing)["outline"] == "A"
    app.button_group(key="planning_panel").set_value("Tract").run()
    assert app.selectbox(key="find_tract").value == missing
    assert "No qualifying observation" in app.info[0].value
    history = next(frame.value for frame in app.dataframe if "Hottest fifth" in frame.value)
    assert history.iloc[0]["Hottest fifth"] == "No qualifying observation"
    assert pd.isna(history.iloc[0]["Observed (°C)"])


def test_recurrence_distinguishes_zero_hot_dates_from_unavailable_daily_data(live_app):
    app, event, captured, _, units = live_app
    missing = "06037577504"
    app.selectbox(key="observation_date").set_value("2023-07-12").run()
    app.selectbox(key="map_view").set_value("Recurring hotspots").run()
    assert_ok(app)
    rec = properties(captured, missing)
    assert rec["value"] == "0 of 2 dates"
    assert rec["fill"] != "#a5afaa"
    map_event(app, event, units.at[missing, "geometry"], 1)
    assert app.selectbox(key="find_tract").value == missing
    assert "No qualifying observation" in app.info[0].value
    app.selectbox(key="observation_date").set_value("2023-08-29").run()
    assert app.metric[0].value == "35.6 °C"


def test_methods_and_environment_chart_preserve_selection(live_app):
    app, _, _, _, _ = live_app
    app.selectbox(key="find_tract").set_value("06037570203").run()
    app.selectbox(key="observation_date").set_value("2023-08-05").run()
    app.selectbox(key="environment_index").set_value("ndwi").run()
    assert_ok(app)
    chart = app.get("vega_lite_chart")[0]
    assert '"field": "ndwi"' in chart.proto.spec
    assert any("on NDWI" in element.value and "28 tracts per group" in element.value
               for element in app.markdown)
    app.button(key="methods_toggle").click().run()
    assert app.subheader[0].value == "Data & methods"
    assert len(app.get("download_button")) == 1
    assert "MAE (°C)" in app.dataframe[0].value
    app.button(key="methods_toggle").click().run()
    assert app.selectbox(key="find_tract").value == "06037570203"
    assert app.button_group(key="planning_panel").value == "Tract"


def test_screening_links_list_map_weights_and_exclusions(live_app):
    app, _, captured, _, _ = live_app
    app.selectbox(key="observation_date").set_value("2023-07-12").run()
    app.button_group(key="planning_panel").set_value("Shortlist").run()
    assert_ok(app)
    assert app.selectbox(key="map_view").value == "Screening score"
    assert properties(captured, "06037577504")["value"] == "Unranked"
    assert any("110 ranked · 4 unranked" in item.value for item in app.caption)
    assert len(app.get("download_button")) == 1
    app.slider(key="setting_heat_weight").set_value(100).run()
    app.slider(key="setting_current_heat_share").set_value(0).run()
    assert_ok(app)
    assert any("114 ranked · 0 unranked" in item.value for item in app.caption)
    result = next(item.key for item in app.button if str(item.key).startswith("screen_"))
    app.button(key=result).click().run()
    unit = result.removeprefix("screen_")
    assert app.selectbox(key="find_tract").value == unit
    assert properties(captured, unit)["outline"] == "selected"
    assert app.table[0].value.Criterion.tolist() == [
        "Observed heat", "Hotspot recurrence", "Vegetation deficit (low NDVI)"
    ]


def test_tract_profile_reports_supplemental_context_without_changing_pilot_dates(live_app):
    app, _, _, _, _ = live_app
    app.selectbox(key="find_tract").set_value("06037570203").run()
    assert_ok(app)
    assert any("Mapped tree canopy" in item.value for item in app.markdown)
    assert any("Long Beach Airport air temperature" in item.value for item in app.caption)
    assert any("Hottest fifth on **3 of 3** available dates" in item.value for item in app.caption)
    assert app.selectbox(key="observation_date").options == ["Jul 12, 2023", "Aug 05, 2023", "Aug 29, 2023"]
    assert any("Additional 2022 and 2024 overpasses" in item.value for item in app.markdown)

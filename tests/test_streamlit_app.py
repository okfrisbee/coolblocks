"""UI integration checks use the bundled real outputs and simulated map click events."""

from pathlib import Path

import folium
import geopandas as gpd
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app" / "streamlit_app.py"


@pytest.fixture
def live_app(monkeypatch):
    paths = [
        ROOT / "data/processed/units.geojson",
        ROOT / "results/predictions.parquet",
        ROOT / "results/run_metadata.json",
    ]
    assert all(path.exists() for path in paths), "Bundled demo outputs are missing"
    captured, event = [], {}

    def render_map(map_view, **kwargs):
        assert kwargs["returned_objects"] == ["last_object_clicked", "last_object_clicked_count"]
        # Render real Folium HTML, while simulating only the browser's click response.
        map_view.get_root().render()
        captured.append(map_view)
        return dict(event)

    monkeypatch.setattr("streamlit_folium.st_folium", render_map)
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    assert not app.exception
    return app, event, captured, pd.read_parquet(paths[1]), gpd.read_file(paths[0])


def assert_ok(app):
    assert not app.exception, [str(error) for error in app.exception]


def test_missing_outputs_explain_how_to_prepare_data(tmp_path):
    source = APP.read_text().replace(
        "ROOT = Path(__file__).resolve().parents[1]", f"ROOT = Path({str(tmp_path)!r})"
    )
    app = AppTest.from_string(source, default_timeout=30).run()
    assert_ok(app)
    assert "make data features train" in app.warning[0].value


def test_default_observed_view_and_consistent_scales(live_app):
    app, _, maps, predictions, _ = live_app
    assert app.radio(key="map_view").value == "Observed temperature"
    assert app.selectbox(key="selected_tract").value is None
    assert all(not section.proto.expanded for section in app.expander)
    temperature_scale = None
    for date in sorted(predictions.date.unique()):
        app.selectbox(key="observation_date").set_value(date).run()
        for view in ("Predicted temperature", "Observed temperature", "Prediction error",
                     "Relative to city mean"):
            app.radio(key="map_view").set_value(view).run()
            assert_ok(app)
            layer = next(
                child
                for child in maps[-1]._children.values()
                if isinstance(child, folium.Choropleth)
            )
            scale = layer.color_scale
            if view == "Prediction error":
                assert scale.vmin == pytest.approx(-scale.vmax)
                assert scale.colors[0][2] > scale.colors[0][0]  # negative: blue
                assert scale.colors[-1][0] > scale.colors[-1][2]  # positive: red
            elif view == "Relative to city mean":
                assert scale.vmin == pytest.approx(-scale.vmax)
            else:
                if temperature_scale is None:
                    temperature_scale = scale.index
                assert scale.index == temperature_scale
            for feature in layer.geojson.data["features"]:
                properties = feature["properties"]
                assert "predicted_lst_celsius" not in properties  # fitted predictions stay hidden
                assert "prediction_error_celsius" in properties
            assert maps[-1].options["max_bounds_viscosity"] == 1.0
            assert "background: white" in maps[-1].get_root().header.render()


def test_click_inspection_comparison_and_repeated_clicks(live_app):
    app, event, _, predictions, units = live_app
    date = app.selectbox(key="observation_date").value
    rows = predictions.loc[predictions.date == date].set_index("unit_id")
    tract_a, tract_b = rows.index[:2]
    point = units.set_index("unit_id").loc[tract_a].geometry.representative_point()
    event.update(last_object_clicked={"lng": point.x, "lat": point.y}, last_object_clicked_count=1)
    app.run()
    assert_ok(app)
    assert app.selectbox(key="selected_tract").value == tract_a
    a = rows.loc[tract_a]
    expected_error = a.oof_predicted_lst_celsius - a.observed_lst_celsius
    metrics = {metric.label: metric.value for metric in app.metric}
    assert metrics["Observed surface temperature"] == f"{a.observed_lst_celsius:.1f} °C"
    city_mean = rows.observed_lst_celsius.mean()
    assert metrics["Relative to citywide mean"] == f"{a.observed_lst_celsius - city_mean:+.1f} °C"
    assert metrics["Predicted surface temperature"] == f"{a.oof_predicted_lst_celsius:.1f} °C"
    assert metrics["Prediction error"] == f"{expected_error:+.1f} °C"
    profile = app.table[0].value
    assert profile.loc["Vegetation signal (NDVI)"].iloc[0].startswith(f"{a.ndvi:.3f} · percentile")
    assert profile.loc["Built-up signal (NDBI)", "Citywide median"] == f"{rows.ndbi.median():.3f}"
    # A stale browser event must not override the accessible dropdown selection.
    app.selectbox(key="selected_tract").set_value(tract_b).run()
    assert app.selectbox(key="selected_tract").value == tract_b
    # Clicking the exact same map point again should select it again.
    event["last_object_clicked_count"] = 2
    app.run()
    assert app.selectbox(key="selected_tract").value == tract_a
    app.button(key="compare_selected").click().run()
    assert app.selectbox(key="comparison_a").value == tract_a
    app.selectbox(key="comparison_b").set_value(tract_b).run()
    assert_ok(app)
    observed = app.table[1].value
    assert observed.loc["Observed surface temperature"].iloc[0] == f"{a.observed_lst_celsius:.1f} °C"
    assert observed.loc["Valid pixel coverage"].iloc[0] == f"{a.valid_fraction:.1%}"
    assert "Citywide middle 50%" in app.table[2].value
    model = app.table[3].value
    assert model.loc["Predicted surface temperature"].iloc[0] == (
        f"{a.oof_predicted_lst_celsius:.1f} °C"
    )
    assert model.loc["Prediction error"].iloc[0] == f"{expected_error:+.1f} °C"
    # Selecting B as A clears B rather than comparing a tract with itself.
    app.selectbox(key="comparison_a").set_value(tract_b).run()
    assert_ok(app)
    assert app.selectbox(key="comparison_b").value is None


def test_date_change_clears_tracts_without_observations(live_app):
    app, event, _, predictions, _ = live_app
    dates = sorted(predictions.date.unique())
    latest = set(predictions.loc[predictions.date == dates[-1], "unit_id"])
    earlier = set(predictions.loc[predictions.date == dates[0], "unit_id"])
    missing = latest - earlier
    if not missing:
        pytest.skip("Dataset has no missing-date tract to exercise this case")
    tract = min(missing)
    app.selectbox(key="selected_tract").set_value(tract).run()
    app.button(key="compare_selected").click().run()
    event.clear()
    app.selectbox(key="observation_date").set_value(dates[0]).run()
    assert_ok(app)
    assert app.selectbox(key="selected_tract").value is None
    assert app.selectbox(key="comparison_a").value is None
    assert not app.metric


def test_recurrence_map_can_select_tract_without_current_observation(live_app):
    app, event, maps, predictions, units = live_app
    missing = "06037577504"
    app.selectbox(key="observation_date").set_value("2023-07-12").run()
    app.radio(key="map_view").set_value("Recurring hotspots").run()
    assert_ok(app)
    rankings = next(
        frame.value for frame in app.dataframe if "Dates in hottest fifth" in frame.value
    )
    assert (rankings["Dates in hottest fifth"] == 3).sum() == 10
    assert (rankings["Available observations"] == 2).sum() == 4
    layer = next(child for child in maps[-1]._children.values() if isinstance(child, folium.Choropleth))
    missing_feature = next(
        feature for feature in layer.geojson.data["features"]
        if feature["properties"]["unit_id"] == missing
    )
    assert missing_feature["properties"]["observed_lst_celsius"] == "Unavailable"
    assert missing_feature["properties"]["dates_observed"] == "2"
    point = units.set_index("unit_id").loc[missing].geometry.representative_point()
    event.update(last_object_clicked={"lng": point.x, "lat": point.y}, last_object_clicked_count=1)
    app.run()
    assert_ok(app)
    assert app.selectbox(key="selected_tract").value == missing
    assert "No qualifying observation" in app.info[0].value
    assert units.set_index("unit_id").at[missing, "name"] not in (
        app.selectbox(key="comparison_a").options
    )
    history = next(frame.value for frame in app.dataframe if "Hottest fifth" in frame.value)
    assert history.iloc[0]["Hottest fifth"] == "No qualifying observation"
    assert pd.isna(history.iloc[0]["Observed (°C)"])
    date = predictions.date.max()
    app.selectbox(key="observation_date").set_value(date).run()
    assert_ok(app)
    assert app.selectbox(key="selected_tract").value == missing
    assert any(metric.label == "Observed surface temperature" for metric in app.metric)


def test_environment_chart_follows_the_date_and_indicator(live_app):
    app, _, _, _, _ = live_app
    app.selectbox(key="observation_date").set_value("2023-08-05").run()
    app.selectbox(key="environment_index").set_value("ndwi").run()
    assert_ok(app)
    chart = app.get("vega_lite_chart")[0]
    assert '"field": "ndwi"' in chart.proto.spec
    assert any("on NDWI" in element.value and "28 tracts per group" in element.value
               for element in app.markdown)

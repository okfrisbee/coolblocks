"""Presentation-only map layers and theme-matched legend colors."""

import json
from functools import lru_cache
from pathlib import Path

import folium
from branca.element import MacroElement, Template

BASEMAP = Path(__file__).resolve().parents[2] / "data/cartography/long-beach.json"
RAMPS = {
    "relative": (
        "#407f9a #9cc7d6 #f0f1e7 #e9a874 #ab5039",
        "#75a8c0 #507782 #4a534b #a66146 #e59171",
    ),
    "heat": (
        "#fbefd3 #f6d49d #e9a365 #c86d43 #953b2c",
        "#544b3a #806242 #aa754b #d18957 #efad87",
    ),
    "recurrence": (
        "#f4efe5 #efcfb3 #dfa07c #c16a50 #963f32",
        "#48443d #715345 #a76951 #d08a6e #efa38c",
    ),
    "count": (
        "#e7eeea #add3be #619e85 #286951",
        "#3e514a #507d69 #73ac91 #a0d5b6",
    ),
    "canopy": (
        "#ebf1e7 #c9debd #9ac092 #65996a #346444",
        "#3a4b40 #4d6c53 #648b66 #83af80 #b0d5a5",
    ),
    "impervious": (
        "#eee9e2 #dbcec2 #bda391 #9d7661 #724f3f",
        "#493f3a #6c5449 #957360 #b99780 #dcb9a1",
    ),
    "vulnerability": (
        "#f0eaf2 #dcd0e4 #c1aad0 #a579ad #794c84",
        "#45394a #644a6a #8a6190 #ae81b1 #d4a6d5",
    ),
    "score": (
        "#eeeaf6 #d1c7e6 #a991ca #8165af #563d83",
        "#443953 #605075 #7f689f #a388c9 #c7abed",
    ),
}
NO_DATA = "var(--cb-unavailable)"


def palette(name):
    return [f"var(--cb-{name}-{index})" for index, _ in enumerate(RAMPS[name][0].split())]


def ramp_styles():
    tokens = [
        f"--cb-{name}-{index}:light-dark({light},{dark});"
        for name, shades in RAMPS.items()
        for index, (light, dark) in enumerate(zip(*(shade.split() for shade in shades), strict=True))
    ]
    return "<style>:root{--cb-unavailable:light-dark(#bcc4c2,#687370);" + "".join(tokens) + "}</style>"


@lru_cache
def basemap_geometry():
    return json.loads(BASEMAP.read_text())


def add_basemap(chart, styles):
    geography = basemap_geometry()
    chart.get_root().header.add_child(folium.Element(ramp_styles() + f"<style>{styles}</style>"))
    for pane, depth, interactive in [
        ("cb-water", 210, False), ("cb-roads", 250, False), ("cb-mask", 300, False),
        ("cb-tracts", 400, True), ("cb-shore", 410, False), ("cb-city", 420, False),
        ("cb-labels", 450, False), ("cb-selection", 520, False),
    ]:
        folium.map.CustomPane(pane, z_index=depth, pointer_events=interactive).add_to(chart)

    layers = [
        ("cb-water", "water", "cb-water", 0, 1),
        ("cb-roads", "roads", "cb-road", 1.25, 0),
        ("cb-mask", "outside", "cb-mask", 0, 1),
        ("cb-shore", "water", "cb-shore", 0, 1),
        ("cb-city", "city", "cb-city", 1.45, 0),
    ]
    for pane, key, class_name, weight, fill in layers:
        data = geography[key]
        if key == "water" and pane == "cb-shore":
            # Use the already clipped municipal water overlay, keeping it off surrounding land.
            data = geography["city_water"]
        folium.GeoJson(
            {"type": "Feature", "properties": {"layer": class_name}, "geometry": data},
            pane=pane, interactive=False,
            style_function=lambda _, cls=class_name, w=weight, f=fill: {
                "className": cls, "weight": w, "stroke": bool(w), "fill": bool(f), "fillOpacity": f,
            },
        ).add_to(chart)

    for name, lat, lon in [*geography["labels"], ["Pacific Ocean", 33.729, -118.166]]:
        if name == "Long Beach":
            lat, lon = 33.787, -118.189
        size = [98, 20]
        kind = {"Long Beach": "cb-place-title", "Pacific Ocean": "cb-water-label"}.get(
            name, "cb-place"
        )
        folium.Marker(
            [lat, lon], pane="cb-labels", interactive=False, keyboard=False,
            icon=folium.DivIcon(html=name, class_name=kind, icon_size=size, icon_anchor=[49, 10]),
        ).add_to(chart)

    bridge = MacroElement()
    bridge._template = Template(r"""
    {% macro script(this, kwargs) %}
    {
      const map = {{this._parent.get_name()}};
      map.attributionControl.addAttribution(
        '<a href="https://www.census.gov/programs-surveys/geography.html">U.S. Census Bureau</a>'
      );
      const syncAppearance = () => {
        const color = getComputedStyle(document.body).backgroundColor;
        const rgb = color.match(/\d+(?:\.\d+)?/g);
        const dark = rgb && rgb.length >= 3 && Number(rgb[0])*0.2126 +
          Number(rgb[1])*0.7152 + Number(rgb[2])*0.0722 < 128;
        document.documentElement.style.colorScheme = dark ? "dark" : "light";
      };
      new MutationObserver(syncAppearance).observe(document.head, {
        childList: true, subtree: true, characterData: true
      });
      syncAppearance();
    }
    {% endmacro %}
    """)
    bridge.add_to(chart)

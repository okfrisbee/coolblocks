import json

import pandas as pd
import pytest

from coolblocks.data.download import sha256
from coolblocks.environmental import TEMPERATURE
from coolblocks.evaluation.environment_models import (
    INPUTS,
    expected_hot_hits,
    load_evaluation,
    split_protocols,
)

OUTPUT = INPUTS["pilot"].parent / "environment-ml"


def test_environment_evaluation_holdouts_are_complete_and_disjoint():
    data = load_evaluation()
    assert len(data) == 1008
    assert data.date.nunique() == 9
    assert set(data.year) == {2022, 2023, 2024}
    predicted = {"area": [], "year": [], "joint": []}
    for protocol, _, train, test in split_protocols(data):
        assert set(train.index).isdisjoint(test.index)
        if protocol in ("area", "joint"):
            assert set(train.unit_id).isdisjoint(test.unit_id)
            assert set(train.band).isdisjoint(test.band)
        if protocol in ("year", "joint"):
            assert set(train.year).isdisjoint(test.year)
        predicted[protocol].extend(test.index)
    for rows in predicted.values():
        assert sorted(rows) == list(data.index)


def test_reported_model_metrics_are_tied_to_the_bundled_inputs():
    run = json.loads((OUTPUT / "run.json").read_text())
    assert run["inputs"] == {str(path): sha256(path) for path in INPUTS.values()}
    assert run["outputs"] == {name: sha256(OUTPUT / name) for name in run["outputs"]}
    scores = pd.read_csv(OUTPUT / "scores.csv")
    assert scores.n.eq(1008).all()
    assert scores.hot_tracts_captured.le(scores.shortlist_capacity).all()
    assert scores.loc[scores.model.str.endswith("_rule"), "mae"].isna().all()
    assert scores.loc[scores.protocol.eq("joint") & scores.model.eq("physical_weather_linear"), "mae"].notna().all()


def test_score_ties_do_not_get_geoid_prediction_credit():
    rows = pd.DataFrame({
        "unit_id": list("abcd"), TEMPERATURE: [50, 49, 40, 30], "estimate": [1, 1, 1, 1],
    })
    assert expected_hot_hits(rows, 2) == pytest.approx(1)
    rows["estimate"] = [4, 2, 2, 0]
    assert expected_hot_hits(rows, 2) == pytest.approx(1.5)

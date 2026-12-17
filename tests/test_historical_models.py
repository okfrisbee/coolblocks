import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from coolblocks.data.download import sha256
from coolblocks.environmental import TEMPERATURE
from coolblocks.evaluation import historical_models as models

OUTPUT = Path("results/historical-ml")


def test_historical_model_splits_are_disjoint_and_score_all_eligible_rows():
    data, missing = models.load_history_data()
    assert len(data) == 5494 and data.date.nunique() == 50
    assert missing == ["2025-09-03"]
    predicted = {"area": [], "year": [], "joint": []}
    for protocol, split, train, test in models.split_protocols(data):
        assert set(train.index).isdisjoint(test.index)
        if protocol in ("area", "joint"):
            assert set(train.unit_id).isdisjoint(test.unit_id)
        if protocol in ("year", "joint"):
            assert set(train.date).isdisjoint(test.date)
        if split == "2026":
            assert train.year.max() == 2025 and test.year.min() == 2026
        predicted[protocol].extend(test.index)
    for eligible in predicted.values():
        assert sorted(eligible) == list(data.index)


def test_fold_predictions_never_use_held_out_temperature_labels(monkeypatch):
    data, _ = models.load_history_data()
    train, test = data[data.year.ne(2026)], data[data.year.eq(2026)]
    monkeypatch.setattr(models, "MODELS", {
        key: value for key, value in models.MODELS.items() if value[0] == "linear"
    })
    first = models.fit_fold("year", train, test, jobs=1)
    altered = models.fit_fold("year", train, test.assign(**{TEMPERATURE: test[TEMPERATURE] + 100}), jobs=1)
    for name, (kind, predictions) in first.items():
        assert kind == altered[name][0]
        np.testing.assert_array_equal(predictions, altered[name][1])


def test_released_results_match_inputs_and_rank_strongest_product_baseline():
    manifest = json.loads((OUTPUT / "run.json").read_text())
    assert manifest["inputs"] == {str(path): sha256(path) for path in models.INPUTS.values()}
    assert manifest["outputs"] == {name: sha256(OUTPUT / name) for name in manifest["outputs"]}
    scores = pd.read_csv(OUTPUT / "scores.csv").set_index(["protocol", "model"])
    assert scores.loc[("joint", "physical_weather_linear"), "mae"] < scores.loc[("joint", "spectral_linear"), "mae"]
    forward = scores.loc["forward_2026"]
    assert forward.at["past_hot_frequency_rule", "capture_pct"] > forward.at["combined_forest", "capture_pct"]


def test_seasonal_centering_does_not_give_constant_scores_artificial_ranks():
    rows = pd.DataFrame([
        {"date": f"2026-07-{day:02}", "unit_id": str(tract), TEMPERATURE: 30 + tract,
         "estimate": .1 * day, "protocol": "year", "model": "airport", "year": 2026,
         "predicts_celsius": True}
        for day in range(1, 6) for tract in range(10) if tract != day
    ])
    result = models.seasonal_ranking(rows).iloc[0]
    assert result.hits == pytest.approx(2 * 2 / 10)
    assert pd.isna(result.spearman)

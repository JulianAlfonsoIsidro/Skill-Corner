import json

import numpy as np
import pytest

from src import explain, model
from src.features import FEATURE_NAMES
from tests.test_model import _synthetic


@pytest.fixture(scope="module")
def fitted():
    t = _synthetic()
    return model.fit_final(t), t


def test_shap_additivity_and_summary(fitted):
    m, t = fitted
    s = explain.shap_summary(m, t)
    sv = s["_values"]
    assert sv.shape == (len(t), len(FEATURE_NAMES))
    # SHAP values plus base value reconstruct the model prediction
    np.testing.assert_allclose(sv.sum(axis=1) + s["expected_value"], model.predict(m, t),
                               atol=1e-6)
    assert set(s["mean_abs_shap"]) == set(FEATURE_NAMES)
    # the only informative synthetic feature should rank first
    assert s["ranking"][0] == FEATURE_NAMES[0]


def test_save_shap_outputs_writes_json_and_png(fitted, tmp_path):
    m, t = fitted
    explain.save_shap_outputs(m, t, tmp_path)
    data = json.loads((tmp_path / explain.SHAP_JSON).read_text())
    assert set(data["mean_abs_shap"]) == set(FEATURE_NAMES)
    assert all(v >= 0 for v in data["mean_abs_shap"].values())
    png = (tmp_path / explain.SHAP_PNG).read_bytes()
    assert png[:8] == b"\x89PNG\r\n\x1a\n"


def test_save_and_load_roundtrip(fitted, tmp_path):
    m, t = fitted
    explain.save_model(m, tmp_path, n_train=len(t), metrics={"mae": 1.0, "rmse": 2.0,
                                                             "r2": 0.5, "folds": 5})
    loaded, meta = explain.load_model(tmp_path)
    assert meta["features"] == FEATURE_NAMES
    assert meta["model_version"] == explain.MODEL_VERSION
    assert meta["n_train"] == len(t) and meta["cv_metrics"]["folds"] == 5
    assert np.array_equal(model.predict(loaded, t), model.predict(m, t))


def test_load_model_missing_or_stale(fitted, tmp_path):
    with pytest.raises(FileNotFoundError):
        explain.load_model(tmp_path)
    m, _ = fitted
    explain.save_model(m, tmp_path)
    meta = json.loads((tmp_path / explain.FEATURES_FILE).read_text())
    meta["features"] = meta["features"][:-1]
    (tmp_path / explain.FEATURES_FILE).write_text(json.dumps(meta))
    with pytest.raises(ValueError):
        explain.load_model(tmp_path)

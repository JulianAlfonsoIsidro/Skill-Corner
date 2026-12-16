"""SHAP summary and model persistence (R4.4, R4.5).

- `shap_summary`: TreeExplainer on the fitted model -> mean |SHAP| per feature.
- `save_shap_outputs`: writes models/shap_summary.json and models/shap_summary.png.
- `save_model` / `load_model`: models/quality_model.joblib plus models/features.json
  (feature list, model version, library versions, training size, optional CV metrics).

Run `python -m src.explain` to train on the real training table and write all artifacts.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import shap  # noqa: E402
import sklearn  # noqa: E402

from . import config  # noqa: E402
from .features import FEATURE_NAMES  # noqa: E402
from .model import TARGET, _X  # noqa: E402

log = logging.getLogger(__name__)

MODEL_VERSION = "1.0.0"
MODEL_FILE = "quality_model.joblib"
FEATURES_FILE = "features.json"
SHAP_JSON = "shap_summary.json"
SHAP_PNG = "shap_summary.png"


def shap_summary(model, table: pd.DataFrame) -> dict:
    """Mean |SHAP| per feature, plus the explainer's expected value.

    Keys starting with "_" hold the raw SHAP matrix and X; they are not written to JSON.
    """
    explainer = shap.TreeExplainer(model)
    X = _X(table)
    sv = np.asarray(explainer.shap_values(X))
    mean_abs = np.abs(sv).mean(axis=0)
    order = np.argsort(-mean_abs, kind="stable")
    return {
        "n_rows": int(len(X)),
        "expected_value": float(np.ravel(explainer.expected_value)[0]),
        "mean_abs_shap": {FEATURE_NAMES[i]: float(mean_abs[i]) for i in range(len(FEATURE_NAMES))},
        "ranking": [FEATURE_NAMES[i] for i in order],
        "_values": sv,  # stripped before writing
        "_X": X,
    }


def save_shap_outputs(model, table: pd.DataFrame, out_dir: Path | str = config.MODELS) -> dict:
    """Write shap_summary.json and shap_summary.png to out_dir; return the JSON payload."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    s = shap_summary(model, table)
    sv, X = s.pop("_values"), s.pop("_X")
    (out_dir / SHAP_JSON).write_text(json.dumps(s, indent=2), encoding="utf-8")

    shap.summary_plot(sv, X, feature_names=FEATURE_NAMES, show=False)
    fig = plt.gcf()
    fig.tight_layout()
    fig.savefig(out_dir / SHAP_PNG, dpi=120)
    plt.close(fig)
    return s


def save_model(model, out_dir: Path | str = config.MODELS, n_train: int | None = None,
               metrics: dict | None = None) -> Path:
    """Persist model + features.json (feature list and version). Returns the model path."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / MODEL_FILE
    joblib.dump(model, path)
    meta = {
        "model_version": MODEL_VERSION,
        "model_class": type(model).__name__,
        "target": TARGET,
        "features": list(FEATURE_NAMES),
        "seed": config.SEED,
        "n_train": n_train,
        "sklearn_version": sklearn.__version__,
        "shap_version": shap.__version__,
    }
    if metrics is not None:
        meta["cv_metrics"] = {k: metrics[k] for k in ("mae", "rmse", "r2", "folds") if k in metrics}
        if "uncertainty" in metrics:
            meta["cv_metrics"]["uncertainty"] = metrics["uncertainty"]
    (out_dir / FEATURES_FILE).write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return path


def load_model(model_dir: Path | str = config.MODELS):
    """Load (model, meta). Fails clearly if missing or if the feature list has changed."""
    model_dir = Path(model_dir)
    mpath, fpath = model_dir / MODEL_FILE, model_dir / FEATURES_FILE
    if not mpath.exists() or not fpath.exists():
        raise FileNotFoundError(
            f"saved model not found in {model_dir} (need {MODEL_FILE} and {FEATURES_FILE}); "
            "run `python -m src.explain` first")
    meta = json.loads(fpath.read_text(encoding="utf-8"))
    if meta.get("features") != list(FEATURE_NAMES):
        raise ValueError(f"saved feature list {meta.get('features')} does not match "
                         f"current FEATURE_NAMES {FEATURE_NAMES}; retrain the model")
    return joblib.load(mpath), meta


def build_artifacts(table: pd.DataFrame | None = None, out_dir: Path | str = config.MODELS,
                    seed: int = config.SEED) -> dict:
    """Train (CV + final fit), then write model, features.json and SHAP outputs."""
    from .model import train
    if table is None:
        from .training_table import build_training_table
        table, _ = build_training_table()
    final, _, metrics = train(table, seed=seed)
    save_model(final, out_dir, n_train=len(table), metrics=metrics)
    summary = save_shap_outputs(final, table, out_dir)
    return {"metrics": metrics, "shap": summary}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    res = build_artifacts()
    print({k: v for k, v in res["metrics"].items() if k != "per_fold"})
    print(json.dumps(res["shap"]["mean_abs_shap"], indent=2))

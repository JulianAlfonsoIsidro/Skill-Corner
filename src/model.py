"""Shot-quality model (R4.1, R4.2, R4.6).

HistGradientBoostingRegressor on the shooter features at release -> shotQuality.
Validation is GroupKFold by game_id; out-of-fold predictions are kept per shot_id so
regret on training shots never uses a model that saw that shot's game.
"""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupKFold

from . import config
from .features import FEATURE_NAMES

log = logging.getLogger(__name__)

N_FOLDS = 5
TARGET = "shotQuality"


def make_model(seed: int = config.SEED) -> HistGradientBoostingRegressor:
    return HistGradientBoostingRegressor(random_state=seed)


def _X(df: pd.DataFrame) -> np.ndarray:
    return df[FEATURE_NAMES].astype(float).to_numpy()


def _metrics(y: np.ndarray, p: np.ndarray) -> dict:
    return {"mae": float(mean_absolute_error(y, p)),
            "rmse": float(np.sqrt(mean_squared_error(y, p))),
            "r2": float(r2_score(y, p))}


def cross_validate(table: pd.DataFrame, n_folds: int = N_FOLDS, seed: int = config.SEED
                   ) -> tuple[pd.DataFrame, dict]:
    """GroupKFold by game_id.

    Returns (oof, metrics). oof has columns shot_id, game_id, fold, oof_pred (one row per
    input row). metrics has pooled held-out mae/rmse/r2, per-fold lists, and `folds`.
    """
    oof, metrics, _ = cross_validate_with_models(table, n_folds, seed)
    return oof, metrics


def cross_validate_with_models(table: pd.DataFrame, n_folds: int = N_FOLDS,
                               seed: int = config.SEED
                               ) -> tuple[pd.DataFrame, dict, dict]:
    """Like cross_validate, also returning {game_id: fold model that did not see that game}.

    Used by regret scoring so teammates in a training game are scored by the same
    held-out model as the shooter's OOF prediction (R4.6).
    """
    n_groups = table["game_id"].nunique()
    if n_groups < n_folds:
        raise ValueError(f"need at least {n_folds} games for {n_folds}-fold CV, got {n_groups}")
    X, y = _X(table), table[TARGET].to_numpy(dtype=float)
    groups = table["game_id"].to_numpy()
    pred = np.full(len(table), np.nan)
    fold_of = np.full(len(table), -1)
    per_fold = []
    game_models: dict = {}
    for k, (tr, te) in enumerate(GroupKFold(n_splits=n_folds).split(X, y, groups)):
        m = make_model(seed).fit(X[tr], y[tr])
        for g in np.unique(groups[te]):
            game_models[g] = m
        pred[te] = m.predict(X[te])
        fold_of[te] = k
        per_fold.append(_metrics(y[te], pred[te]))
    assert not np.isnan(pred).any()
    oof = pd.DataFrame({"shot_id": table["shot_id"].to_numpy(),
                        "game_id": groups, "fold": fold_of, "target": y,
                        "oof_pred": pred, "oof_error": y - pred})
    metrics = _metrics(y, pred)
    metrics["folds"] = n_folds
    metrics["per_fold"] = per_fold
    log.info("CV: MAE=%.4f RMSE=%.4f R2=%.4f", metrics["mae"], metrics["rmse"], metrics["r2"])
    return oof, metrics, game_models


def fit_final(table: pd.DataFrame, seed: int = config.SEED) -> HistGradientBoostingRegressor:
    """Fit on all rows."""
    return make_model(seed).fit(_X(table), table[TARGET].to_numpy(dtype=float))


def predict(model: HistGradientBoostingRegressor, rows: pd.DataFrame | list[dict]) -> np.ndarray:
    """Predict quality for arbitrary feature rows (DataFrame or list of dicts)."""
    if not isinstance(rows, pd.DataFrame):
        rows = pd.DataFrame(rows)
    missing = [c for c in FEATURE_NAMES if c not in rows.columns]
    if missing:
        raise KeyError(f"missing feature columns: {missing}")
    return model.predict(_X(rows))


def train(table: pd.DataFrame | None = None, seed: int = config.SEED):
    """Return (final_model, oof DataFrame, metrics)."""
    if table is None:
        from .training_table import build_training_table
        table, _ = build_training_table()
    oof, metrics = cross_validate(table, seed=seed)
    return fit_final(table, seed), oof, metrics


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    _, oof_df, m = train()
    print({k: v for k, v in m.items() if k != "per_fold"})
    print(oof_df.head())

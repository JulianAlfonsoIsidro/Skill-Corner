"""Held-out validation and the low-confidence flag (R4.3).

Rule (see `decide_low_confidence`):
  The regret metric compares predicted quality between teammates in the same shot. A
  difference of two independent predictions has error about sqrt(2) * RMSE. If that noise
  is not clearly smaller than the typical gap between teammates' predicted qualities,
  model error can produce or hide regret, so results are flagged low-confidence.

  low_confidence = (sqrt(2) * RMSE > LOW_CONF_NOISE_RATIO * typical_teammate_gap)
                   OR (R2 < LOW_CONF_MIN_R2)

`typical_teammate_gap` is the median over shots of the median pairwise absolute difference
between the 5 offensive players' predicted qualities at release.

Run `python -m src.validation` to compute everything from the real data and print a JSON
report (used to write models/VALIDATION.md).
"""
from __future__ import annotations

import itertools
import json
import logging
import math

import numpy as np

from . import config

log = logging.getLogger(__name__)


def typical_teammate_gap(per_shot_predictions) -> float:
    """Median over shots of the median pairwise |difference| of predicted qualities.

    per_shot_predictions: iterable of sequences (one per shot) of predicted quality for
    the offensive players. Shots with fewer than 2 values are ignored.
    """
    gaps = []
    for preds in per_shot_predictions:
        p = [float(v) for v in preds]
        if len(p) < 2:
            continue
        gaps.append(float(np.median([abs(a - b) for a, b in itertools.combinations(p, 2)])))
    if not gaps:
        raise ValueError("no shot has at least 2 predictions; cannot compute teammate gap")
    return float(np.median(gaps))


def decide_low_confidence(rmse: float, r2: float, teammate_gap: float,
                          noise_ratio: float = config.LOW_CONF_NOISE_RATIO,
                          min_r2: float = config.LOW_CONF_MIN_R2) -> dict:
    """Apply the documented rule. Returns the flag plus the numbers behind it."""
    if teammate_gap <= 0 or not math.isfinite(teammate_gap):
        # No measurable spread between teammates: cannot be resolved.
        noise = math.sqrt(2.0) * rmse
        return {"low_confidence": True, "reasons": ["teammate gap is zero or undefined"],
                "diff_noise": noise, "teammate_gap": teammate_gap,
                "noise_to_gap": math.inf, "noise_ratio_limit": noise_ratio,
                "min_r2": min_r2, "rmse": rmse, "r2": r2}
    noise = math.sqrt(2.0) * rmse
    ratio = noise / teammate_gap
    reasons = []
    if ratio > noise_ratio:
        reasons.append(f"difference noise {noise:.2f} (sqrt2*RMSE) exceeds "
                       f"{noise_ratio:g} x typical teammate gap {teammate_gap:.2f} "
                       f"(ratio {ratio:.2f})")
    if r2 < min_r2:
        reasons.append(f"R2 {r2:.3f} is below {min_r2:g}")
    return {"low_confidence": bool(reasons), "reasons": reasons, "diff_noise": noise,
            "teammate_gap": teammate_gap, "noise_to_gap": ratio,
            "noise_ratio_limit": noise_ratio, "min_r2": min_r2, "rmse": rmse, "r2": r2}


def calibration_table(y, oof_pred, n_bins: int = 5) -> list[dict]:
    """Quantile bins of OOF prediction: mean predicted, mean actual, n, bias."""
    y, p = np.asarray(y, float), np.asarray(oof_pred, float)
    edges = np.quantile(p, np.linspace(0, 1, n_bins + 1))
    idx = np.clip(np.searchsorted(edges, p, side="right") - 1, 0, n_bins - 1)
    out = []
    for b in range(n_bins):
        m = idx == b
        if m.any():
            out.append({"bin": b + 1, "n": int(m.sum()), "mean_pred": float(p[m].mean()),
                        "mean_actual": float(y[m].mean()),
                        "bias": float(p[m].mean() - y[m].mean())})
    return out


def teammate_predictions(model, shot_df=None) -> list[list[float]]:
    """Predicted quality of all offensive players at release, per usable shot (real data)."""
    import pandas as pd

    from . import loader, shots
    from .features import FEATURE_NAMES, player_features
    from .training_table import select_candidates

    if shot_df is None:
        shot_df, _, _ = shots.build_shot_table()
    cand, _ = select_candidates(shot_df)
    out: list[list[float]] = []
    for gid, g in cand.groupby("game_id", sort=True):
        ev = loader.load_events(gid)
        frames = loader.get_frames(gid, {s["startFrame"] for s in ev["shots"]} | set(g["start_frame"]))
        flips = loader.attack_flip_map(gid, shots=ev["shots"], frames=frames)
        for r in g.itertuples(index=False):
            frame, _reason = frames.get(r.start_frame, (None, "missing"))
            if frame is None:
                continue
            shooter = frame.all_players().get(r.shooter_id_raw)
            side = frame.home if r.off_is_home else frame.away
            if shooter is None or r.shooter_id_raw not in side:
                continue
            if loader.tracking_status(shooter, config.PRED_ERROR_MAX) is not None:
                continue
            nf = loader.normalised_frame_for_shot(
                frame, {"offTeamId": r.event_off_team_id, "period": r.period}, flips)
            off = nf.home if r.off_is_home else nf.away
            rows = [player_features(nf, pid, bool(r.off_is_home)) for pid in off]
            if len(rows) < 2:
                continue
            X = pd.DataFrame(rows)[FEATURE_NAMES].astype(float).to_numpy()
            out.append([float(v) for v in model.predict(X)])
    return out


def build_report() -> dict:
    from . import explain
    from .model import TARGET, train
    from .training_table import build_training_table

    table, _ = build_training_table()
    final, oof, metrics = train(table)
    merged = table.merge(oof[["shot_id", "oof_pred"]], on="shot_id")
    gap = typical_teammate_gap(teammate_predictions(final))
    decision = decide_low_confidence(metrics["rmse"], metrics["r2"], gap)
    shap_path = config.MODELS / explain.SHAP_JSON
    shap_info = json.loads(shap_path.read_text(encoding="utf-8")) if shap_path.exists() else None
    resid = merged[TARGET] - merged["oof_pred"]
    return {
        "n_rows": int(len(table)),
        "n_games": int(table["game_id"].nunique()),
        "metrics": {k: metrics[k] for k in ("mae", "rmse", "r2", "folds")},
        "per_fold": metrics["per_fold"],
        "target_mean": float(table[TARGET].mean()),
        "target_std": float(table[TARGET].std()),
        "resid_mean": float(resid.mean()),
        "calibration": calibration_table(merged[TARGET], merged["oof_pred"]),
        "oof_pred_std": float(merged["oof_pred"].std()),
        "decision": decision,
        "shap": shap_info,
    }


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    print(json.dumps(build_report(), indent=2, default=float))

"""Group-level statistics for clutch shot regret.

Deliberately no function takes a player id and returns a clutch statistic.
All functions operate on anonymous arrays of regret values.
"""
from __future__ import annotations

import numpy as np

from .config import SEED

N_BOOT = 5000
ALPHA = 0.05
MEANINGFUL_REGRET = 10.0


def _clean(x) -> np.ndarray:
    a = np.asarray(x, dtype=float).ravel()
    return a[~np.isnan(a)]


def _percentile_ci(draws: np.ndarray) -> tuple[float, float]:
    lo, hi = np.percentile(draws, [100 * ALPHA / 2, 100 * (1 - ALPHA / 2)])
    return float(lo), float(hi)


def bootstrap_mean(x, n: int = N_BOOT, seed: int = SEED) -> dict:
    """Percentile bootstrap of the mean (resampling shots). n must be >= 5000."""
    if n < 5000:
        raise ValueError("n must be at least 5000 bootstrap draws")
    a = _clean(x)
    if a.size == 0:
        return {"n": 0, "mean": float("nan"), "ci": (float("nan"), float("nan"))}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, a.size, size=(n, a.size))
    draws = a[idx].mean(axis=1)
    return {"n": int(a.size), "mean": float(a.mean()), "ci": _percentile_ci(draws)}


def bootstrap_diff(a, b, n: int = N_BOOT, seed: int = SEED) -> dict:
    """Percentile bootstrap CI of mean(a) - mean(b), resampling each group independently."""
    if n < 5000:
        raise ValueError("n must be at least 5000 bootstrap draws")
    a, b = _clean(a), _clean(b)
    if a.size == 0 or b.size == 0:
        return {"diff": float("nan"), "ci": (float("nan"), float("nan"))}
    rng = np.random.default_rng(seed)
    da = a[rng.integers(0, a.size, size=(n, a.size))].mean(axis=1)
    db = b[rng.integers(0, b.size, size=(n, b.size))].mean(axis=1)
    return {"diff": float(a.mean() - b.mean()), "ci": _percentile_ci(da - db)}


def permutation_test(a, b, n: int = N_BOOT, seed: int = SEED) -> float:
    """Two-sided permutation p-value for the difference in means (with +1 correction)."""
    a, b = _clean(a), _clean(b)
    if a.size == 0 or b.size == 0:
        return float("nan")
    rng = np.random.default_rng(seed)
    pooled = np.concatenate([a, b])
    observed = abs(a.mean() - b.mean())
    count = 0
    for _ in range(n):
        perm = rng.permutation(pooled)
        if abs(perm[: a.size].mean() - perm[a.size:].mean()) >= observed - 1e-12:
            count += 1
    return float((count + 1) / (n + 1))


def share_above(x, threshold: float = 0.0) -> float:
    """Share of values strictly greater than threshold."""
    a = _clean(x)
    if a.size == 0:
        return float("nan")
    return float((a > threshold).mean())


def compare_groups(clutch, non_clutch, n: int = N_BOOT, seed: int = SEED) -> dict:
    """Clutch vs non-clutch regret at group level, matching the summary.json cell shape."""
    c, nc = _clean(clutch), _clean(non_clutch)
    bc = bootstrap_mean(c, n, seed)
    bn = bootstrap_mean(nc, n, seed)
    d = bootstrap_diff(c, nc, n, seed)
    return {
        "n_clutch": bc["n"],
        "n_non_clutch": bn["n"],
        "mean_clutch": bc["mean"],
        "ci_clutch": list(bc["ci"]),
        "mean_non_clutch": bn["mean"],
        "ci_non_clutch": list(bn["ci"]),
        "diff": d["diff"],
        "ci_diff": list(d["ci"]),
        "perm_p": permutation_test(c, nc, n, seed),
        "share_regret_gt0_clutch": share_above(c, 0.0),
        "share_regret_gt0_non_clutch": share_above(nc, 0.0),
        "share_regret_gt10_clutch": share_above(c, MEANINGFUL_REGRET),
        "share_regret_gt10_non_clutch": share_above(nc, MEANINGFUL_REGRET),
    }


# ---------------------------------------------------------------------------
# Sensitivity tables (R6.4, R6.7). Group-level only; no player ids anywhere.
# ---------------------------------------------------------------------------
MARGIN_BANDS = (5, 6, 10)
LANE_RADII = (2.0, 3.0, 4.0)


def margin_band_sensitivity(df, value_col: str = "regret", bands=MARGIN_BANDS,
                            n: int = N_BOOT, seed: int = SEED) -> dict:
    """summary.json "clutch" table: {"<band>": compare_groups cell} with n per cell.

    df needs `value_col` and boolean `clutch_<band>` columns (shots.label_clutch).
    Clutch = period >= 4, clock <= 300 s, margin <= band (already encoded in the flags);
    non-clutch is every other row in df. Pass value_col="regret_pred" for the variant that
    uses the shooter's predicted quality as baseline.
    """
    out = {}
    for b in bands:
        flag = df[f"clutch_{b}"].astype(bool)
        out[str(b)] = compare_groups(df.loc[flag, value_col], df.loc[~flag, value_col], n, seed)
    return out


def lane_radius_sensitivity(rows_for_radius, flags_df, radii=LANE_RADII, value_col: str = "regret",
                            bands=MARGIN_BANDS, n: int = N_BOOT, seed: int = SEED) -> dict:
    """Re-run regret per LANE_RADIUS and compare clutch vs non-clutch.

    rows_for_radius: callable(lane_radius) -> list of regret row dicts (e.g.
    ``lambda r: regret.run_regret(shot_df, ..., lane_radius=r)[0]``). flags_df: has shot_id
    and clutch_<band> columns. Returns {"<radius>": {"lane_radius", "n_shots", "mean_regret",
    "share_regret_gt0", "clutch": {band: cell}}}.
    """
    import pandas as pd

    flag_cols = ["shot_id"] + [f"clutch_{b}" for b in bands]
    flags = flags_df[flag_cols].drop_duplicates("shot_id")
    out = {}
    for r in radii:
        rows = pd.DataFrame(rows_for_radius(r))
        merged = rows[["shot_id", value_col]].merge(flags, on="shot_id", how="inner")
        out[f"{float(r):g}"] = {
            "lane_radius": float(r),
            "n_shots": int(len(merged)),
            "mean_regret": float(merged[value_col].mean()) if len(merged) else float("nan"),
            "share_regret_gt0": share_above(merged[value_col], 0.0),
            "clutch": margin_band_sensitivity(merged, value_col, bands, n, seed),
        }
    return out

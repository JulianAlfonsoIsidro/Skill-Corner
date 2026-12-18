"""Cross-fitted residual calibration for shot-quality and regret estimates."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

QUALITY_BOUNDS = (0.0, 100.0)
COVERAGE_LEVELS = (0.90, 0.95)
DEFAULT_DRAWS = 2000


def residuals_excluding_game(oof: pd.DataFrame, game_id) -> np.ndarray:
    """Held-out residuals from games other than the game being scored."""
    residuals = oof.loc[oof["game_id"] != game_id, "oof_error"].to_numpy(dtype=float)
    residuals = residuals[np.isfinite(residuals)]
    if residuals.size == 0:
        raise ValueError(f"no out-of-fold calibration residuals available outside game {game_id}")
    return residuals


def calibration_residuals_by_game(table: pd.DataFrame, seed: int = 42) -> dict:
    """Build per-game calibration residuals from fits excluding test and calibration games."""
    from sklearn.model_selection import GroupShuffleSplit

    from . import model

    groups = table["game_id"].to_numpy()
    targets = table[model.TARGET].to_numpy(dtype=float)
    if np.unique(groups).size < 4:
        raise ValueError("at least four games are required for held-out residual calibration")

    pools = {}
    for i, game_id in enumerate(pd.unique(groups)):
        available = np.flatnonzero(groups != game_id)
        available_groups = groups[available]
        splitter = GroupShuffleSplit(
            n_splits=1, test_size=0.20, random_state=seed + i)
        fit_local, calibration_local = next(
            splitter.split(available, groups=available_groups))
        fit_idx = available[fit_local]
        calibration_idx = available[calibration_local]
        fit_table = table.iloc[fit_idx]
        calibration_table = table.iloc[calibration_idx]
        fitted = model.make_model(seed).fit(model._X(fit_table), targets[fit_idx])
        predictions = fitted.predict(model._X(calibration_table))
        pools[game_id] = targets[calibration_idx] - predictions
    return pools


def conformal_radius(residuals, coverage: float) -> float:
    """Finite-sample absolute-residual quantile for a symmetric prediction interval."""
    if not 0.0 < coverage < 1.0:
        raise ValueError("coverage must be between 0 and 1")
    scores = np.sort(np.abs(np.asarray(residuals, dtype=float).ravel()))
    scores = scores[np.isfinite(scores)]
    if scores.size == 0:
        raise ValueError("at least one finite calibration residual is required")
    rank = math.ceil((scores.size + 1) * coverage)
    if rank > scores.size:
        return float("inf")
    return float(scores[rank - 1])


def prediction_interval(prediction: float, residuals, coverage: float) -> list[float]:
    """Return a calibrated symmetric interval clipped to the shotQuality scale."""
    radius = conformal_radius(residuals, coverage)
    lo, hi = QUALITY_BOUNDS
    center = float(np.clip(prediction, lo, hi))
    return [max(lo, center - radius), min(hi, center + radius)]


def regret_uncertainty(taken_quality: float, teammate_predictions: dict[int, float],
                       residuals, n_draws: int = DEFAULT_DRAWS,
                       seed: int = 42) -> dict:
    """Residual-bootstrap regret ranges and player probabilities for one shot.

    Candidate-player residuals are sampled independently. This is a transparent
    approximation because the available OOF data cannot identify within-frame error
    correlation between hypothetical teammate shots.
    """
    errors = np.asarray(residuals, dtype=float).ravel()
    errors = errors[np.isfinite(errors)]
    if errors.size == 0:
        raise ValueError("at least one finite calibration residual is required")
    if n_draws < 1:
        raise ValueError("n_draws must be at least one")

    players = sorted(teammate_predictions)
    rng = np.random.default_rng(seed)
    draws = np.zeros((n_draws, len(players)), dtype=float)
    if players:
        sampled_errors = rng.choice(errors, size=(n_draws, len(players)), replace=True)
        point_predictions = np.array([teammate_predictions[pid] for pid in players])
        draws = np.clip(point_predictions + sampled_errors, *QUALITY_BOUNDS)

    best_quality = np.full(n_draws, float(taken_quality))
    best_player = np.full(n_draws, -1, dtype=int)
    probabilities_beat = {}
    for column, player_id in enumerate(players):
        player_draws = draws[:, column]
        probabilities_beat[player_id] = float(np.mean(player_draws > taken_quality))
        improves = player_draws > best_quality
        best_quality[improves] = player_draws[improves]
        best_player[improves] = player_id

    regrets = np.maximum(0.0, best_quality - float(taken_quality))
    return {
        "regret_interval_90": [float(x) for x in np.quantile(regrets, [0.05, 0.95])],
        "regret_interval_95": [float(x) for x in np.quantile(regrets, [0.025, 0.975])],
        "probability_positive_regret": float(np.mean(regrets > 0.0)),
        "probability_beats_taken": probabilities_beat,
        "probability_best_available": {
            pid: float(np.mean(best_player == pid)) for pid in players
        },
        "shooter_probability_best": float(np.mean(best_player == -1)),
        "draws": int(n_draws),
    }


def cross_fitted_calibration_report(oof: pd.DataFrame, calibration_residuals: dict) -> dict:
    """Evaluate game-disjoint calibrated intervals on each game's OOF predictions."""
    if oof["game_id"].nunique() < 2:
        raise ValueError("at least two games are required for cross-fitted calibration")
    y = oof["target"].to_numpy(dtype=float)
    p = oof["oof_pred"].to_numpy(dtype=float)
    groups = oof["game_id"].to_numpy()
    missing = set(pd.unique(groups)) - set(calibration_residuals)
    if missing:
        raise ValueError(f"missing held-out calibration residuals for games: {sorted(missing)}")
    results = {}
    for coverage in COVERAGE_LEVELS:
        covered = []
        widths = []
        for i, game_id in enumerate(groups):
            residuals = calibration_residuals[game_id]
            lo, hi = prediction_interval(p[i], residuals, coverage)
            covered.append(lo <= y[i] <= hi)
            widths.append(hi - lo)
        results[f"{int(coverage * 100)}"] = {
            "nominal_coverage": coverage,
            "observed_coverage": float(np.mean(covered)),
            "mean_width": float(np.mean(widths)),
        }
    return {
        "method": "game-disjoint held-out absolute-residual intervals",
        "calibration_games": int(oof["game_id"].nunique()),
        "calibration_shots": int(np.mean([len(x) for x in calibration_residuals.values()])),
        "calibration_population": "held-out observed shooter shots",
        "counterfactual_transferability": "not validated for hypothetical teammate positions",
        "regret_interval_validation": "model-based residual bootstrap; no observed counterfactual target",
        "regret_draws": DEFAULT_DRAWS,
        "regret_residual_sampling": "independent across candidate players (approximation)",
        "quality_bounds": list(QUALITY_BOUNDS),
        "coverage": results,
    }

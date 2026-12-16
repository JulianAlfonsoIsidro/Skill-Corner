import numpy as np
import pandas as pd
import pytest

from src import uncertainty


def test_prediction_intervals_are_finite_sample_nested_and_bounded():
    residuals = np.arange(-50.0, 51.0)
    interval_90 = uncertainty.prediction_interval(50.0, residuals, 0.90)
    interval_95 = uncertainty.prediction_interval(50.0, residuals, 0.95)
    assert interval_95[0] <= interval_90[0] <= 50.0
    assert interval_90[1] <= interval_95[1]
    assert interval_95 == [2.0, 98.0]
    assert uncertainty.prediction_interval(105.0, [-1.0, 1.0] * 20, 0.9) == [99.0, 100.0]


def test_conformal_radius_validates_inputs():
    with pytest.raises(ValueError):
        uncertainty.conformal_radius([1.0], 1.0)
    with pytest.raises(ValueError):
        uncertainty.conformal_radius([], 0.9)


def test_residual_calibration_excludes_scored_game_and_reports_coverage():
    oof = pd.DataFrame({
        "game_id": np.repeat([1, 2, 3], 4),
        "target": np.arange(12, dtype=float),
        "oof_pred": np.arange(12, dtype=float) + np.tile([1.0, -1.0, 2.0, -2.0], 3),
    })
    oof["oof_error"] = oof["target"] - oof["oof_pred"]
    residuals = uncertainty.residuals_excluding_game(oof, 2)
    assert residuals.size == 8
    assert set(residuals) == {-1.0, 1.0, -2.0, 2.0}

    calibration = {
        game_id: uncertainty.residuals_excluding_game(oof, game_id)
        for game_id in oof["game_id"].unique()
    }
    report = uncertainty.cross_fitted_calibration_report(oof, calibration)
    assert report["calibration_games"] == 3
    assert report["calibration_shots"] == 8
    assert report["coverage"]["90"]["nominal_coverage"] == 0.9
    assert 0.0 <= report["coverage"]["90"]["observed_coverage"] <= 1.0


def test_calibration_models_exclude_target_game_and_calibration_games():
    rng = np.random.default_rng(4)
    table = pd.DataFrame({
        "game_id": np.repeat(np.arange(6), 12),
        "shot_id": np.arange(72),
        "shotQuality": rng.uniform(0, 100, 72),
    })
    for i, feature in enumerate(("dist_to_hoop", "shot_angle", "is_three",
                                 "closest_def_dist", "contest_angle", "defender_between")):
        table[feature] = rng.normal(size=len(table)) if i != 2 and i != 5 else rng.integers(0, 2, len(table))
    pools = uncertainty.calibration_residuals_by_game(table, seed=3)
    assert set(pools) == set(table["game_id"].unique())
    assert all(len(residuals) > 0 and np.isfinite(residuals).all() for residuals in pools.values())


def test_regret_draws_are_deterministic_and_probabilities_are_valid():
    residuals = np.array([-10.0, 0.0, 10.0])
    args = (40.0, {2: 45.0, 3: 35.0}, residuals)
    first = uncertainty.regret_uncertainty(*args, n_draws=5000, seed=7)
    second = uncertainty.regret_uncertainty(*args, n_draws=5000, seed=7)
    assert first == second
    assert first["regret_interval_90"][0] <= first["regret_interval_90"][1]
    assert first["regret_interval_95"][0] <= first["regret_interval_95"][1]
    assert 0.0 <= first["probability_positive_regret"] <= 1.0
    assert first["probability_beats_taken"][2] == pytest.approx(2 / 3, abs=0.03)
    assert sum(first["probability_best_available"].values()) + first["shooter_probability_best"] == pytest.approx(1.0)


def test_no_alternatives_has_zero_regret_probability():
    result = uncertainty.regret_uncertainty(40.0, {}, [-1.0, 1.0], n_draws=20)
    assert result["regret_interval_90"] == [0.0, 0.0]
    assert result["regret_interval_95"] == [0.0, 0.0]
    assert result["probability_positive_regret"] == 0.0
    assert result["shooter_probability_best"] == 1.0

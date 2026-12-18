import numpy as np
import pandas as pd
import pytest

from src import model
from src.features import FEATURE_NAMES


def _synthetic(n_games=6, per_game=30, seed=0):
    rng = np.random.default_rng(seed)
    n = n_games * per_game
    df = pd.DataFrame({f: rng.normal(size=n) for f in FEATURE_NAMES})
    df["game_id"] = np.repeat(np.arange(n_games), per_game)
    df["shot_id"] = np.arange(n)
    df["shotQuality"] = 0.5 + 0.2 * df[FEATURE_NAMES[0]] + rng.normal(scale=0.05, size=n)
    return df


def test_cv_oof_covers_every_shot_and_groups_are_held_out():
    t = _synthetic()
    oof, m = model.cross_validate(t)
    assert sorted(oof["shot_id"]) == sorted(t["shot_id"])
    assert oof["oof_pred"].notna().all()
    assert np.allclose(oof["oof_error"], oof["target"] - oof["oof_pred"])
    # each game appears in exactly one fold
    assert (oof.groupby("game_id")["fold"].nunique() == 1).all()
    assert m["folds"] == 5 and len(m["per_fold"]) == 5
    assert set(["mae", "rmse", "r2"]) <= set(m)
    assert m["r2"] > 0.5  # signal is learnable


def test_cv_is_deterministic():
    t = _synthetic()
    a, _ = model.cross_validate(t)
    b, _ = model.cross_validate(t)
    assert np.array_equal(a["oof_pred"], b["oof_pred"])


def test_cv_requires_enough_games():
    with pytest.raises(ValueError):
        model.cross_validate(_synthetic(n_games=3))


def test_fit_final_and_predict_arbitrary_rows():
    t = _synthetic()
    m = model.fit_final(t)
    rows = [{f: 0.0 for f in FEATURE_NAMES}, {f: 1.0 for f in FEATURE_NAMES}]
    p = model.predict(m, rows)
    assert p.shape == (2,) and np.isfinite(p).all()
    assert np.array_equal(p, model.predict(m, pd.DataFrame(rows)))
    with pytest.raises(KeyError):
        model.predict(m, [{"dist_to_hoop": 1.0}])


def test_real_training_table_cv():
    from src.config import DATA
    if not (DATA / "matches.json").exists():
        pytest.skip("Competition dataset not available")

    from src.training_table import build_training_table
    t, _ = build_training_table()
    oof, m = model.cross_validate(t)
    assert len(oof) == len(t)
    assert np.isfinite([m["mae"], m["rmse"], m["r2"]]).all()
    print({k: v for k, v in m.items() if k != "per_fold"})

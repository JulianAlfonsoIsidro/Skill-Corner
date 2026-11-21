import inspect

import numpy as np
import pytest

from src import stats


def test_bootstrap_mean_known_data():
    r = stats.bootstrap_mean([5.0] * 20)
    assert r["mean"] == 5.0 and r["ci"] == (5.0, 5.0) and r["n"] == 20


def test_bootstrap_mean_ci_contains_mean_and_is_seeded():
    x = np.arange(100, dtype=float)
    a = stats.bootstrap_mean(x, seed=1)
    b = stats.bootstrap_mean(x, seed=1)
    assert a == b
    assert a["ci"][0] < a["mean"] < a["ci"][1]


def test_min_draws_enforced():
    with pytest.raises(ValueError):
        stats.bootstrap_mean([1, 2, 3], n=100)


def test_diff_ci_known_shift():
    a = np.full(30, 10.0)
    b = np.full(40, 4.0)
    d = stats.bootstrap_diff(a, b)
    assert d["diff"] == 6.0 and d["ci"] == (6.0, 6.0)


def test_permutation_p_separated_vs_identical():
    rng = np.random.default_rng(0)
    base = rng.normal(0, 1, 60)
    assert stats.permutation_test(base + 10, base) < 0.01
    assert stats.permutation_test(base, base.copy()) > 0.9


def test_share_above():
    x = [0, 0, 1, 11, 20]
    assert stats.share_above(x, 0) == 0.6
    assert stats.share_above(x, 10) == 0.4


def test_compare_groups_shape():
    r = stats.compare_groups([0, 5, 12, 0], [0, 0, 1, 2, 0, 15])
    assert r["n_clutch"] == 4 and r["n_non_clutch"] == 6
    assert r["share_regret_gt10_clutch"] == 0.25
    for k in ("ci_clutch", "ci_non_clutch", "ci_diff"):
        assert len(r[k]) == 2
    assert 0 < r["perm_p"] <= 1


def test_no_player_id_parameter():
    for name, fn in inspect.getmembers(stats, inspect.isfunction):
        assert not any("player" in p for p in inspect.signature(fn).parameters), name

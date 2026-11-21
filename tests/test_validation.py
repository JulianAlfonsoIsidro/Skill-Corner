import math

import numpy as np
import pytest

from src.validation import calibration_table, decide_low_confidence, typical_teammate_gap


def test_gap_is_median_of_median_pairwise_diffs():
    # shot A: values 0,10 -> gap 10. shot B: 0,2,4 -> diffs 2,4,2 -> median 2. median(10,2)=6
    assert typical_teammate_gap([[0, 10], [0, 2, 4]]) == 6.0


def test_gap_ignores_single_player_and_raises_when_empty():
    assert typical_teammate_gap([[5], [0, 4]]) == 4.0
    with pytest.raises(ValueError):
        typical_teammate_gap([[1]])


def test_flag_set_when_noise_exceeds_gap():
    d = decide_low_confidence(rmse=12.0, r2=0.56, teammate_gap=10.0)
    assert d["low_confidence"] is True
    assert d["noise_to_gap"] == pytest.approx(math.sqrt(2) * 12 / 10)
    assert len(d["reasons"]) == 1


def test_flag_clear_when_gap_large_and_r2_ok():
    d = decide_low_confidence(rmse=5.0, r2=0.7, teammate_gap=20.0)
    assert d["low_confidence"] is False and d["reasons"] == []


def test_flag_set_on_low_r2_even_with_large_gap():
    d = decide_low_confidence(rmse=1.0, r2=0.1, teammate_gap=50.0)
    assert d["low_confidence"] is True


def test_flag_boundary_is_not_flagged_at_exact_ratio():
    gap = math.sqrt(2) * 10.0
    assert decide_low_confidence(10.0, 0.9, gap)["low_confidence"] is False


def test_flag_thresholds_configurable_and_zero_gap_flags():
    assert decide_low_confidence(12.0, 0.56, 10.0, noise_ratio=2.0)["low_confidence"] is False
    assert decide_low_confidence(1.0, 0.9, 0.0)["low_confidence"] is True


def test_calibration_table_bins():
    rng = np.random.default_rng(0)
    p = rng.uniform(0, 100, 500)
    t = calibration_table(p, p)
    assert sum(b["n"] for b in t) == 500
    assert all(abs(b["bias"]) < 1e-9 for b in t)

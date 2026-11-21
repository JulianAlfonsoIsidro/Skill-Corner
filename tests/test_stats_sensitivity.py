"""Sensitivity tables over margin bands and lane radius (R6.4, R6.7)."""
import numpy as np
import pandas as pd

from src import regret, stats

N = 5000


def _df():
    rng = np.random.default_rng(0)
    m = 300
    margin = rng.integers(0, 15, m)
    late = rng.random(m) < 0.5
    d = pd.DataFrame({"shot_id": np.arange(m), "regret": rng.random(m) * 5,
                      "regret_pred": rng.random(m) * 5})
    for b in (5, 6, 10):
        d[f"clutch_{b}"] = late & (margin <= b)
    return d


def test_margin_band_table_shape_and_counts():
    d = _df()
    t = stats.margin_band_sensitivity(d, n=N)
    assert list(t) == ["5", "6", "10"]
    for b in (5, 6, 10):
        cell = t[str(b)]
        assert cell["n_clutch"] == int(d[f"clutch_{b}"].sum())
        assert cell["n_clutch"] + cell["n_non_clutch"] == len(d)
        for k in ("mean_clutch", "ci_clutch", "mean_non_clutch", "ci_non_clutch",
                  "diff", "ci_diff", "perm_p"):
            assert k in cell
    assert t["5"]["n_clutch"] <= t["6"]["n_clutch"] <= t["10"]["n_clutch"]


def test_pred_variant_uses_other_column():
    d = _df()
    a = stats.margin_band_sensitivity(d, "regret", bands=(5,), n=N)["5"]
    b = stats.margin_band_sensitivity(d, "regret_pred", bands=(5,), n=N)["5"]
    assert a["mean_clutch"] != b["mean_clutch"]


def test_lane_radius_sensitivity_calls_each_radius():
    d = _df()
    seen = []

    def rows_for(r):
        seen.append(r)
        return [{"shot_id": s, "regret": v + r} for s, v in zip(d.shot_id, d.regret)]

    t = stats.lane_radius_sensitivity(rows_for, d, radii=(2, 3, 4), bands=(5,), n=N)
    assert seen == [2, 3, 4]
    assert list(t) == ["2", "3", "4"]
    assert t["4"]["mean_regret"] > t["2"]["mean_regret"]
    assert t["3"]["clutch"]["5"]["n_clutch"] == int(d["clutch_5"].sum())


def test_regret_exposes_pred_baseline_and_lane_radius():
    import inspect
    assert "lane_radius" in inspect.signature(regret.score_shot).parameters
    assert "regret_pred" in inspect.getsource(regret.score_shot)

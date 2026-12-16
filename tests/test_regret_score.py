import pytest

from src import config
from src.loader import Frame, PlayerPos
from src.regret import GateCounters, score_shot

H = config.HOOP_XY


def P(pid, x, y, det=True, err=0.5):
    return PlayerPos(pid, x, y, 0.0, det, err)


def make(off, dfn, ball):
    return Frame(1, 1, 100.0, 10.0, ball, {p.player_id: p for p in off},
                 {p.player_id: p for p in dfn})


def stub(feats):
    # quality = 1 - dist_to_hoop/100: closer to hoop scores higher
    return [1.0 - f["dist_to_hoop"] / 100.0 for f in feats]


FAR_DEF = [P(20 + i, 30.0, -20.0 + 10 * i) for i in range(5)]
ALIASES = {3: 303}


def base_offense():
    return [P(1, -20.0, 0.0), P(2, -38.0, 2.0), P(3, -10.0, 15.0), P(4, 0.0, 0.0), P(5, -15.0, -15.0)]


def test_regret_positive_when_teammate_better():
    f = make(base_offense(), FAR_DEF, (-20.0, 0.0))
    r = score_shot(f, True, 1, 0.30, stub, ALIASES)
    assert r["pass_reachable"][2] is True
    assert r["best_alt_player_id"] == 2
    assert r["best_available_quality"] > 0.9
    assert abs(r["regret"] - r["regret_raw"]) < 1e-12 and r["regret"] > 0.6
    assert r["taken_quality"] == 0.30
    assert abs(r["predicted_taken_quality"] - stub([{"dist_to_hoop": 20.75}])[0]) < 1e-9
    shooter = [o for o in r["offense"] if o["is_shooter"]][0]
    assert shooter["player_id"] == 1 and shooter["quality"] == 0.30
    assert len(r["offense"]) == 5 and len(r["defense"]) == 5
    assert r["hoop"] == [H[0], H[1]]


def test_shooter_best_gives_zero_regret_and_self_alt():
    f = make(base_offense(), FAR_DEF, (-20.0, 0.0))
    r = score_shot(f, True, 1, 0.99, stub, ALIASES)
    assert r["regret"] == 0.0 and r["regret_raw"] == 0.0
    assert r["best_alt_player_id"] == 1


def test_blocked_lane_excludes_teammate():
    dfn = [P(20, -29.0, 1.0)] + FAR_DEF[1:]  # on the ball->player 2 lane
    f = make(base_offense(), dfn, (-20.0, 0.0))
    r = score_shot(f, True, 1, 0.30, stub, ALIASES)
    assert r["pass_reachable"][2] is False
    assert r["best_alt_player_id"] != 2


def test_gate_skipped_teammate_not_reachable_and_alias_applied():
    off = base_offense()
    off[1] = P(2, -38.0, 2.0, det=False)
    off[2] = P(3, -30.0, 5.0)  # strong alternative, aliased id
    c = GateCounters()
    r = score_shot(make(off, FAR_DEF, (-20.0, 0.0)), True, 1, 0.30, stub, ALIASES, c)
    assert r["pass_reachable"][2] is False
    assert c.teammates_skipped_not_detected == 1
    assert r["best_alt_player_id"] == 303 and 303 in r["pass_reachable"]
    q2 = [o for o in r["offense"] if o["player_id"] == 2][0]
    assert q2["quality"] is None and q2["reachable"] is False


def test_shooter_failing_gate_returns_none():
    off = base_offense()
    off[0] = P(1, -20.0, 0.0, err=9.0)
    assert score_shot(make(off, FAR_DEF, (-20.0, 0.0)), True, 1, 0.3, stub) is None


def test_sensitivity_variant_uses_predicted_shooter():
    f = make(base_offense(), FAR_DEF, (-20.0, 0.0))
    r = score_shot(f, True, 1, 0.99, stub)
    assert r["regret"] == 0.0
    assert r["regret_pred"] > 0.0  # teammate 2 beats shooter's predicted 0.79


def test_uncertainty_is_attached_to_player_estimates_and_regret():
    f = make(base_offense(), FAR_DEF, (-20.0, 0.0))
    r = score_shot(f, True, 1, 0.30, stub, calibration_residuals=[-0.1, 0.0, 0.1],
                   uncertainty_draws=500, uncertainty_seed=11)
    assert len(r["regret_interval_90"]) == 2
    assert r["regret_interval_90"][0] <= r["regret_interval_90"][1]
    assert 0.0 <= r["probability_positive_regret"] <= 1.0
    shooter = next(p for p in r["offense"] if p["is_shooter"])
    assert len(shooter["quality_interval_90"]) == 2
    assert shooter["predicted_quality"] == r["predicted_taken_quality"]
    assert sum(p["probability_best_available"] or 0.0 for p in r["offense"]) == pytest.approx(1.0)

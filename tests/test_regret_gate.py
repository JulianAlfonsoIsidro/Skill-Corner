from src import config, loader
from src.loader import Frame, PlayerPos
from src.regret import GateCounters, tracking_gate


def P(pid, det=True, err=0.5):
    return PlayerPos(pid, 0.0, 0.0, 0.0, det, err)


def frame(home_players, away_players=None):
    away = away_players or [P(i) for i in range(21, 26)]
    return Frame(1, 1, 100.0, 10.0, (0.0, 0.0),
                 {p.player_id: p for p in home_players}, {p.player_id: p for p in away})


def test_all_good():
    f = frame([P(i) for i in range(1, 6)])
    c = GateCounters()
    r = tracking_gate(f, True, 1, c)
    assert r.shot_kept and r.scorable == [2, 3, 4, 5] and not r.skipped
    assert c.shots_seen == 1 and c.shots_dropped_shooter == 0 and c.teammates_skipped == 0


def test_threshold_boundary_is_inclusive():
    f = frame([P(1, err=config.PRED_ERROR_MAX), P(2, err=config.PRED_ERROR_MAX + 0.01)]
              + [P(i) for i in range(3, 6)])
    r = tracking_gate(f, True, 1)
    assert r.shot_kept and 2 in r.skipped and r.skipped[2] == "pred_error"


def test_shooter_not_detected_drops_shot():
    f = frame([P(1, det=False)] + [P(i) for i in range(2, 6)])
    c = GateCounters()
    r = tracking_gate(f, True, 1, c)
    assert not r.shot_kept and r.drop_reason == "shooter_not_detected"
    assert c.shots_dropped_shooter_not_detected == 1 and c.teammates_skipped == 0


def test_shooter_pred_error_drops_shot():
    f = frame([P(1, err=9.0)] + [P(i) for i in range(2, 6)])
    c = GateCounters()
    r = tracking_gate(f, True, 1, c)
    assert not r.shot_kept and c.shots_dropped_shooter_pred_error == 1


def test_teammates_skipped_and_counted_by_reason():
    f = frame([P(1), P(2, det=False), P(3, err=5.0), P(4, err=float("inf")), P(5)])
    c = GateCounters()
    r = tracking_gate(f, True, 1, c)
    assert r.shot_kept and r.scorable == [5]
    assert r.skipped == {2: "not_detected", 3: "pred_error", 4: "pred_error"}
    assert c.teammates_skipped_not_detected == 1 and c.teammates_skipped_pred_error == 2
    assert {d["stage"]: d["n"] for d in c.funnel()}["teammates skipped: pred_error"] == 2


def test_defenders_ignored_and_away_offense():
    bad_def = [P(21, det=False)] + [P(i) for i in range(22, 26)]
    f = frame([P(i) for i in range(1, 6)], bad_def)
    assert tracking_gate(f, True, 1).scorable == [2, 3, 4, 5]
    r = tracking_gate(f, False, 22)
    assert r.shot_kept and r.skipped == {21: "not_detected"}


def test_shooter_not_in_offense_side():
    f = frame([P(i) for i in range(1, 6)])
    c = GateCounters()
    r = tracking_gate(f, True, 99, c)
    assert not r.shot_kept and c.shots_dropped_shooter_missing == 1


def test_shared_helper_matches():
    assert loader.tracking_status(P(1)) is None
    assert loader.tracking_status(P(1, det=False)) == "not_detected"


# ---- pass_reachable (R5.3) ----
from src.regret import pass_reachable  # noqa: E402

BALL, MATE = (0.0, 0.0), (20.0, 0.0)


def test_clear_lane():
    assert pass_reachable(BALL, MATE, [(10.0, 10.0), (30.0, 0.0)])
    assert pass_reachable(BALL, MATE, [])


def test_defender_in_lane_blocks():
    assert not pass_reachable(BALL, MATE, [(10.0, 1.0)])


def test_defender_behind_passer_does_not_block():
    assert pass_reachable(BALL, MATE, [(-1.0, 0.5)])


def test_defender_beyond_receiver_does_not_block():
    assert pass_reachable(BALL, MATE, [(21.0, 0.5)])


def test_defender_outside_radius_does_not_block():
    assert pass_reachable(BALL, MATE, [(10.0, 3.5)])


def test_beyond_max_distance():
    assert not pass_reachable(BALL, (60.0, 0.0), [])
    assert not pass_reachable(BALL, MATE, [], max_pass_dist=19.9)


def test_boundaries():
    # exactly at max distance and exactly at lane radius (blocks)
    assert pass_reachable(BALL, MATE, [], max_pass_dist=20.0)
    assert not pass_reachable(BALL, MATE, [(10.0, 3.0)], lane_radius=3.0)
    # projection exactly at endpoints (t=0 or t=1) does not block
    assert pass_reachable(BALL, MATE, [(0.0, 1.0), (20.0, 1.0)])


def test_zero_length_segment():
    assert pass_reachable(BALL, BALL, [(0.0, 0.0)])

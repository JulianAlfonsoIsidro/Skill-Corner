"""Task 4.1: attack-direction normalisation (Requirement R3.3)."""
from src import loader
from src.loader import Frame, PlayerPos


def _p(pid, x, y):
    return PlayerPos(pid, x, y, 1.0, True, 0.0)


def _frame():
    return Frame(
        frame_idx=1, period=1, game_clock=100.0, shot_clock=10.0, ball_xy=(30.0, -5.0),
        home={i: _p(i, 30.0 - i, i) for i in range(1, 6)},
        away={i: _p(i, -20.0 + i, -i) for i in range(6, 11)},
    )


def test_flip_rotates_all_ten_players_and_ball():
    f = _frame()
    n = loader.normalise_frame(f, True)
    assert n.ball_xy == (-30.0, 5.0)
    assert len(n.all_players()) == 10
    for pid, p in f.all_players().items():
        q = n.all_players()[pid]
        assert (q.x, q.y) == (-p.x, -p.y)
        assert q.speed == p.speed
    # original untouched
    assert f.ball_xy == (30.0, -5.0) and f.home[1].x == 29.0


def test_no_flip_is_identity_and_double_flip_restores():
    f = _frame()
    assert loader.normalise_frame(f, False) is f
    back = loader.normalise_frame(loader.normalise_frame(f, True), True)
    assert back.ball_xy == f.ball_xy
    assert all((back.home[k].x, back.home[k].y) == (p.x, p.y) for k, p in f.home.items())


def test_normalised_frame_for_shot_uses_team_period_key():
    f = _frame()
    shot = {"offTeamId": 7, "period": 2}
    assert loader.normalised_frame_for_shot(f, shot, {(7, 2): True}).ball_xy == (-30.0, 5.0)
    assert loader.normalised_frame_for_shot(f, shot, {(7, 1): True}).ball_xy == (30.0, -5.0)


def test_attack_vote_report_decisive_and_ambiguous():
    shots, frames = [], {}
    # team 1 period 1: 4 shooters at +x -> flip, decisive
    # team 2 period 1: 2 at +x, 2 at -x -> ambiguous; mid-court shooter ignored
    xs = {(1, 1): [30, 35, 40, 28], (2, 1): [30, 30, -30, -30, 5]}
    i = 0
    for (team, per), lst in xs.items():
        for x in lst:
            i += 1
            fr = Frame(i, per, 0.0, None, (x, 0.0), home={i: _p(i, x, 0.0)})
            shots.append({"startFrame": i, "shooterId": i, "offTeamId": team,
                          "period": per, "location": [-x, 0.0]})
            frames[i] = (fr, None)
    rep = loader.attack_vote_report(None, shots, frames)
    assert rep[(1, 1)]["flip"] and rep[(1, 1)]["decisive"]
    assert not rep[(2, 1)]["decisive"]
    assert loader.attack_flip_map(None, shots, frames)[(1, 1)] is True

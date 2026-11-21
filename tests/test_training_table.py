import pandas as pd

from src import training_table as tt
from src.features import FEATURE_NAMES
from src.loader import Frame, PlayerPos


def _pp(i, x, y, det=True, err=0.0):
    return PlayerPos(i, x, y, 0.0, det, err)


def _frame(shooter_xy=(30.0, 0.0), det=True, err=0.0):
    # raw frame where the offense (home) attacks +x -> needs flip
    home = {i: _pp(i, 10.0 + i, 20.0) for i in range(1, 5)}
    home[0] = _pp(0, *shooter_xy, det=det, err=err)
    away = {10 + i: _pp(10 + i, 0.0, -20.0 + i) for i in range(4)}
    away[20] = _pp(20, 35.0, 0.0)
    return Frame(1, 1, 100.0, 10.0, (30.0, 0.0), home=home, away=away)


def _row(shot_id, start_frame, **kw):
    base = dict(game_id=1, shot_id=shot_id, start_frame=start_frame, shooter_id_raw=0,
                off_is_home=True, event_off_team_id=7, period=1, shot_quality=0.4,
                usable=True, fouled=False)
    base.update(kw)
    return base


def test_select_candidates_funnel():
    df = pd.DataFrame([
        _row(1, 1), _row(2, 2, usable=False), _row(3, 3, fouled=True),
        _row(4, 4, shot_quality=None), _row(5, 5),
    ])
    cand, funnel = tt.select_candidates(df)
    assert list(cand["shot_id"]) == [1, 5]
    f = {x["stage"]: x["n"] for x in funnel}
    assert f["all shots"] == 5 and f["usable chance"] == 4 and f["not fouled"] == 3
    assert f["drop: null shotQuality"] == 1 and f["shotQuality present"] == 2


def test_rows_for_game_features_flip_and_drops():
    df = pd.DataFrame([_row(1, 1), _row(2, 2), _row(3, 3), _row(4, 4), _row(5, 5)])
    frames = {
        1: (_frame(), None),
        2: (None, "dead_time"),
        3: (None, "short_roster"),
        4: (_frame(det=False), None),
        5: (_frame(err=9.0), None),
    }
    flips = {(7, 1): True}  # raw +x attack -> rotate
    rows, drops = tt.rows_for_game(df, frames, flips, pred_error_max=2.0)
    assert len(rows) == 1
    r = rows[0]
    assert r["shot_id"] == 1 and r["shotQuality"] == 0.4
    assert set(FEATURE_NAMES) <= set(r)
    # shooter raw (30,0) -> normalised (-30,0); hoop (-40.75,0) -> 10.75 ft
    assert abs(r["dist_to_hoop"] - 10.75) < 1e-9
    assert drops == {"dead_time": 1, "short_roster": 1, "shooter_not_detected_or_pred_error": 2}

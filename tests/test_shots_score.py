"""Tests for running score, margin and clutch labelling (R6.1, R6.2)."""
import pandas as pd
from hypothesis import given, strategies as st

from src import shots

HOME, AWAY = 1, 2
ROSTER = {10: HOME, 20: AWAY}


def _ev():
    return {
        "shots": [
            {"startFrame": 100, "outcome": True, "three": True, "shooterId": 10, "offTeamId": HOME},
            {"startFrame": 200, "outcome": True, "three": False, "shooterId": 20, "offTeamId": AWAY},
            {"startFrame": 300, "outcome": False, "three": False, "shooterId": 10, "offTeamId": HOME},
        ],
        "free_throws": [
            {"frame": 250, "outcome": True, "shooterId": 20, "offTeamId": HOME},  # roster wins: away
            {"frame": 260, "outcome": False, "shooterId": 10, "offTeamId": HOME},
        ],
    }


def test_running_score_excludes_event_at_same_frame():
    events = shots._score_events(_ev(), HOME, ROSTER)
    assert shots.running_score(events, 100) == (0, 0)
    assert shots.running_score(events, 101) == (3, 0)
    assert shots.running_score(events, 201) == (3, 2)
    assert shots.running_score(events, 10**9) == (3, 3)


def test_free_throw_uses_roster_team_and_ignores_misses():
    events = shots._score_events(_ev(), HOME, ROSTER)
    assert (250, False, 1) in events
    assert all(e[0] != 260 for e in events)


def _df(period, clock, margin):
    return pd.DataFrame({"period": period, "game_clock": clock, "margin": margin})


def test_clutch_bands():
    df = shots.label_clutch(_df([4, 4, 4, 4, 4], [300, 300, 300, 300, 300], [5, 6, 10, 11, 0]))
    assert list(df["clutch_margin_band"]) == ["<=5", "<=6", "<=10", "none", "<=5"]
    assert list(df["is_clutch"]) == [True, False, False, False, True]


def test_clutch_requires_period_and_clock():
    df = shots.label_clutch(_df([3, 4, 4, 5], [100, 300.1, 300, 0], [0, 0, 0, 0]))
    assert list(df["is_clutch"]) == [False, False, True, True]


@given(st.integers(1, 6), st.floats(0, 600), st.integers(0, 30))
def test_clutch_band_consistent(period, clock, margin):
    r = shots.label_clutch(_df([period], [clock], [margin])).iloc[0]
    late = period >= 4 and clock <= 300
    expected = "none" if not late else next((f"<={b}" for b in (5, 6, 10) if margin <= b), "none")
    assert r["clutch_margin_band"] == expected
    assert bool(r["is_clutch"]) == (late and margin <= 5)


def test_chance_level_clutch_counts_reference_definition():
    df = pd.DataFrame({
        "chance_period": [4, 4, 3, 4, 5],
        "chance_start_clock": [300, 301, 100, 10, 0],
        "chance_margin": [5, 0, 0, 6, 10],
    })
    assert shots.chance_level_clutch_counts(df) == {5: 1, 6: 2, 10: 3}


def test_chance_level_clutch_counts_match_documented_numbers():
    """KIRO_CONTEXT.md section 5: 87/101/144 shots. Real data; skipped if absent."""
    import pytest
    from src import config
    if not config.MATCHES.exists():
        pytest.skip("no data")
    df, _, _ = shots.build_shot_table()
    assert len(df) == 1459
    assert shots.chance_level_clutch_counts(df) == {5: 87, 6: 101, 10: 144}

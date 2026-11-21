"""Dead-time and short-roster handling in loader.is_valid (R1.3, R1.4)."""
import pytest

from src.loader import is_valid


def _players(start, n=5):
    return [{"playerId": start + i, "xyz": [float(i), 1.0, 0.0], "speed": 1.0,
             "isDetected": 1, "predError": 0.1} for i in range(n)]


def _frame(home=5, away=5, ball=None):
    return {
        "frameIdx": 1, "period": 1, "gameClock": 100.0, "shotClock": 10.0,
        "homePlayers": _players(100, home),
        "awayPlayers": _players(200, away),
        "ball": {"xyz": [0.0, 0.0, 1.0]} if ball is None else ball,
    }


def test_valid_frame_accepted():
    assert is_valid(_frame()) == (True, None)


@pytest.mark.parametrize("mutate", [
    lambda f: f.update(homePlayers=[]),
    lambda f: f.update(awayPlayers=[]),
    lambda f: f.update(homePlayers=[], awayPlayers=[]),
    lambda f: f.update(ball={}),
])
def test_dead_time_rejected(mutate):
    f = _frame()
    mutate(f)
    assert is_valid(f) == (False, "dead_time")


@pytest.mark.parametrize("home,away", [(4, 5), (5, 4), (6, 5), (3, 3)])
def test_short_roster_rejected(home, away):
    assert is_valid(_frame(home, away)) == (False, "short_roster")

"""Hand-built frame tests for contest_angle, defender_between, closest_def_dist (R3.1).

Normalised orientation: offense attacks negative x, hoop at (-40.75, 0).
Shooter sits at (-30, 0), so the player->hoop vector points along -x.
"""
import math

import pytest

from src.features import player_features
from src.loader import Frame, PlayerPos

SHOOTER = 1


def _pp(i, x, y):
    return PlayerPos(i, x, y, 0.0, True, 0.0)


def _frame(defenders, shooter_xy=(-30.0, 0.0)):
    """Home on offense; extra defenders are parked far from the lane."""
    home = {SHOOTER: _pp(SHOOTER, *shooter_xy)}
    for k in range(2, 6):
        home[k] = _pp(k, 20.0, 10.0 * k)
    away = {100 + i: _pp(100 + i, x, y) for i, (x, y) in enumerate(defenders)}
    return Frame(1, 1, 100.0, 10.0, shooter_xy, home=home, away=away)


FAR = [(30.0, 20.0), (30.0, -20.0), (35.0, 25.0), (35.0, -25.0)]


def test_defender_between_player_and_hoop():
    f = player_features(_frame([(-35.0, 0.0)] + FAR), SHOOTER, "home")
    assert f["defender_between"] is True
    assert f["contest_angle"] == pytest.approx(0.0, abs=1e-6)
    assert f["closest_def_dist"] == pytest.approx(5.0)


def test_defender_behind_player_not_between():
    f = player_features(_frame([(-25.0, 0.0)] + FAR), SHOOTER, "home")
    assert f["defender_between"] is False
    assert f["contest_angle"] == pytest.approx(180.0, abs=1e-6)
    assert f["closest_def_dist"] == pytest.approx(5.0)


def test_defender_beside_player_is_perpendicular():
    f = player_features(_frame([(-30.0, 4.0)] + FAR), SHOOTER, "home")
    assert f["contest_angle"] == pytest.approx(90.0, abs=1e-6)
    assert f["defender_between"] is False
    assert f["closest_def_dist"] == pytest.approx(4.0)


def test_defender_in_front_but_outside_lane_not_between():
    f = player_features(_frame([(-35.0, 6.0)] + FAR), SHOOTER, "home")  # lane is 3 ft
    assert f["defender_between"] is False
    assert f["contest_angle"] == pytest.approx(math.degrees(math.atan2(6.0, 5.0)))


def test_defender_in_front_inside_lane_is_between():
    f = player_features(_frame([(-35.0, 2.0)] + FAR), SHOOTER, "home")
    assert f["defender_between"] is True


def test_defender_past_hoop_not_between():
    f = player_features(_frame([(-44.0, 0.0)] + FAR), SHOOTER, "home")
    assert f["defender_between"] is False


def test_no_defenders_close():
    f = player_features(_frame(FAR), SHOOTER, "home")
    assert f["defender_between"] is False
    expected = min(math.hypot(x + 30.0, y) for x, y in FAR)
    assert f["closest_def_dist"] == pytest.approx(expected)
    assert f["closest_def_dist"] > 40.0


def test_closest_def_dist_picks_minimum_and_contest_uses_nearest():
    # nearest (3 ft) is behind; a farther one (5 ft) is between.
    f = player_features(_frame([(-27.0, 0.0), (-35.0, 0.0)] + FAR), SHOOTER, "home")
    assert f["closest_def_dist"] == pytest.approx(3.0)
    assert f["contest_angle"] == pytest.approx(180.0, abs=1e-6)
    assert f["defender_between"] is True

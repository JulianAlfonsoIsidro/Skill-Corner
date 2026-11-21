from src import features
from src.features import FEATURE_NAMES, FORBIDDEN_FIELDS, player_features
from src.loader import Frame, PlayerPos


def _pp(i, x, y):
    return PlayerPos(i, x, y, 0.0, True, 0.0)


def test_feature_names_have_no_shooter_only_fields():
    lowered = [n.lower() for n in FEATURE_NAMES]
    for bad in FORBIDDEN_FIELDS:
        assert bad.lower() not in lowered
    assert len(FEATURE_NAMES) == len(set(FEATURE_NAMES)) == 6


def test_player_features_keys_and_values():
    home = {i: _pp(i, -20.0 + i, 30.0) for i in range(1, 5)}
    home[0] = _pp(0, -30.0, 0.0)  # 10.75 ft from hoop (-40.75, 0) on axis
    away = {10 + i: _pp(10 + i, 0.0, 20.0 + i) for i in range(4)}
    away[20] = _pp(20, -35.0, 0.0)  # between shooter and hoop
    fr = Frame(1, 1, 100.0, 10.0, (-30.0, 0.0), home=home, away=away)
    f = player_features(fr, 0, "home")
    assert set(f) == set(FEATURE_NAMES)
    assert abs(f["dist_to_hoop"] - 10.75) < 1e-9
    assert f["shot_angle"] == 0.0
    assert f["is_three"] is False
    assert abs(f["closest_def_dist"] - 5.0) < 1e-9
    assert f["contest_angle"] < 1e-6
    assert f["defender_between"] is True
    # same function works for away-side offense
    assert player_features(fr, 20, False)["dist_to_hoop"] == 5.75

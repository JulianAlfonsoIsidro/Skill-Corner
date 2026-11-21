"""Position-only features for any offensive player (shooter or teammate).

Operates on a NORMALISED frame (offense attacks -x, see loader.normalise_frame).
Uses tracking positions only: never dribblesBefore, shotType, complexShotType,
releaseTime or catchAndShoot (R3.2). One code path for shooters and teammates (R3.4).
"""
from __future__ import annotations

import math

from . import config
from .loader import Frame

FEATURE_NAMES = [
    "dist_to_hoop",
    "shot_angle",
    "is_three",
    "closest_def_dist",
    "contest_angle",
    "defender_between",
]

FORBIDDEN_FIELDS = ("dribblesBefore", "shotType", "complexShotType", "releaseTime", "catchAndShoot")


def _is_home(offense_team) -> bool:
    """Accept 'home'/'away' or a bool is_home flag (shots table `off_is_home`)."""
    if isinstance(offense_team, str):
        if offense_team not in ("home", "away"):
            raise ValueError(f"offense_team must be 'home' or 'away', got {offense_team!r}")
        return offense_team == "home"
    return bool(offense_team)


def is_three_at(x: float, y: float, hoop_xy=config.HOOP_XY) -> bool:
    dx, dy = x - hoop_xy[0], y - hoop_xy[1]
    return abs(dy) >= config.THREE_CORNER_Y_FT or math.hypot(dx, dy) >= config.THREE_ARC_RADIUS_FT


def player_features(frame: Frame, player_id: int, offense_team, hoop_xy=config.HOOP_XY) -> dict:
    """Features for `player_id` on the offense.

    offense_team: 'home'/'away' or is_home bool. The player must be on that side.
    Returns a dict keyed by FEATURE_NAMES.
    """
    home = _is_home(offense_team)
    off, dfn = (frame.home, frame.away) if home else (frame.away, frame.home)
    if player_id not in off:
        raise KeyError(f"player {player_id} is not on the offensive side of frame {frame.frame_idx}")
    if not dfn:
        raise ValueError("no defenders in frame")
    p = off[player_id]
    hx, hy = hoop_xy
    dx, dy = p.x - hx, p.y - hy
    dist = math.hypot(dx, dy)
    # angle from hoop axis (+x from the hoop into the court), 0..90+ degrees
    shot_angle = math.degrees(math.atan2(abs(dy), dx))

    nearest, closest = None, float("inf")
    for d in dfn.values():
        dd = math.hypot(d.x - p.x, d.y - p.y)
        if dd < closest:
            nearest, closest = d, dd

    # angle between player->hoop and player->nearest defender
    v_h = (hx - p.x, hy - p.y)
    v_d = (nearest.x - p.x, nearest.y - p.y)
    n_h, n_d = math.hypot(*v_h), math.hypot(*v_d)
    if n_h == 0 or n_d == 0:
        contest = 0.0
    else:
        c = (v_h[0] * v_d[0] + v_h[1] * v_d[1]) / (n_h * n_d)
        contest = math.degrees(math.acos(max(-1.0, min(1.0, c))))

    # any defender inside the player->hoop lane, projected strictly between them
    between = False
    seg2 = v_h[0] ** 2 + v_h[1] ** 2
    if seg2 > 0:
        for d in dfn.values():
            wx, wy = d.x - p.x, d.y - p.y
            t = (wx * v_h[0] + wy * v_h[1]) / seg2
            if 0.0 < t < 1.0:
                perp = abs(wx * v_h[1] - wy * v_h[0]) / math.sqrt(seg2)
                if perp <= config.BETWEEN_LANE_FT:
                    between = True
                    break

    return {
        "dist_to_hoop": dist,
        "shot_angle": shot_angle,
        "is_three": is_three_at(p.x, p.y, hoop_xy),
        "closest_def_dist": closest,
        "contest_angle": contest,
        "defender_between": between,
    }

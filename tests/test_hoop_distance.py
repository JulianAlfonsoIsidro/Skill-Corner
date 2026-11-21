"""Regression: the offensive hoop is (-40.75, 0) in the normalised shots.location frame.

Task 4.3 showed shots.distance == sqrt((x + 40.75)^2 + y^2) exactly; -41.75 was wrong.
"""
import math

import pytest

from src import config, loader, shots


def test_hoop_constant():
    assert config.HOOP_XY == (-40.75, 0.0)


@pytest.mark.skipif(not config.MATCHES.exists(), reason="no data")
def test_location_distance_matches_hoop_all_shots():
    n, bad = 0, []
    for gid in shots.game_ids():
        for s in loader.load_events(gid)["shots"]:
            if not s.get("location") or s.get("distance") is None:
                continue
            x, y = s["location"][0], s["location"][1]
            d = math.sqrt((x + 40.75) ** 2 + y ** 2)
            n += 1
            if abs(d - s["distance"]) > 0.1:
                bad.append((gid, s["id"], round(d, 3), s["distance"]))
    assert n > 1400
    assert not bad, f"{len(bad)} shots off by > 0.1 ft: {bad[:10]}"

from src.sanity_review import _seg_dist


def test_seg_dist_perpendicular_and_endpoint():
    assert _seg_dist((0, 0), (10, 0), (5, 3)) == 3.0
    assert _seg_dist((0, 0), (10, 0), (13, 4)) == 5.0  # clamps to endpoint
    assert _seg_dist((1, 1), (1, 1), (4, 5)) == 5.0    # degenerate segment

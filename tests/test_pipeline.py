"""Export builders, schema validation and atomic swap (R7.1-R7.5, R8)."""
import json

import numpy as np
import pandas as pd
import pytest

from src import pipeline, stats


def _shot_df():
    rows = []
    for gid in (1, 2):  # same raw shot id in two games -> uid must still be unique
        rows.append({
            "game_id": gid, "shot_id": 7, "chance_id": 3, "period": 4, "game_clock": 120.0,
            "shot_clock": float("nan"), "shooter_id": 101, "team_id": 5, "loc_x": -30.0,
            "loc_y": 2.0, "three": True, "outcome": False, "margin": 3, "is_clutch": True,
            "clutch_margin_band": "<=5",
        })
    return pd.DataFrame(rows)


def _regret_rows():
    out = []
    for gid in (1, 2):
        out.append({
            "game_id": gid, "shot_id": 7, "taken_quality": np.float64(40.0),
            "predicted_taken_quality": 38.0, "best_available_quality": 55.0,
            "regret": 15.0, "regret_raw": 15.0, "best_alt_player_id": 102,
            "pass_reachable": {101: True, 102: True, 103: False},
            "regret_interval_90": [12.0, 18.0], "regret_interval_95": [10.0, 20.0],
            "probability_positive_regret": 0.95, "uncertainty_draws": 2000,
            "offense": [
                {"player_id": 101, "x": -30.0, "y": 2.0, "quality": 40.0, "is_shooter": True, "reachable": True,
                 "predicted_quality": 38.0, "quality_interval_90": [30.0, 46.0], "quality_interval_95": [25.0, 50.0],
                 "probability_beats_taken": None, "probability_best_available": 0.05},
                {"player_id": 102, "x": -25.0, "y": 8.0, "quality": 55.0, "is_shooter": False, "reachable": True,
                 "predicted_quality": 55.0, "quality_interval_90": [47.0, 63.0], "quality_interval_95": [42.0, 68.0],
                 "probability_beats_taken": 0.98, "probability_best_available": 0.94},
                {"player_id": 103, "x": -20.0, "y": -8.0, "quality": None, "is_shooter": False, "reachable": False,
                 "predicted_quality": None, "quality_interval_90": None, "quality_interval_95": None,
                 "probability_beats_taken": None, "probability_best_available": None},
            ],
            "defense": [{"player_id": 201, "x": -28.0, "y": 3.0}],
            "ball": [-30.0, 2.0], "hoop": [-40.75, 0.0],
        })
    return out


def _summary():
    rng = np.random.default_rng(0)
    n = 80
    df = pd.DataFrame({"regret": rng.random(n) * 10, "regret_pred": rng.random(n) * 10})
    for b in pipeline.BANDS:
        df[f"clutch_{b}"] = rng.random(n) < 0.3
    lane = {"3": {"lane_radius": 3.0, "n_shots": n, "mean_regret": 1.0, "share_regret_gt0": 0.5,
                  "clutch": stats.margin_band_sensitivity(df, n=5000)}}
    metrics = {"mae": 1.0, "rmse": 2.0, "r2": 0.4, "folds": 5}
    return pipeline.build_summary([{"stage": "all shots", "n": n}], metrics, None, df, lane, 5000)


def test_shot_rows_unique_ids_and_native_types():
    rows = pipeline.build_shot_rows(_regret_rows(), _shot_df())
    assert [r["shot_id"] for r in rows] == ["1_7", "2_7"]
    r = rows[0]
    assert r["shot_clock"] is None and r["location"] == [-30.0, 2.0]
    assert r["pass_reachable"] is True and r["margin"] == 3
    assert r["regret_interval_90"] == [12.0, 18.0]
    assert r["probability_positive_regret"] == 0.95
    json.dumps(rows, allow_nan=False)  # no numpy / NaN left


def test_frame_docs_keyed_by_uid():
    docs = pipeline.build_frame_docs(_regret_rows())
    assert set(docs) == {"1_7", "2_7"}
    assert docs["1_7"]["hoop"] == [-40.75, 0.0]
    assert docs["1_7"]["offense"][1]["quality_interval_90"] == [47.0, 63.0]


def test_valid_exports_pass_and_written(tmp_path):
    shots = pipeline.build_shot_rows(_regret_rows(), _shot_df())
    out = pipeline.write_exports(shots, pipeline.build_frame_docs(_regret_rows()),
                                 _summary(), tmp_path / "exports")
    assert (out / "shots_regret.json").exists() and (out / "summary.json").exists()
    assert (out / "frames" / "1_7.json").exists()
    assert not (tmp_path / "exports.tmp").exists() and not (tmp_path / "exports.old").exists()
    assert len(json.loads((out / "shots_regret.json").read_text())) == 2


def test_validation_failure_leaves_old_exports_intact(tmp_path):
    exp = tmp_path / "exports"
    exp.mkdir()
    (exp / "shots_regret.json").write_text("OLD", encoding="utf-8")
    shots = pipeline.build_shot_rows(_regret_rows(), _shot_df())
    shots[0]["regret"] = -1.0  # violates schema minimum 0
    with pytest.raises(pipeline.ExportValidationError):
        pipeline.write_exports(shots, pipeline.build_frame_docs(_regret_rows()), _summary(), exp)
    assert (exp / "shots_regret.json").read_text() == "OLD"
    assert not (tmp_path / "exports.tmp").exists()


def test_bad_frame_or_summary_rejected(tmp_path):
    shots = pipeline.build_shot_rows(_regret_rows(), _shot_df())
    docs = pipeline.build_frame_docs(_regret_rows())
    docs["1_7"].pop("hoop")
    with pytest.raises(pipeline.ExportValidationError):
        pipeline.validate_exports(shots, docs, _summary())
    s = _summary()
    s.pop("params")
    with pytest.raises(pipeline.ExportValidationError):
        pipeline.validate_exports(shots, pipeline.build_frame_docs(_regret_rows()), s)


def test_duplicate_shot_ids_rejected():
    shots = pipeline.build_shot_rows(_regret_rows(), _shot_df())
    shots[1]["shot_id"] = shots[0]["shot_id"]
    with pytest.raises(pipeline.ExportValidationError):
        pipeline.validate_exports(shots, pipeline.build_frame_docs(_regret_rows()), _summary())


def test_swap_replaces_old_exports(tmp_path):
    exp = tmp_path / "exports"
    exp.mkdir()
    (exp / "stale.json").write_text("x", encoding="utf-8")
    shots = pipeline.build_shot_rows(_regret_rows(), _shot_df())
    pipeline.write_exports(shots, pipeline.build_frame_docs(_regret_rows()), _summary(), exp)
    assert not (exp / "stale.json").exists() and (exp / "summary.json").exists()

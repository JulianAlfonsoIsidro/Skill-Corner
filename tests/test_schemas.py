"""Schema tests for the A -> B export contract (R7.1-R7.5)."""
import copy
import json
from pathlib import Path

import pytest
from jsonschema import Draft7Validator, ValidationError, validate

SCHEMAS = Path(__file__).resolve().parent.parent / "schemas"


def _schema(name):
    return json.loads((SCHEMAS / name).read_text(encoding="utf-8"))


def _ok(name, doc):
    validate(doc, _schema(name), cls=Draft7Validator)


def _bad(name, doc):
    with pytest.raises(ValidationError):
        validate(doc, _schema(name), cls=Draft7Validator)


def _row():
    return {
        "shot_id": "114086_12", "game_id": 114086, "chance_id": 7, "period": 4,
        "game_clock": 120.5, "shot_clock": 8.2, "shooter_id": 101, "team_id": 5,
        "location": [-30.1, 4.2], "three": True, "outcome": False,
        "taken_quality": 0.4, "best_available_quality": 0.9, "regret": 0.5,
        "best_alt_player_id": 102, "pass_reachable": True, "margin": 3,
        "is_clutch": True, "clutch_margin_band": "<=5",
        "regret_raw": 0.5, "predicted_taken_quality": 0.45,
        "regret_interval_90": [0.2, 0.8], "regret_interval_95": [0.1, 0.9],
        "probability_positive_regret": 0.7, "uncertainty_draws": 2000,
    }


def _frame():
    return {
        "offense": [
            {"player_id": 101, "x": -30.0, "y": 4.0, "quality": 0.4, "is_shooter": True, "reachable": True,
             "predicted_quality": 0.45, "quality_interval_90": [0.3, 0.6],
             "quality_interval_95": [0.2, 0.7], "probability_beats_taken": None,
             "probability_best_available": 0.7},
            {"player_id": 102, "x": -25.0, "y": -8.0, "quality": None, "is_shooter": False, "reachable": False,
             "predicted_quality": None, "quality_interval_90": None, "quality_interval_95": None,
             "probability_beats_taken": None, "probability_best_available": None},
        ],
        "defense": [{"player_id": 201, "x": -28.0, "y": 3.0}],
        "ball": [-30.0, 4.0],
        "hoop": [-41.75, 0.0],
    }


def _cell():
    return {
        "n_clutch": 30, "n_non_clutch": 900, "mean_clutch": 0.1, "ci_clutch": [0.05, 0.15],
        "mean_non_clutch": 0.09, "ci_non_clutch": [0.08, 0.1], "diff": 0.01,
        "ci_diff": [-0.04, 0.06], "perm_p": 0.7,
        "share_regret_gt0_clutch": 0.5, "share_regret_gt0_non_clutch": 0.4,
        "share_regret_gt10_clutch": 0.0, "share_regret_gt10_non_clutch": 0.0,
    }


def _summary():
    table = {b: _cell() for b in ("5", "6", "10")}
    return {
        "funnel": [{"stage": "all shots", "n": 1459}, {"stage": "location present", "n": 1433}],
        "model": {
            "mae": 0.1, "rmse": 0.15, "r2": 0.4, "folds": 5,
            "uncertainty": {
                "method": "game-disjoint held-out absolute-residual intervals",
                "calibration_games": 10, "calibration_shots": 1000, "regret_draws": 2000,
                "calibration_population": "held-out observed shooter shots",
                "counterfactual_transferability": "not validated for hypothetical teammate positions",
                "regret_interval_validation": "model-based residual bootstrap; no observed counterfactual target",
                "regret_residual_sampling": "independent across candidate players (approximation)",
                "quality_bounds": [0.0, 100.0],
                "coverage": {
                    "90": {"nominal_coverage": 0.9, "observed_coverage": 0.9, "mean_width": 20.0},
                    "95": {"nominal_coverage": 0.95, "observed_coverage": 0.95, "mean_width": 25.0},
                },
            },
        },
        "clutch": table,
        "sensitivity": {
            "margin_bands": copy.deepcopy(table),
            "lane_radius": {
                "3": {"lane_radius": 3.0, "n_shots": 1400, "mean_regret": 0.1,
                      "share_regret_gt0": 0.5, "clutch": copy.deepcopy(table)},
            },
        },
        "params": {"lane_radius": 3.0, "pred_error_max": 2.0, "max_pass_dist": 50.0, "seed": 42},
    }


# ---- shots ----
def test_shots_good():
    r2 = _row()
    r2.update(shot_id="114086_13", location=None, shot_clock=None, is_clutch=False,
              clutch_margin_band="none", predicted_taken_quality=None)
    _ok("shots_regret.schema.json", [_row(), r2])


@pytest.mark.parametrize("mutate", [
    lambda r: r.pop("regret_raw"),
    lambda r: r.pop("shot_id"),
    lambda r: r.update(regret=-0.1),
    lambda r: r.update(location=[1.0]),
    lambda r: r.update(is_clutch="yes"),
    lambda r: r.update(clutch_margin_band="<=7"),
    lambda r: r.update(period=0),
])
def test_shots_bad(mutate):
    r = _row()
    mutate(r)
    _bad("shots_regret.schema.json", [r])


def test_shots_must_be_array():
    _bad("shots_regret.schema.json", _row())


# ---- frame ----
def test_frame_good():
    _ok("frame.schema.json", _frame())


@pytest.mark.parametrize("mutate", [
    lambda f: f.pop("hoop"),
    lambda f: f.update(ball=[1.0, 2.0, 3.0]),
    lambda f: f["offense"][0].pop("reachable"),
    lambda f: f["defense"][0].update(x="left"),
    lambda f: f.update(offense=[]),
])
def test_frame_bad(mutate):
    f = _frame()
    mutate(f)
    _bad("frame.schema.json", f)


# ---- summary ----
def test_summary_good():
    _ok("summary.schema.json", _summary())


def test_summary_accepts_null_for_empty_group():
    s = _summary()
    s["clutch"]["5"].update(n_clutch=0, mean_clutch=None, ci_clutch=[None, None],
                            diff=None, ci_diff=[None, None], perm_p=None,
                            share_regret_gt0_clutch=None)
    _ok("summary.schema.json", s)


@pytest.mark.parametrize("mutate", [
    lambda s: s.pop("params"),
    lambda s: s["clutch"].pop("6"),
    lambda s: s["clutch"]["5"].pop("share_regret_gt10_clutch"),
    lambda s: s["clutch"]["5"].update(ci_diff=[0.0]),
    lambda s: s["clutch"]["5"].update(perm_p=1.5),
    lambda s: s["model"].pop("r2"),
    lambda s: s["sensitivity"]["lane_radius"]["3"].pop("clutch"),
    lambda s: s["sensitivity"].pop("margin_bands"),
    lambda s: s["funnel"][0].update(n=-1),
])
def test_summary_bad(mutate):
    s = _summary()
    mutate(s)
    _bad("summary.schema.json", s)


def test_schemas_are_valid_draft7():
    for name in ("shots_regret.schema.json", "frame.schema.json", "summary.schema.json"):
        Draft7Validator.check_schema(_schema(name))

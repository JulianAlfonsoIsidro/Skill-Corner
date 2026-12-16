"""Counterfactual regret: tracking-quality gate (R2.4), reachability, scoring."""
from __future__ import annotations

from dataclasses import dataclass, field

from . import config, loader
from .loader import Frame


@dataclass
class GateCounters:
    """Funnel counters for the R2.4 detection / predError gate."""
    shots_seen: int = 0
    shots_dropped_shooter_not_detected: int = 0
    shots_dropped_shooter_pred_error: int = 0
    shots_dropped_shooter_missing: int = 0
    teammates_skipped_not_detected: int = 0
    teammates_skipped_pred_error: int = 0

    @property
    def shots_dropped_shooter(self) -> int:
        return (self.shots_dropped_shooter_not_detected
                + self.shots_dropped_shooter_pred_error
                + self.shots_dropped_shooter_missing)

    @property
    def teammates_skipped(self) -> int:
        return self.teammates_skipped_not_detected + self.teammates_skipped_pred_error

    def funnel(self) -> list[dict]:
        return [
            {"stage": "drop: shooter_not_detected", "n": self.shots_dropped_shooter_not_detected},
            {"stage": "drop: shooter_pred_error", "n": self.shots_dropped_shooter_pred_error},
            {"stage": "drop: shooter_not_in_frame", "n": self.shots_dropped_shooter_missing},
            {"stage": "teammates skipped: not_detected", "n": self.teammates_skipped_not_detected},
            {"stage": "teammates skipped: pred_error", "n": self.teammates_skipped_pred_error},
        ]


def pass_reachable(ball_xy, teammate_xy, defenders_xy,
                   lane_radius: float = config.LANE_RADIUS,
                   max_pass_dist: float = config.MAX_PASS_DIST) -> bool:
    """R5.3 pass-lane gate for a teammate (the shooter is always reachable; caller handles it).

    Reachable if the ball->teammate segment is no longer than ``max_pass_dist`` and no
    defender lies within ``lane_radius`` of the segment with projection parameter t
    strictly in (0, 1). Defenders behind the passer or beyond the receiver never block.
    """
    bx, by = ball_xy
    dx, dy = teammate_xy[0] - bx, teammate_xy[1] - by
    seg2 = dx * dx + dy * dy
    if seg2 ** 0.5 > max_pass_dist:
        return False
    if seg2 == 0.0:  # zero-length pass: no lane to block
        return True
    for ox, oy in defenders_xy:
        t = ((ox - bx) * dx + (oy - by) * dy) / seg2
        if not (0.0 < t < 1.0):
            continue
        px, py = bx + t * dx, by + t * dy
        if ((ox - px) ** 2 + (oy - py) ** 2) ** 0.5 <= lane_radius:
            return False
    return True


@dataclass
class GateResult:
    shot_kept: bool
    scorable: list[int] = field(default_factory=list)  # teammate ids allowed (shooter excluded)
    skipped: dict[int, str] = field(default_factory=dict)  # teammate id -> reason
    drop_reason: str | None = None


def tracking_gate(frame: Frame, offense_is_home: bool, shooter_id: int,
                  counters: GateCounters | None = None,
                  pred_error_max: float = config.PRED_ERROR_MAX) -> GateResult:
    """Decide per offensive player whether counterfactual scoring is allowed.

    Shooter failing the check drops the shot; a failing teammate is skipped.
    Works on raw or normalised frames (only tracking quality is read).
    """
    c = counters if counters is not None else GateCounters()
    c.shots_seen += 1
    side = frame.home if offense_is_home else frame.away

    shooter = side.get(shooter_id)
    if shooter is None:
        c.shots_dropped_shooter_missing += 1
        return GateResult(False, drop_reason="shooter_not_in_frame")
    bad = loader.tracking_status(shooter, pred_error_max)
    if bad is not None:
        if bad == "not_detected":
            c.shots_dropped_shooter_not_detected += 1
        else:
            c.shots_dropped_shooter_pred_error += 1
        return GateResult(False, drop_reason=f"shooter_{bad}")

    res = GateResult(True)
    for pid, p in side.items():
        if pid == shooter_id:
            continue
        bad = loader.tracking_status(p, pred_error_max)
        if bad is None:
            res.scorable.append(pid)
            continue
        res.skipped[pid] = bad
        if bad == "not_detected":
            c.teammates_skipped_not_detected += 1
        else:
            c.teammates_skipped_pred_error += 1
    return res


# ---------------------------------------------------------------------------
# Counterfactual scoring (R5.1, R5.2, R5.4, R5.5, R5.6, R4.6, R7.6)
#
# Clipping choice (R5.5): the headline `regret` is clipped below at 0,
# regret = max(0, best_available_quality - taken_quality); the unclipped value is
# exported as `regret_raw`. best_available includes the shooter at real shotQuality, so
# regret_raw >= 0 by construction in the headline variant and the clip is a no-op there.
# The same holds for the sensitivity variant `regret_pred` (shooter at predicted quality).
# The clip is kept explicit so the metric stays non-negative if the baseline changes.
# ---------------------------------------------------------------------------
import math as _math
import zlib as _zlib

from . import features as _features
from . import uncertainty as _uncertainty


def _canon(pid, aliases):
    return int(aliases.get(int(pid), int(pid))) if aliases is not None else int(pid)


def score_shot(nframe: Frame, offense_is_home: bool, shooter_id: int, taken_quality: float,
               predict_fn, aliases: dict[int, int] | None = None,
               counters: GateCounters | None = None,
               pred_error_max: float = config.PRED_ERROR_MAX,
               lane_radius: float = config.LANE_RADIUS,
               max_pass_dist: float = config.MAX_PASS_DIST,
               hoop_xy=config.HOOP_XY,
               calibration_residuals=None,
               uncertainty_draws: int = _uncertainty.DEFAULT_DRAWS,
               uncertainty_seed: int = config.SEED) -> dict | None:
    """Score the 5 offensive players on a NORMALISED release frame.

    predict_fn: list[dict of FEATURE_NAMES] -> sequence of predicted qualities (it must be
    the model that did not see this shot's game, R4.6). Returns None if the shooter fails
    the tracking gate. Otherwise a dict with the shot-level regret fields plus `offense`,
    `defense`, `ball`, `hoop` for the frame export. Ids are canonical (R7.6); lookups use
    the raw ids from the frame.

    Teammates failing the tracking gate or not pass-reachable are not options
    (reachable=False). The shooter is always reachable and is valued at the real
    shotQuality in the headline; the sensitivity variant uses the shooter's predicted
    quality as baseline and in the max.
    """
    gate = tracking_gate(nframe, offense_is_home, shooter_id, counters, pred_error_max)
    if not gate.shot_kept:
        return None
    off = nframe.home if offense_is_home else nframe.away
    dfn = nframe.away if offense_is_home else nframe.home
    defenders_xy = [(d.x, d.y) for d in dfn.values()]

    reach: dict[int, bool] = {shooter_id: True}
    for pid in off:
        if pid == shooter_id:
            continue
        if pid in gate.scorable:
            reach[pid] = pass_reachable(nframe.ball_xy, (off[pid].x, off[pid].y), defenders_xy,
                                        lane_radius, max_pass_dist)
        else:
            reach[pid] = False

    scored = [pid for pid in off if reach[pid]]  # shooter + reachable teammates
    feats = [_features.player_features(nframe, pid, offense_is_home, hoop_xy) for pid in scored]
    preds = dict(zip(scored, (float(v) for v in predict_fn(feats))))
    pred_taken = preds[shooter_id]

    # best available: shooter at real quality, teammates at predicted quality; ties go to shooter
    best_q, best_pid = float(taken_quality), shooter_id
    for pid in scored:
        if pid != shooter_id and preds[pid] > best_q:
            best_q, best_pid = preds[pid], pid
    # sensitivity: shooter at predicted quality as well
    best_q_pred, best_pid_pred = pred_taken, shooter_id
    for pid in scored:
        if pid != shooter_id and preds[pid] > best_q_pred:
            best_q_pred, best_pid_pred = preds[pid], pid

    regret_raw = best_q - float(taken_quality)
    regret_raw_pred = best_q_pred - pred_taken

    quality_intervals = {}
    if calibration_residuals is not None:
        for pid in scored:
            quality_intervals[pid] = {
                "quality_interval_90": _uncertainty.prediction_interval(
                    preds[pid], calibration_residuals, 0.90),
                "quality_interval_95": _uncertainty.prediction_interval(
                    preds[pid], calibration_residuals, 0.95),
            }

    teammate_predictions = {pid: preds[pid] for pid in scored if pid != shooter_id}
    shot_uncertainty = None
    if calibration_residuals is not None:
        shot_uncertainty = _uncertainty.regret_uncertainty(
            float(taken_quality), teammate_predictions, calibration_residuals,
            uncertainty_draws, uncertainty_seed)

    offense = []
    for pid, p in off.items():
        if pid == shooter_id:
            q = float(taken_quality)
        else:
            q = preds.get(pid)  # None when not scored
        player = {"player_id": _canon(pid, aliases), "x": p.x, "y": p.y, "quality": q,
                  "is_shooter": pid == shooter_id, "reachable": bool(reach[pid])}
        player["predicted_quality"] = preds.get(pid)
        player.update(quality_intervals.get(pid, {}))
        player["probability_beats_taken"] = (
            shot_uncertainty["probability_beats_taken"].get(pid) if shot_uncertainty else None)
        if shot_uncertainty is None:
            player["probability_best_available"] = None
        elif pid == shooter_id:
            player["probability_best_available"] = shot_uncertainty["shooter_probability_best"]
        else:
            player["probability_best_available"] = shot_uncertainty[
                "probability_best_available"].get(pid)
        offense.append(player)
    defense = [{"player_id": _canon(pid, aliases), "x": d.x, "y": d.y} for pid, d in dfn.items()]
    result = {
        "taken_quality": float(taken_quality),
        "predicted_taken_quality": pred_taken,
        "best_available_quality": best_q,
        "regret": max(0.0, regret_raw),
        "regret_raw": regret_raw,
        "best_alt_player_id": _canon(best_pid, aliases),
        "best_available_quality_pred": best_q_pred,
        "regret_pred": max(0.0, regret_raw_pred),
        "regret_raw_pred": regret_raw_pred,
        "best_alt_player_id_pred": _canon(best_pid_pred, aliases),
        "pass_reachable": {_canon(pid, aliases): bool(v) for pid, v in reach.items()},
        "offense": offense, "defense": defense,
        "ball": [nframe.ball_xy[0], nframe.ball_xy[1]], "hoop": [hoop_xy[0], hoop_xy[1]],
    }
    if shot_uncertainty is not None:
        result.update({
            "regret_interval_90": shot_uncertainty["regret_interval_90"],
            "regret_interval_95": shot_uncertainty["regret_interval_95"],
            "probability_positive_regret": shot_uncertainty["probability_positive_regret"],
            "uncertainty_draws": shot_uncertainty["draws"],
        })
    return result


def regret_for_game(game_df, frames: dict, flips: dict, predict_fn, aliases=None,
                    counters: GateCounters | None = None, **kw) -> tuple[list[dict], dict]:
    """Regret rows for one game's candidate shots (shot_df rows already filtered).

    frames: start_frame -> (Frame | None, reason); flips: loader.attack_flip_map output.
    Returns (rows, drops) with drops keyed by reason code. Each row has shot_id, game_id
    and the score_shot fields.
    """
    rows, drops = [], {}
    for r in game_df.itertuples(index=False):
        frame, reason = frames.get(r.start_frame, (None, "missing"))
        if frame is None:
            drops[reason] = drops.get(reason, 0) + 1
            continue
        score_kw = dict(kw)
        if "uncertainty_seed" in score_kw:
            score_kw["uncertainty_seed"] += _zlib.crc32(str(r.shot_id).encode("utf-8"))
        nf = loader.normalised_frame_for_shot(
            frame, {"offTeamId": r.event_off_team_id, "period": r.period}, flips)
        res = score_shot(nf, bool(r.off_is_home), r.shooter_id_raw, r.shot_quality,
                         predict_fn, aliases, counters, **score_kw)
        if res is None:
            reason = "shooter_gate"
            drops[reason] = drops.get(reason, 0) + 1
            continue
        rows.append({"shot_id": r.shot_id, "game_id": r.game_id, **res})
    return rows, drops


def run_regret(shot_df=None, game_models: dict | None = None, final_model=None,
               counters: GateCounters | None = None,
               calibration_residuals: dict | None = None, **kw):
    """Score every kept shot. Returns (rows, drops, counters).

    game_models: {game_id: fold model that did not see that game} (R4.6); games absent
    from it use final_model. If both are None, they are trained here.
    """
    import pandas as pd  # noqa: F401
    from . import model as model_mod, shots, training_table

    if shot_df is None:
        shot_df, _, _ = shots.build_shot_table()
    if game_models is None and final_model is None:
        table, _ = training_table.build_training_table(shot_df)
        _, _, game_models = model_mod.cross_validate_with_models(table)
        final_model = model_mod.fit_final(table)
    game_models = game_models or {}
    aliases = shots.load_aliases()
    counters = counters if counters is not None else GateCounters()
    cand, _ = training_table.select_candidates(shot_df)

    all_rows: list[dict] = []
    totals: dict[str, int] = {}
    for gid, g in cand.groupby("game_id", sort=True):
        m = game_models.get(gid, final_model)
        if m is None:
            raise ValueError(f"no model for game {gid}")
        game_kw = dict(kw)
        if calibration_residuals is not None:
            residuals = calibration_residuals.get(gid)
            if residuals is None:
                raise ValueError(f"no uncertainty calibration residuals available for game {gid}")
            game_kw["calibration_residuals"] = residuals
            game_kw["uncertainty_seed"] = config.SEED + int(gid)
        ev = loader.load_events(gid)
        frames = loader.get_frames(gid, {s["startFrame"] for s in ev["shots"]} | set(g["start_frame"]))
        flips = loader.attack_flip_map(gid, shots=ev["shots"], frames=frames)
        rows, drops = regret_for_game(
            g, frames, flips, lambda fs, m=m: model_mod.predict(m, fs), aliases, counters, **game_kw)
        all_rows.extend(rows)
        for k, v in drops.items():
            totals[k] = totals.get(k, 0) + v
    return all_rows, totals, counters


if __name__ == "__main__":
    import logging
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    rows, drops, cnt = run_regret()
    import numpy as np
    rg = np.array([r["regret"] for r in rows])
    raw = np.array([r["regret_raw"] for r in rows])
    rp = np.array([r["regret_pred"] for r in rows])
    print("n shots:", len(rows), "drops:", drops)
    print("share regret>0: %.3f  mean regret: %.4f  mean raw: %.4f  min raw: %.4f"
          % ((rg > 0).mean(), rg.mean(), raw.mean(), raw.min()))
    print("sensitivity (pred baseline): share>0 %.3f mean %.4f" % ((rp > 0).mean(), rp.mean()))
    print("teammates skipped by gate:", cnt.teammates_skipped, "| shooter drops:", cnt.shots_dropped_shooter)
    print("share of shots with >=1 reachable teammate: %.3f" % np.mean(
        [sum(v for k, v in r["pass_reachable"].items()) > 1 for r in rows]))

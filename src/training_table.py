"""Training table: shooter features at release -> shotQuality (R2.3, R3.4, R4.1).

One row per usable, non-fouled shot with non-null shotQuality whose release frame is
valid and whose shooter is well tracked. Frames are normalised (offense attacks -x)
before features are computed, using the same `player_features` path as teammates.
"""
from __future__ import annotations

import logging

import pandas as pd

from . import config, loader, shots
from .features import FEATURE_NAMES, player_features

log = logging.getLogger(__name__)

ID_COLS = ["game_id", "shot_id"]
TARGET = "shotQuality"
COLUMNS = ID_COLS + FEATURE_NAMES + [TARGET]


def select_candidates(df: pd.DataFrame) -> tuple[pd.DataFrame, list[dict]]:
    """Apply usable / not fouled / shotQuality filters; return (rows, funnel entries)."""
    funnel = [{"stage": "all shots", "n": len(df)}]
    cur = df[df["usable"]]
    funnel.append({"stage": "usable chance", "n": len(cur)})
    cur = cur[~cur["fouled"]]
    funnel.append({"stage": "not fouled", "n": len(cur)})
    funnel.append({"stage": "drop: null shotQuality", "n": int(cur["shot_quality"].isna().sum())})
    cur = cur[cur["shot_quality"].notna()]
    funnel.append({"stage": "shotQuality present", "n": len(cur)})
    return cur, funnel


def rows_for_game(game_df: pd.DataFrame, frames: dict, flips: dict,
                  pred_error_max: float = config.PRED_ERROR_MAX) -> tuple[list[dict], dict]:
    """Feature rows for one game's candidate shots.

    frames: start_frame -> (Frame | None, reason). flips: loader.attack_flip_map output.
    Returns (rows, drop_counts) where drop_counts keys are reason codes.
    """
    rows: list[dict] = []
    drops: dict[str, int] = {}

    def drop(reason):
        drops[reason] = drops.get(reason, 0) + 1

    for r in game_df.itertuples(index=False):
        frame, reason = frames.get(r.start_frame, (None, "missing"))
        if frame is None:
            drop(reason)
            continue
        shooter = frame.all_players().get(r.shooter_id_raw)
        side = frame.home if r.off_is_home else frame.away
        if shooter is None or r.shooter_id_raw not in side:
            drop("shooter_not_in_frame")
            continue
        if loader.tracking_status(shooter, pred_error_max) is not None:
            drop("shooter_not_detected_or_pred_error")
            continue
        nf = loader.normalised_frame_for_shot(
            frame, {"offTeamId": r.event_off_team_id, "period": r.period}, flips)
        feats = player_features(nf, r.shooter_id_raw, bool(r.off_is_home))
        rows.append({"game_id": r.game_id, "shot_id": r.shot_id, **feats, TARGET: r.shot_quality})
    return rows, drops


def build_training_table(shot_df: pd.DataFrame | None = None,
                         pred_error_max: float = config.PRED_ERROR_MAX
                         ) -> tuple[pd.DataFrame, list[dict]]:
    """Return (training DataFrame with COLUMNS, funnel list of {stage, n})."""
    if shot_df is None:
        shot_df, _, _ = shots.build_shot_table()
    cand, funnel = select_candidates(shot_df)

    all_rows: list[dict] = []
    totals: dict[str, int] = {}
    for gid, g in cand.groupby("game_id", sort=True):
        ev = loader.load_events(gid)
        frames = loader.get_frames(gid, {s["startFrame"] for s in ev["shots"]} | set(g["start_frame"]))
        flips = loader.attack_flip_map(gid, shots=ev["shots"], frames=frames)
        rows, drops = rows_for_game(g, frames, flips, pred_error_max)
        all_rows.extend(rows)
        for k, v in drops.items():
            totals[k] = totals.get(k, 0) + v

    for reason in ("dead_time", "short_roster", "no_ball", "missing", "shooter_not_in_frame",
                   "shooter_not_detected_or_pred_error"):
        funnel.append({"stage": f"drop: {reason}", "n": totals.pop(reason, 0)})
    for reason, n in totals.items():
        funnel.append({"stage": f"drop: {reason}", "n": n})
    out = pd.DataFrame(all_rows, columns=COLUMNS)
    funnel.append({"stage": "training rows", "n": len(out)})
    for f in funnel:
        log.info("training funnel: %s = %d", f["stage"], f["n"])
    return out, funnel


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    t, fn = build_training_table()
    for f in fn:
        print(f)
    print(t.describe(include="all").T)

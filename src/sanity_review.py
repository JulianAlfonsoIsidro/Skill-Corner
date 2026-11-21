"""Task 6.4: hand-inspection table and broad geometry checks on real regret output.

Run: python -m src.sanity_review [--top 20] [--no-cache]
Prints the top-N regret shots and global checks; writes models/sanity_review_data.json.
"""
from __future__ import annotations

import argparse
import json
import math
import pickle

import numpy as np
import pandas as pd

from . import config, regret, shots

COURT_X, COURT_Y = 47.2, 25.0  # half-length / half-width in ft with small margin (FIBA 91.9 x 49.2)
CACHE = config.ROOT / ".cache" / "sanity_rows.pkl"


def _seg_dist(a, b, p) -> float:
    """Distance from p to the closed segment a-b."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    s2 = dx * dx + dy * dy
    t = 0.0 if s2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / s2))
    return math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dy))


def load_rows(use_cache: bool = True):
    shot_df, _, _ = shots.build_shot_table()
    if use_cache and CACHE.exists():
        with open(CACHE, "rb") as f:
            rows = pickle.load(f)
    else:
        rows, _, _ = regret.run_regret(shot_df)
        CACHE.parent.mkdir(exist_ok=True)
        with open(CACHE, "wb") as f:
            pickle.dump(rows, f)
    return rows, shot_df.set_index("shot_id")


def describe(r: dict, meta) -> dict:
    off = {o["player_id"]: o for o in r["offense"]}
    shooter = next(o for o in r["offense"] if o["is_shooter"])
    alt = off[r["best_alt_player_id"]]
    hoop = r["hoop"]
    ball = tuple(r["ball"])
    defs = [(d["x"], d["y"]) for d in r["defense"]]
    alt_xy, sh_xy = (alt["x"], alt["y"]), (shooter["x"], shooter["y"])
    return {
        "shot_id": r["shot_id"], "game": r["game_id"], "period": int(meta["period"]),
        "clock": round(float(meta["game_clock"]), 1), "margin": int(meta["margin"]),
        "shooter": shooter["player_id"], "alt": alt["player_id"],
        "shooter_xy": (round(sh_xy[0], 1), round(sh_xy[1], 1)),
        "alt_xy": (round(alt_xy[0], 1), round(alt_xy[1], 1)),
        "ball_xy": (round(ball[0], 1), round(ball[1], 1)),
        "loc_xy": (meta["loc_x"], meta["loc_y"]),
        "taken_q": round(r["taken_quality"], 3), "best_q": round(r["best_available_quality"], 3),
        "regret": round(r["regret"], 3),
        "d_hoop_shooter": round(math.dist(sh_xy, hoop), 1),
        "d_hoop_alt": round(math.dist(alt_xy, hoop), 1),
        "pass_len": round(math.dist(ball, alt_xy), 1),
        "def_to_alt": round(min(math.dist(alt_xy, d) for d in defs), 1),
        "def_to_lane": round(min(_seg_dist(ball, alt_xy, d) for d in defs), 1),
        "reachable": bool(r["pass_reachable"][r["best_alt_player_id"]]),
        "ball_to_shooter": round(math.dist(ball, sh_xy), 1),
        "shooter_to_loc": (round(math.dist(sh_xy, (meta["loc_x"], meta["loc_y"])), 1)
                           if meta["loc_x"] is not None else None),
    }


def global_checks(rows, meta_df) -> dict:
    out = {"n": len(rows)}
    b2s, s2loc, oob, oob_def, hoop_side = [], [], 0, 0, 0
    off_far_from_hoop_end = 0
    feats = []
    for r in rows:
        m = meta_df.loc[r["shot_id"]]
        sh = next(o for o in r["offense"] if o["is_shooter"])
        b2s.append(math.dist(r["ball"], (sh["x"], sh["y"])))
        if m["loc_x"] is not None and not pd.isna(m["loc_x"]):
            s2loc.append(math.dist((sh["x"], sh["y"]), (m["loc_x"], m["loc_y"])))
        for o in r["offense"]:
            if abs(o["x"]) > COURT_X or abs(o["y"]) > COURT_Y:
                oob += 1
        for d in r["defense"]:
            if abs(d["x"]) > COURT_X or abs(d["y"]) > COURT_Y:
                oob_def += 1
        if sh["x"] > 0:
            hoop_side += 1  # shooter in the defensive half after normalisation
        alt = next(o for o in r["offense"] if o["player_id"] == r["best_alt_player_id"])
        defs = [(d["x"], d["y"]) for d in r["defense"]]
        hoop = r["hoop"]
        feats.append({
            "regret": r["regret"], "taken_q": r["taken_quality"],
            "pred_taken": r["predicted_taken_quality"],
            "d_hoop_alt": math.dist((alt["x"], alt["y"]), hoop),
            "pass_len": math.dist(r["ball"], (alt["x"], alt["y"])),
            "def_to_alt": min(math.dist((alt["x"], alt["y"]), d) for d in defs),
            "alt_is_shooter": alt["is_shooter"],
            "n_reach": sum(o["reachable"] for o in r["offense"]) - 1,
            "ball_to_shooter": b2s[-1],
            "alt_under_hoop": math.dist((alt["x"], alt["y"]), hoop) < 4,
            "alt_behind_baseline": alt["x"] < hoop[0] - 1.0,
        })
    f0 = pd.DataFrame(feats)
    alts_oob = 0
    for r in rows:
        alt = next(o for o in r["offense"] if o["player_id"] == r["best_alt_player_id"])
        if not alt["is_shooter"] and (abs(alt["x"]) > 46.5 or abs(alt["y"]) > 25.0):
            alts_oob += 1
    out["best_alts_out_of_bounds"] = alts_oob
    out["best_available_quality_max"] = float(max(r["best_available_quality"] for r in rows))
    pos = f0[f0.regret > 0]
    out["mean_regret_all"] = float(f0.regret.mean())
    out["mean_regret_excl_alt_within_6ft_of_hoop"] = float(f0[~(f0.d_hoop_alt < 6)].regret.mean())
    out["share_regret_gt0_alt_within_6ft_of_hoop"] = float((pos.d_hoop_alt < 6).mean())
    top = f0.sort_values("regret", ascending=False).head(20)
    out["top20_alt_within_8ft_of_hoop"] = int((top.d_hoop_alt < 8).sum())
    out["top20_alt_def_dist_min"] = float(top.def_to_alt.min())
    b2s, s2loc = np.array(b2s), np.array(s2loc)
    out["ball_to_shooter_ft"] = {"median": float(np.median(b2s)), "p95": float(np.percentile(b2s, 95)),
                                 "gt3": float((b2s > 3).mean()), "gt6": float((b2s > 6).mean())}
    out["shooter_to_event_loc_ft"] = {"median": float(np.median(s2loc)), "p95": float(np.percentile(s2loc, 95)),
                                      "gt3": float((s2loc > 3).mean())}
    out["offense_positions_oob"] = oob
    out["defense_positions_oob"] = oob_def
    out["shooters_in_defensive_half"] = hoop_side
    f = pd.DataFrame(feats)
    out["share_regret_gt0"] = float((f.regret > 0).mean())
    out["share_alt_under_hoop(<4ft)_among_regret>0"] = float(f[f.regret > 0].alt_under_hoop.mean())
    out["share_alt_behind_baseline_among_regret>0"] = float(f[f.regret > 0].alt_behind_baseline.mean())
    out["spearman_regret_vs"] = {
        c: float(f["regret"].corr(f[c].astype(float), method="spearman"))
        for c in ["taken_q", "pred_taken", "d_hoop_alt", "pass_len", "def_to_alt", "n_reach", "ball_to_shooter"]}
    out["_feats"] = f
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=20)
    ap.add_argument("--no-cache", action="store_true")
    a = ap.parse_args()
    rows, meta = load_rows(not a.no_cache)
    top = sorted(rows, key=lambda r: -r["regret"])[:a.top]
    table = [describe(r, meta.loc[r["shot_id"]]) for r in top]
    pd.set_option("display.width", 250, "display.max_columns", 50)
    print(pd.DataFrame(table).to_string())
    g = global_checks(rows, meta)
    g.pop("_feats")
    print(json.dumps(g, indent=1))
    with open(config.MODELS / "sanity_review_data.json", "w", encoding="utf-8") as f:
        json.dump({"top": table, "global": g}, f, indent=1, default=str)


if __name__ == "__main__":
    main()

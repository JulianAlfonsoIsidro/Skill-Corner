"""Task 4.3: cross-check tracking-derived features against shots.distance / shots.three.

Usage: python -m src.validate_features [out_file]
For every usable shot with a valid release frame: normalise the frame, compute
player_features for the shooter, compare dist_to_hoop vs shots.distance and
is_three vs shots.three.
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from . import features, loader, shots


def collect() -> tuple[pd.DataFrame, dict]:
    df, _, _ = shots.build_shot_table()
    df = df[df["usable"] & df["loc_x"].notna() & df["distance"].notna()]
    rows, drops = [], {"no_frame": 0, "shooter_missing": 0, "no_flip_info": 0}
    for gid, g in df.groupby("game_id"):
        gid = str(gid)
        ev = loader.load_events(gid)
        frames = loader.get_frames(gid, [s["startFrame"] for s in ev["shots"]])
        flips = loader.attack_flip_map(gid, ev["shots"], frames)
        by_id = {s["id"]: s for s in ev["shots"]}
        for r in g.itertuples():
            fr, _ = frames[r.start_frame]
            if fr is None:
                drops["no_frame"] += 1
                continue
            s = by_id[r.shot_id]
            key = (s["offTeamId"], s["period"])
            if key not in flips:
                drops["no_flip_info"] += 1
            nf = loader.normalised_frame_for_shot(fr, s, flips)
            try:
                f = features.player_features(nf, r.shooter_id_raw, bool(r.off_is_home))
            except KeyError:
                drops["shooter_missing"] += 1
                continue
            rows.append({"game_id": gid, "shot_id": r.shot_id, "distance": r.distance,
                         "three": r.three, "dist_to_hoop": f["dist_to_hoop"],
                         "is_three": f["is_three"]})
    return pd.DataFrame(rows), drops


def report(res: pd.DataFrame, drops: dict) -> None:
    err = (res["dist_to_hoop"] - res["distance"])
    ae = err.abs()
    print(f"n shots compared = {len(res)}; dropped = {drops}")
    print(f"distance: signed err mean={err.mean():.3f} median={err.median():.3f} ft; "
          f"abs err median={ae.median():.3f} p90={ae.quantile(.9):.3f} p99={ae.quantile(.99):.3f} max={ae.max():.3f}")
    print(f"shots.distance range {res['distance'].min():.1f}..{res['distance'].max():.1f}")
    agree = (res["is_three"] == res["three"])
    print(f"three agreement = {agree.mean():.4f} ({int(agree.sum())}/{len(res)})")
    cm = pd.crosstab(res["three"].rename("shots.three"), res["is_three"].rename("feature is_three"))
    print(cm.to_string())
    bad = res[~agree]
    if len(bad):
        print(f"disagreements n={len(bad)}: feature dist range {bad['dist_to_hoop'].min():.2f}..{bad['dist_to_hoop'].max():.2f}; "
              f"shots.distance range {bad['distance'].min():.2f}..{bad['distance'].max():.2f}")
        print(bad.groupby(["three", "is_three"])[["dist_to_hoop", "distance"]].agg(["min", "median", "max"]).round(2).to_string())
    t = res[res["three"]]
    n = res[~res["three"]]
    print(f"shots.distance for three=True: min={t['distance'].min():.2f} p1={t['distance'].quantile(.01):.2f} median={t['distance'].median():.2f}")
    print(f"shots.distance for three=False: p99={n['distance'].quantile(.99):.2f} max={n['distance'].max():.2f}")


def main() -> None:
    res, drops = collect()
    out = sys.argv[1] if len(sys.argv) > 1 else None
    if out:
        with open(out, "w", encoding="utf-8") as f:
            old, sys.stdout = sys.stdout, f
            try:
                report(res, drops)
            finally:
                sys.stdout = old
    else:
        report(res, drops)


if __name__ == "__main__":
    main()

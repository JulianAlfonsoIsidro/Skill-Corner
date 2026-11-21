"""Milestone 1: prove event startFrame == tracking frameIdx.

Usage: python -m src.validate_join [--all]
"""
from __future__ import annotations

import math
import sys
from collections import Counter

from . import config, loader


def check_game(game_id, verbose=False):
    ev = loader.load_events(game_id)
    shots = ev["shots"]
    frames = loader.get_frames(game_id, [s["startFrame"] for s in shots])
    results, reasons = [], Counter()
    flips = loader.attack_flip_map(game_id, shots, frames)
    for s in shots:
        if not s.get("location"):
            reasons["no_location"] += 1
            continue
        fr, reason = frames[s["startFrame"]]
        if fr is None:
            reasons[reason] += 1
            continue
        p = fr.all_players().get(s["shooterId"])
        if p is None:
            reasons["shooter_not_in_frame"] += 1
            continue
        sign = -1 if flips.get((s["offTeamId"], s["period"]), False) else 1
        d = math.hypot(sign * p.x - s["location"][0], sign * p.y - s["location"][1])
        results.append((s["id"], d, p.is_detected, fr.game_clock, s["startGameClock"]))
        if verbose:
            print(f"  {s['id']} frame={s['startFrame']} tracked=({p.x:.2f},{p.y:.2f}) "
                  f"loc=({s['location'][0]:.2f},{s['location'][1]:.2f}) dist={d:.2f}ft")
    return len(shots), results, reasons


def main():
    run_all = "--all" in sys.argv
    games = sorted(p.name for p in config.MATCHES.iterdir() if p.is_dir())
    print("== Known-shot check (first shot with a usable frame) ==")
    g0 = games[0]
    n, res, reasons = check_game(g0, verbose=False)
    sid, d, det, gc_t, gc_e = res[0]
    print(f"game {g0} shot {sid}: shooter tracked vs location = {d:.2f} ft "
          f"(tol {config.JOIN_TOL_FT}); tracking gameClock={gc_t:.2f} event={gc_e:.2f}")
    print("PASS" if d <= config.JOIN_TOL_FT else "FAIL")

    if not run_all:
        return
    print("\n== Aggregate join, all games ==")
    tot = ok = 0
    all_d, all_reasons = [], Counter()
    for g in games:
        n, res, reasons = check_game(g)
        within = sum(1 for r in res if r[1] <= config.JOIN_TOL_FT)
        print(f"{g}: shots={n} joined={len(res)} within_tol={within} drops={dict(reasons)}")
        tot += n; ok += within
        all_d += [r[1] for r in res]; all_reasons.update(reasons)
    all_d.sort()
    if all_d:
        q = lambda p: all_d[int(p * (len(all_d) - 1))]
        print(f"\nTOTAL shots={tot} within_tol={ok} ({ok/tot:.1%}); "
              f"dist ft median={q(.5):.2f} p90={q(.9):.2f} p99={q(.99):.2f}")
    print("dropped reasons:", dict(all_reasons))


if __name__ == "__main__":
    main()

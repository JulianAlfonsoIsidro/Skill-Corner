"""Task 4.1: validate attack direction per (team, period) over all games.

Usage: python -m src.validate_normalise
Reports ambiguous (team, period) pairs and checks that after normalisation the
shooter's tracked x has the same sign as shots.location x.
"""
from __future__ import annotations

from . import config, loader


def main():
    games = sorted(p.name for p in config.MATCHES.iterdir() if p.is_dir())
    pairs = decisive = checked = sign_ok = 0
    ambiguous = []
    mism = []
    for g in games:
        shots = loader.load_events(g)["shots"]
        frames = loader.get_frames(g, [s["startFrame"] for s in shots])
        rep = loader.attack_vote_report(g, shots, frames)
        flips = {k: v["flip"] for k, v in rep.items()}
        for k, v in rep.items():
            pairs += 1
            if v["decisive"]:
                decisive += 1
            else:
                ambiguous.append((g, k, v["pos"], v["neg"]))
        for s in shots:
            fr, _ = frames[s["startFrame"]]
            if fr is None or not s.get("location"):
                continue
            if s["shooterId"] not in fr.all_players():
                continue
            n = loader.normalised_frame_for_shot(fr, s, flips)
            x = n.all_players()[s["shooterId"]].x
            if abs(x) < config.FLIP_MIN_ABS_X and abs(s["location"][0]) < config.FLIP_MIN_ABS_X:
                continue  # mid-court: sign not informative
            checked += 1
            if (x < 0) == (s["location"][0] < 0):
                sign_ok += 1
            else:
                mism.append((g, s["id"], x, s["location"][0]))
    print(f"(team, period) pairs with shots: {pairs}; decisive: {decisive}")
    for a in ambiguous:
        print("AMBIGUOUS", a)
    print(f"sign check: {sign_ok}/{checked} shooters match shots.location sign")
    for m in mism[:20]:
        print("MISMATCH", m)


if __name__ == "__main__":
    main()

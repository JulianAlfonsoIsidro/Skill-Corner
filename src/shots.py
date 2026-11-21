"""Shot table: shots + chances, usable/fouled filters, running score, margin, clutch labels."""
from __future__ import annotations

import pandas as pd

from . import config, loader

CLUTCH_BANDS = (5, 6, 10)
CLUTCH_CLOCK_S = 300.0


def game_ids() -> list[str]:
    return sorted(p.name for p in config.MATCHES.iterdir() if p.is_dir())


def load_aliases(path=None) -> dict[int, int]:
    """player_id -> canonical_player_id from player_id_aliases.csv (R7.6).

    CSV columns: player_id, player_name, canonical_player_id, canonical_player_name, acb_player_id.
    Rows with a missing id are skipped. Canonical ids map to themselves."""
    df = pd.read_csv(path or config.DATA / "player_id_aliases.csv")
    df = df.dropna(subset=["player_id", "canonical_player_id"])
    return dict(zip(df["player_id"].astype(int), df["canonical_player_id"].astype(int)))


def canonical_player_id(pid, aliases: dict[int, int] | None = None):
    """Map one player id to its canonical id; ids without an alias, and missing ids (None/NaN), pass through.

    Use only for output. Joins to tracking data must keep the raw id."""
    if pid is None or pd.isna(pid):
        return pid
    aliases = load_aliases() if aliases is None else aliases
    return aliases.get(int(pid), pid)


def canonicalise_series(s: pd.Series, aliases: dict[int, int] | None = None) -> pd.Series:
    """Vectorised canonical_player_id for a column of ids; missing values stay missing."""
    aliases = load_aliases() if aliases is None else aliases
    mapped = s.map(aliases)
    return mapped.where(mapped.notna(), s)


def roster_team_map(gd: dict) -> dict[int, int]:
    """player_id -> team_id from game_data rosters."""
    r = {p["playerId"]: gd["homeTeam"]["teamId"] for p in gd["homeTeam"]["players"]}
    r.update({p["playerId"]: gd["awayTeam"]["teamId"] for p in gd["awayTeam"]["players"]})
    return r


def offense_team(ev_row: dict, roster: dict[int, int]) -> int:
    """Offensive team = the shooter's roster team (chances.offTeamId is sometimes mislabeled).

    Falls back to the event's offTeamId only if the shooter is not on either roster."""
    return roster.get(ev_row["shooterId"], ev_row["offTeamId"])


def _score_events(ev: dict, home_id: int, roster: dict[int, int] | None = None):
    """Sorted list of (frame, is_home, points). Uses shots + free_throws only."""
    roster = roster or {}
    out = []
    for s in ev["shots"]:
        if s["outcome"]:
            out.append((s["startFrame"], offense_team(s, roster) == home_id, 3 if s["three"] else 2))
    for ft in ev["free_throws"]:
        if ft["outcome"]:
            out.append((ft["frame"], offense_team(ft, roster) == home_id, 1))
    out.sort()
    return out


def running_score(events, frame: int) -> tuple[int, int]:
    h = a = 0
    for f, is_home, pts in events:
        if f >= frame:
            break
        if is_home:
            h += pts
        else:
            a += pts
    return h, a


def label_clutch(df: pd.DataFrame) -> pd.DataFrame:
    """Add clutch_<band>, is_clutch (<=5) and clutch_margin_band (tightest band met, else 'none').

    Clutch = period >= 4 and game_clock <= 300s; margin is |home - away| before the shot."""
    df = df.copy()
    late = (df["period"] >= 4) & (df["game_clock"] <= CLUTCH_CLOCK_S)
    for b in CLUTCH_BANDS:
        df[f"clutch_{b}"] = late & (df["margin"] <= b)
    df["is_clutch"] = df["clutch_5"]
    df["clutch_margin_band"] = "none"
    for b in sorted(CLUTCH_BANDS, reverse=True):
        df.loc[df[f"clutch_{b}"], "clutch_margin_band"] = f"<={b}"
    return df


def chance_level_clutch_counts(df: pd.DataFrame) -> dict[int, int]:
    """Reference counts as defined in KIRO_CONTEXT.md section 5 (87/101/144 shots).

    Reproduces the documented numbers: the CHANCE is clutch when chance period >= 4,
    chance startGameClock <= 300 and |homeStartScore - awayStartScore| <= band; every shot
    in such a chance counts, with no usable/fouled filter. This differs from the shot-level
    labels (clock and running score at shot release) used for analysis (R6.1)."""
    late = (df["chance_period"] >= 4) & (df["chance_start_clock"] <= CLUTCH_CLOCK_S)
    return {b: int((late & (df["chance_margin"] <= b)).sum()) for b in CLUTCH_BANDS}


def validate_scores(gid: str, ev: dict, home_id: int, away_id: int, matches: dict,
                    roster: dict[int, int] | None = None) -> dict:
    """Cross-check computed score vs chance start scores and final score."""
    events = _score_events(ev, home_id, roster)
    mism = 0
    for c in ev["chances"]:
        h, a = running_score(events, c["startFrame"])
        if (h, a) != (c["homeStartScore"], c["awayStartScore"]):
            mism += 1
    fh, fa = running_score(events, 10**12)
    m = matches.get(int(gid))
    return {
        "game_id": gid, "chances": len(ev["chances"]), "chance_score_mismatch": mism,
        "final_computed": (fh, fa),
        "final_official": (m["home_score"], m["away_score"]) if m else None,
    }


def build_shot_table() -> tuple[pd.DataFrame, list[dict], list[dict]]:
    """Return (df, funnel, score_checks). df holds ALL shots with flags; filtering is explicit."""
    import json
    with open(config.DATA / "matches.json", encoding="utf-8") as f:
        matches = {m["id"]: m for m in json.load(f)}
    alias = load_aliases()
    rows, checks = [], []
    for gid in game_ids():
        ev = loader.load_events(gid)
        gd = loader.load_game_data(gid)
        home_id, away_id = gd["homeTeam"]["teamId"], gd["awayTeam"]["teamId"]
        roster = roster_team_map(gd)
        events = _score_events(ev, home_id, roster)
        checks.append(validate_scores(gid, ev, home_id, away_id, matches, roster))
        chances = {c["id"]: c for c in ev["chances"]}
        for s in ev["shots"]:
            c = chances.get(s["chanceId"], {})
            h, a = running_score(events, s["startFrame"])
            off_team = offense_team(s, roster)
            def_team = away_id if off_team == home_id else home_id
            off_home = off_team == home_id
            margin = abs(h - a)
            rows.append({
                "chance_start_clock": c.get("startGameClock"),
                "chance_period": c.get("period"),
                "chance_margin": (abs(c["homeStartScore"] - c["awayStartScore"])
                                  if "homeStartScore" in c else None),
                "shot_id": s["id"], "game_id": int(gid), "chance_id": s["chanceId"],
                "period": s["period"], "game_clock": s["startGameClock"],
                "shot_clock": s["shotClock"], "start_frame": s["startFrame"],
                "shooter_id_raw": s["shooterId"],
                "shooter_id": canonical_player_id(s["shooterId"], alias),
                "team_id": off_team, "def_team_id": def_team,
                "event_off_team_id": s["offTeamId"],
                "possession_id": c.get("possessionId"),
                "off_is_home": off_home,
                "loc_x": s["location"][0] if s.get("location") else None,
                "loc_y": s["location"][1] if s.get("location") else None,
                "three": bool(s["three"]), "outcome": bool(s["outcome"]),
                "fouled": bool(s["fouled"]), "shot_quality": s.get("shotQuality"),
                "distance": s.get("distance"), "closest_def_dist": s.get("closestDefDist"),
                "usable": bool(c.get("usable")), "quality_index": c.get("qualityIndex"),
                "margin": margin,
                "off_player_ids": c.get("offPlayerIds"), "def_player_ids": c.get("defPlayerIds"),
            })
    df = pd.DataFrame(rows)
    df = label_clutch(df)

    funnel = [{"stage": "all shots", "n": len(df)}]
    cur = df
    for name, mask in [
        ("usable chance", cur["usable"]),
    ]:
        cur = cur[mask]; funnel.append({"stage": name, "n": len(cur)})
    cur = cur[~cur["fouled"]]; funnel.append({"stage": "not fouled", "n": len(cur)})
    cur = cur[cur["shot_quality"].notna()]; funnel.append({"stage": "shotQuality present", "n": len(cur)})
    cur = cur[cur["loc_x"].notna()]; funnel.append({"stage": "location present", "n": len(cur)})
    return df, funnel, checks


def analysis_mask(df: pd.DataFrame) -> pd.Series:
    return df["usable"] & ~df["fouled"] & df["shot_quality"].notna() & df["loc_x"].notna()


if __name__ == "__main__":
    df, funnel, checks = build_shot_table()
    for f in funnel:
        print(f)
    for c in checks:
        print(c)
    print("roster team != event offTeamId:", int((df["team_id"] != df["event_off_team_id"]).sum()))
    print("null shotQuality:", int(df["shot_quality"].isna().sum()))
    m = analysis_mask(df)
    for b in CLUTCH_BANDS:
        print(f"clutch<={b}: all shots={int(df[f'clutch_{b}'].sum())} analysis shots={int((df[f'clutch_{b}'] & m).sum())}")
    ref = chance_level_clutch_counts(df)
    print("KIRO_CONTEXT reference (chance start clock/score, all shots, no filters):",
          {f"<={b}": n for b, n in ref.items()}, "expected 87/101/144")
    print("Note: shot-level labels use clock and running score at release (R6.1); the documented "
          "87/101/144 use chance start clock and chance start score. Analysis counts after "
          "usable/fouled/shotQuality/location filters are reported next to every estimate (R6.4).")

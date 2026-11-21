"""Event + tracking loading and the event->tracking frame join."""
from __future__ import annotations

import gzip
import json
from dataclasses import dataclass, field, replace
from typing import Iterable

from . import config


@dataclass
class PlayerPos:
    player_id: int
    x: float
    y: float
    speed: float
    is_detected: bool
    pred_error: float


@dataclass
class Frame:
    frame_idx: int
    period: int
    game_clock: float
    shot_clock: float | None
    ball_xy: tuple[float, float]
    home: dict[int, PlayerPos] = field(default_factory=dict)
    away: dict[int, PlayerPos] = field(default_factory=dict)

    def all_players(self) -> dict[int, PlayerPos]:
        return {**self.home, **self.away}


def tracking_status(p: PlayerPos, pred_error_max: float = config.PRED_ERROR_MAX) -> str | None:
    """Shared R2.4 gate. None if well tracked, else 'not_detected' or 'pred_error'."""
    if not p.is_detected:
        return "not_detected"
    if p.pred_error > pred_error_max:
        return "pred_error"
    return None


def game_dir(game_id):
    return config.MATCHES / str(game_id)


def check_tracking_file(game_id) -> None:
    p = game_dir(game_id) / f"{game_id}_tracking_data.jsonl.gz"
    if not p.exists() or p.stat().st_size < config.MIN_TRACKING_BYTES:
        raise RuntimeError(f"{p} missing or an LFS stub; run `git lfs pull`")


def load_events(game_id) -> dict:
    with open(game_dir(game_id) / f"{game_id}_dynamic_events.json", encoding="utf-8") as f:
        return json.load(f)


def load_game_data(game_id) -> dict:
    with open(game_dir(game_id) / f"{game_id}_game_data.json", encoding="utf-8") as f:
        return json.load(f)


def _parse_players(arr) -> dict[int, PlayerPos]:
    out = {}
    for p in arr:
        xyz = p.get("xyz")
        if not xyz or p.get("playerId") is None:
            continue
        out[p["playerId"]] = PlayerPos(
            player_id=p["playerId"], x=xyz[0], y=xyz[1],
            speed=p.get("speed") or 0.0,
            is_detected=bool(p.get("isDetected", 0)),
            pred_error=p.get("predError") if p.get("predError") is not None else float("inf"),
        )
    return out


def parse_frame(raw: dict) -> tuple[Frame | None, str | None]:
    """Return (frame, None) if usable, else (None, reason)."""
    home_raw, away_raw = raw.get("homePlayers"), raw.get("awayPlayers")
    ball = raw.get("ball") or {}
    if not home_raw or not away_raw or not ball:
        return None, "dead_time"
    if not ball.get("xyz"):
        return None, "no_ball"
    home, away = _parse_players(home_raw or []), _parse_players(away_raw or [])
    if len(home) + len(away) != 10:
        return None, "short_roster"
    return Frame(
        frame_idx=raw["frameIdx"], period=raw.get("period"),
        game_clock=raw.get("gameClock"), shot_clock=raw.get("shotClock"),
        ball_xy=(ball["xyz"][0], ball["xyz"][1]), home=home, away=away,
    ), None


def is_valid(raw: dict) -> tuple[bool, str | None]:
    """(True, None) if the raw frame is usable, else (False, reason)."""
    frame, reason = parse_frame(raw)
    return frame is not None, reason


def get_frames(game_id, frame_idxs: Iterable[int]) -> dict[int, tuple[Frame | None, str | None]]:
    """Stream the gz once, returning parsed frames for the requested indices.

    Missing indices map to (None, 'missing')."""
    check_tracking_file(game_id)
    wanted = set(frame_idxs)
    out: dict[int, tuple[Frame | None, str | None]] = {}
    path = game_dir(game_id) / f"{game_id}_tracking_data.jsonl.gz"
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            # cheap prefilter: frameIdx is the first key
            try:
                idx = int(line[line.index(":") + 1: line.index(",")])
            except ValueError:
                idx = json.loads(line)["frameIdx"]
            if idx in wanted:
                out[idx] = parse_frame(json.loads(line))
                if len(out) == len(wanted):
                    break
    for i in wanted - out.keys():
        out[i] = (None, "missing")
    return out


def attack_flip_map(game_id, shots=None, frames=None) -> dict[tuple[int, int], bool]:
    """Per (offTeamId, period): True if raw tracking has that team attacking +x.

    shots.location is already normalised (offense attacks -x), tracking is raw.
    Majority vote over shooters' tracked x sign (shooters are near the attacked hoop
    on most shots), so a single half-court heave cannot flip a whole period.
    """
    if shots is None:
        shots = load_events(game_id)["shots"]
    if frames is None:
        frames = get_frames(game_id, [s["startFrame"] for s in shots])
    votes: dict[tuple[int, int], list[int]] = {}
    for s in shots:
        fr, _ = frames[s["startFrame"]]
        if fr is None or not s.get("location"):
            continue
        p = fr.all_players().get(s["shooterId"])
        if p is None or abs(p.x) < config.FLIP_MIN_ABS_X:  # ignore ambiguous mid-court positions
            continue
        votes.setdefault((s["offTeamId"], s["period"]), []).append(1 if p.x > 0 else -1)
    return {k: sum(v) > 0 for k, v in votes.items()}


def attack_vote_report(game_id, shots=None, frames=None) -> dict[tuple[int, int], dict]:
    """Per (offTeamId, period): {'pos': n, 'neg': n, 'flip': bool, 'decisive': bool}.

    Same vote as attack_flip_map, but exposes the counts so ambiguous
    (team, period) pairs can be reported. Pairs with shots but no usable vote
    appear with zero counts and decisive=False.
    """
    if shots is None:
        shots = load_events(game_id)["shots"]
    if frames is None:
        frames = get_frames(game_id, [s["startFrame"] for s in shots])
    rep: dict[tuple[int, int], dict] = {}
    for s in shots:
        rep.setdefault((s["offTeamId"], s["period"]), {"pos": 0, "neg": 0})
        fr, _ = frames[s["startFrame"]]
        if fr is None or not s.get("location"):
            continue
        p = fr.all_players().get(s["shooterId"])
        if p is None or abs(p.x) < config.FLIP_MIN_ABS_X:
            continue
        rep[(s["offTeamId"], s["period"])]["pos" if p.x > 0 else "neg"] += 1
    for r in rep.values():
        n = r["pos"] + r["neg"]
        r["flip"] = r["pos"] > r["neg"]
        r["decisive"] = n > 0 and max(r["pos"], r["neg"]) / n >= config.FLIP_MIN_VOTE_SHARE
    return rep


def normalise_frame(frame: Frame, flip: bool) -> Frame:
    """Return a Frame rotated 180° ((x, y) -> (-x, -y)) if flip, so offense attacks -x.

    All 10 players and the ball are rotated; other fields are unchanged.
    The input frame is never mutated.
    """
    if not flip:
        return frame

    def rot(d):
        return {k: replace(p, x=-p.x, y=-p.y) for k, p in d.items()}

    return replace(frame, ball_xy=(-frame.ball_xy[0], -frame.ball_xy[1]),
                   home=rot(frame.home), away=rot(frame.away))


def normalised_frame_for_shot(frame: Frame, shot: dict, flips: dict[tuple[int, int], bool]) -> Frame:
    """Normalise a frame using the flip of the shot's (offTeamId, period)."""
    return normalise_frame(frame, flips.get((shot["offTeamId"], shot["period"]), False))


def positions_at(game_id, frame_idx: int) -> Frame:
    """All 10 players + ball at a frame; raises if the frame is not usable."""
    frame, reason = get_frames(game_id, [frame_idx])[frame_idx]
    if frame is None:
        raise ValueError(f"frame {frame_idx} of game {game_id} unusable: {reason}")
    return frame

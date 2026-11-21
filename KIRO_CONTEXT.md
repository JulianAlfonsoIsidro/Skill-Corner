# KIRO_CONTEXT — Clutch Shot Regret (SkillCorner ACB open data)

Reference for building this project. Numbers here were measured on the 10 published games.

## 1. What the project is

For every shot taken, decide whether it was the **best available shot** on the floor at the
moment of release, then test whether shot-selection quality degrades in **clutch** time.

Anchor concept: **decision regret** = value of the best available shot − value of the shot
actually taken (the RL "advantage", negated). Thesis: does regret rise under pressure.

## 2. The data

Source: SkillCorner basketball open data (Liga ACB 2025-2026), 10 games with raw tracking.
NOT EuroLeague. FIBA rules: 4 x 10-minute quarters, 40-minute game, OT = 5 min.

Per game, in `data/matches/{gameId}/`:
- `{id}_tracking_data.jsonl.gz` — 25 fps optical tracking, one JSON object per frame.
- `{id}_dynamic_events.json` — one object, keys: `chances`, `possessions`, `shots`,
  `passes`, `touches`, `dribbles`, `picks`, `drives`, `handoffs`, `isolations`, `posts`,
  `off_ball_screens`, `closeouts`, `rebounds`, `turnovers`, `fouls`, `free_throws`,
  `timeouts`, `matchups`, `chance_players`.
- `{id}_game_data.json` — rosters, team/player ids.

### CRITICAL: tracking data ships via git-LFS
A plain "Download ZIP" gives 133-byte LFS pointer stubs, NOT real tracking. Before running
anything, from a proper clone of the repo:
```
git lfs install
git lfs pull
```
Each `*_tracking_data.jsonl.gz` should then be ~40 MB. If it is ~133 bytes, it is still a stub.

## 3. Schema essentials

Coordinates: feet, origin (0,0) = center court. Offensive hoop on NEGATIVE x. Attacking
team's left = positive y. Distances/speeds in feet and feet/sec.

Frame join (the backbone): event `frame`/`startFrame` == tracking `frameIdx` (same 25 fps
index). A shot's `startFrame` is directly the tracking frame of its release. Use
`frame`/`wallClock` to align with tracking; use `gameClock`+`period` for game time.

tracking frame object: `frameIdx`, `wallClock`, `gameClock`, `shotClock`, `period`,
`homePlayers[]`, `awayPlayers[]`, `ball`. Each player: `xyz` (feet), `speed`, `playerId`,
`isDetected` (1 detected / 0 extrapolated), `predError` (ft). Ball: `xyz`, `speed`, etc.
~Half of all frames are DEAD TIME: empty `homePlayers`/`awayPlayers` and `ball = {}`.
Always confirm 10 players present before trusting a frame.

Grain/keys: `chance` = finest scoring unit (an offensive rebound starts a NEW `chanceId`
inside the same `possessionId`). `shots.chanceId`→`chances.id`,
`chances.possessionId`→`possessions.id`. Player ids → `game_data`.
`matchups` = timestamped defender↔offender pairs per chance.
`chance_players` = on-court roster per chance; `startMatchupId` links each player to his defender.

shots table key fields: `location` [x,y] (shooter at release), `region`, `distance`,
`three` (bool), `outcome` (bool made), `shotClock`, `shooterId`, `closestDefDist`,
`closestDefId`, `contestLevel` (open/light/average/plus/blocked), `shotQuality` (0-100,
null on a few), plus shooter-only fields `dribblesBefore`, `shotType`, `complexShotType`,
`releaseTime`, `catchAndShoot`.

### Value primitive
`shots.shotQuality` (0-100) already exists for shots ACTUALLY taken. DO NOT rebuild it as a
generic shot-quality model — that is the redundancy trap. Your contribution is EXTENDING it
to the 4 non-shooters (the shots not taken), which needs tracking positions.

## 4. Gotchas that will bite

- `qualityIndex` (0-5) on chances = TRACKING quality, not shot value. `usable` = qualityIndex≥3.
  Filter counterfactual frames to `usable == true`.
- Gate counterfactual positions on `isDetected`/`predError`; extrapolated positions run 4-5 ft off.
- `passes.toReceiverId` is the DEFENDER who intercepted, not the intended receiver.
- `chance_players.shotLoc` is populated for the SHOOTER only, not all players.
- Team points: compute from `shots` + `free_throws`, not `chances.ptsScored` (mislabeled offTeamId sometimes).
- Exclude shots with `fouled == true` to match FIBA box-score FGA.

## 5. Clutch definition and REAL sample sizes (10 games)

Clutch = `period >= 4` AND `gameClock <= 300` AND score margin <= threshold (OT fully included).

| Definition | Chances | Shots |
|---|---|---|
| Strict: margin <= 5 | 128 | 87 |
| margin <= 6 (two possessions) | 152 | 101 |
| margin <= 10 | 205 | 144 |

The governing number is SHOTS (regret is per shot), so you have ~87-144 clutch shots.
This supports GROUP-LEVEL claims (clutch vs non-clutch distribution), NOT per-player clutch
rankings. Train models on ALL ~1459 shots; apply to the clutch subset. Bootstrap the clutch
metric for honest error bars. A well-argued null is a fine result; an overclaimed effect on
thin data is not.

## 6. Architecture (hard boundary)

**Part A — offline Python pipeline (runs once, writes JSON):**
1. Loader — events + tracking; "all 10 positions at frame N".
2. Frame feature builder — for ANY player at release frame: dist-to-hoop, angle, three/two,
   closest-defender distance (min over 5 defenders in-frame), contest angle. Features must be
   computable identically for shooter AND non-shooters — so NO shooter-only fields
   (`dribblesBefore`, `shotType`, `releaseTime`) in the model.
3. Counterfactual quality model — trained on all ~1459 real shots to reproduce `shotQuality`
   from frame features; then applied to the 4 non-shooters.
4. Regret calculator — per shot: best-available quality − taken quality; include a
   pass-reachable gate so unreachable teammates don't inflate "best available".
5. Exporter — per-shot regret table (JSON) + per-shot release-frame positions for replay.

**Part B — thin app (reads exported JSON only, never computes counterfactuals):**
6. Data store / filters (clutch toggle, margin, game, player).
7. Court replay view — overhead court at release, 5 offensive players, shot taken vs best
   available both marked, colored by quality, regret called out.
8. Distribution view — regret clutch vs non-clutch, side by side, with bootstrap CI.
9. Shot inspector — sortable table by regret; click to load replay.

Rule: everything in A writes files, everything in B reads them. The analysis must stand
without the UI.

## 7. Exported schema (A → B contract)

`exports/shots_regret.json` — array, one row per shot:
`shot_id, game_id, chance_id, period, game_clock, shot_clock, shooter_id, team_id,
location:[x,y], three, outcome, taken_quality, best_available_quality, regret,
best_alt_player_id, pass_reachable (bool), margin, is_clutch (bool), clutch_margin_band`

`exports/frames/{shot_id}.json` — release-frame positions for replay:
`offense:[{player_id,x,y,quality,is_shooter,reachable}], defense:[{player_id,x,y}], ball:[x,y], hoop:[x,y]`

# Design: Clutch Shot Regret

## Overview

Two decoupled parts joined only by files in `exports/`.

```
data/matches/{id}/*  ──►  PART A (python, headless)  ──►  exports/*.json  ──►  PART B (static web app, read-only)
```

## Repository layout

```
src/
  config.py        thresholds, paths, seeds
  loader.py        events + tracking access, frame join
  shots.py         shot table assembly, filtering, margin and clutch labels
  features.py      per-player frame features
  model.py         train / validate / SHAP / save
  regret.py        counterfactual scoring, reachability gate
  stats.py         bootstrap, sensitivity table
  pipeline.py      orchestration, export, schema validation
  validate_join.py milestone-1 script
exports/           (generated) shots_regret.json, summary.json, frames/{shot_id}.json
models/            (generated) quality_model.joblib, feature list, shap outputs
schemas/           shots_regret.schema.json, frame.schema.json, summary.schema.json
web/               Part B
tests/
```

## Part A modules

### loader.py
- `load_events(game_id) -> dict` reads `{id}_dynamic_events.json`.
- `load_game_data(game_id)` for rosters, team ids, home/away.
- `TrackingIndex(game_id)`: streams the `.jsonl.gz` once and keeps a dict `frameIdx -> frame` for **only the frames requested** (release frames, plus optionally a small window). Reading a 40 MB gz line by line is fast enough, so no full-game in-memory parse is needed. Optionally caches requested frames to `.cache/`.
- `get_frame(game_id, frame_idx) -> Frame | None`. A `Frame` holds `period, game_clock, shot_clock, ball_xy, home: {pid: PlayerPos}, away: {pid: PlayerPos}`. `PlayerPos` has `x, y, speed, is_detected, pred_error`.
- `is_valid(frame)`: both arrays non-empty, `ball` non-empty, total players == 10. Otherwise `None` plus a reason code (`dead_time`, `short_roster`, `missing`).
- `positions_at(game_id, frame_idx)` returns the 10 players plus ball, the function the spec asks for.

### shots.py
- Joins `shots -> chances -> possessions`, attaches `usable`, `fouled`, offensive team id (from the shooter's team via `game_data`, not from `chances.offTeamId`, which is sometimes mislabeled).
- Computes running score from `shots` + `free_throws` by game time to derive `margin` at each shot (absolute lead before the shot).
- Labels `is_clutch` (default margin 5) and `clutch_margin_band` (`<=5`, `<=6`, `<=10`, `none`). Clutch requires `period >= 4` and `gameClock <= 300`.
- Emits a funnel count per filter.

### features.py
`player_features(frame, player_id, offense_team, hoop_xy) -> dict`:
- `dist_to_hoop`
- `shot_angle` (angle from the hoop axis)
- `is_three` (derived from position vs arc geometry, not from `shots.three`, so shooter and teammates share one definition; `shots.three` is used only to cross-check)
- `closest_def_dist` (min over the 5 defenders)
- `contest_angle` (angle between player→hoop and player→nearest defender vectors) and `defender_between` boolean
Confirmed in milestone 1: raw tracking is not normalised and teams switch ends by period, while `shots.location` is normalised. The flip is a 180° rotation `(x, y) -> (-x, -y)` per (game, offense team, period), computed by `loader.attack_flip_map` and applied to all players and the ball before any feature is computed. Constants for hoop location and arc geometry live in `config.py`. Hoop: offensive basket at negative x. The attack direction is determined per team per period by checking where that team's shooters' `location` x values fall, and x is mirrored if needed so the offense always attacks negative x.

### model.py
- Input: one row per valid real shot: features of the shooter at release (from tracking) → target `shotQuality`.
- Model: `sklearn.ensemble.HistGradientBoostingRegressor` (monotonic constraints optional: quality decreasing with `closest_def_dist` lower, etc.). A GAM is an acceptable alternative.
- Validation: `GroupKFold` by `game_id` (5 folds). Reports MAE, RMSE, R² on held-out folds and a calibration plot. Out-of-fold predictions are stored and used for regret on training shots; the final model fit on all shots scores nothing it trained on for headline numbers.
- SHAP: `shap.TreeExplainer`, saves summary values to `models/shap_summary.json` and a PNG.
- Saves `models/quality_model.joblib` plus `features.json`.

### regret.py
For one shot at release frame:
1. Build features for the 5 offensive players.
2. Skip counterfactual scoring of a teammate if `is_detected == 0` or `pred_error > PRED_ERROR_MAX` (default 2 ft; to tune after looking at the distribution). If the shooter fails the check, the shot is dropped, counted in the funnel.
3. Reachability gate for teammate j. The passer is the ball location at release (the shooter, normally). The pass segment goes from ball xy to teammate xy. The teammate is reachable if no defender is closer than `LANE_RADIUS` (default 3 ft) to the segment **and** is between the endpoints (projection parameter in (0,1)), and the segment is shorter than `MAX_PASS_DIST`. The shooter is always reachable.
4. `best = max(taken_quality, max over reachable teammates of model_pred)`. To stay on the same scale, teammates' predicted quality is compared to the shooter's **real** `shotQuality`; a sensitivity run compares against the shooter's predicted quality too, which removes model bias from the difference.
5. `regret = best − taken`; the headline metric clips at 0 and the unclipped value is also exported as `regret_raw`.

Known limitation (documented in the report): this counterfactual is static. It ignores the time cost of the pass, defender rotation after the pass and the teammate's catch-and-shoot ability. Regret is therefore an upper-bound-style indicator.

### stats.py
- `bootstrap_mean(x, n=5000, seed)` percentile 95% CI.
- Group comparison: clutch vs non-clutch mean regret, difference with CI, and a permutation test p-value as a cross-check.
- Sensitivity table across margin bands 5 / 6 / 10, with n for each cell.
- Also reports share of shots with regret > 0 and regret above a meaningful threshold (e.g. 10 points).
- Deliberately no function takes a player id and returns a clutch statistic.

### pipeline.py
1. Build shot table over 10 games (shots.py).
2. Fetch release frames (loader.py) with validity checks.
3. Features, model CV, final fit.
4. Regret rows.
5. Stats and summary.
6. Write exports, validate with `jsonschema`.
Entry point: `python -m src.pipeline`, seed in `config.py`. Prints the funnel.

## A → B data contract

Specified in requirements R7 and enforced by `schemas/`. Additions beyond KIRO_CONTEXT section 7: `regret_raw` and `predicted_taken_quality` as extra columns in `shots_regret.json`, and a separate `summary.json`. The extra fields are additive, so the base contract holds.

`summary.json` shape:
```
{
  "funnel": [{"stage": str, "n": int}],
  "model": {"mae": f, "rmse": f, "r2": f, "folds": int},
  "clutch": {
    "<5|6|10>": {"n_clutch": int, "n_non_clutch": int,
                  "mean_clutch": f, "ci_clutch": [lo, hi],
                  "mean_non_clutch": f, "ci_non_clutch": [lo, hi],
                  "diff": f, "ci_diff": [lo, hi], "perm_p": f}
  },
  "params": {"lane_radius": f, "pred_error_max": f, "max_pass_dist": f, "seed": int}
}
```
Coordinates in frame files use the normalised orientation (offense attacks negative x), so the app draws one half court without flipping.

## Part B (web app)

Stack: Vite + React + TypeScript, D3 (or plain SVG) for the court and the distribution plots. A static site with no backend; it loads `exports/*.json` with `fetch`. `exports/` is copied or symlinked to `web/public/exports`.

Components:
- `store` (React context or Zustand): loads `shots_regret.json` and `summary.json`, holds filter state, derives filtered shots. Filtering is the only logic and it is plain array filtering.
- `Filters`: clutch toggle, margin slider (5, 6, 10 stops from the data), game select, player select (with n shown and a warning below 10 shots).
- `CourtReplay`: SVG half court (FIBA dimensions in feet converted from the data units), players colored by a sequential scale on quality, shooter ring, best-alternative star, dashed pass line to the best alternative, non-reachable players hollow, regret as a large label. Loads `frames/{shot_id}.json` on demand.
- `DistributionView`: two violin or histogram panels (clutch, non-clutch) computed from `shots_regret.json`, with CI bands from `summary.json` (for margin bands present there). If the filtered set differs from the summary (e.g. a game filter), the band is drawn only for the unfiltered case, and the UI states that the band is not available for filtered selections. This keeps bootstrap computation in Part A.
- `ShotTable`: sortable by any column, defaulting to regret descending, row click sets `selectedShotId`.

No component imports tracking data or runs model code. No per-player clutch aggregates are rendered.

## Error handling
- Dead-time or short frames: shot dropped, reason counted.
- Missing model or exports: pipeline fails with a clear message; app shows an empty state telling the user to run Part A.
- Schema validation failure aborts export before partial files overwrite good ones (write to temp dir then swap).

## Testing strategy
- Unit: loader validity checks, feature geometry on hand-built frames, lane-gate cases, bootstrap on known data.
- Integration: join validation on a known shot (milestone 1), schema validation of exports, deterministic rerun gives identical output.
- App: component tests with fixture JSON.

## Risks
- Join misalignment between event and tracking frames (mitigated by milestone 1 and aggregate match rate).
- Model R² too low to separate teammates; reported openly (R4.3).
- Thin clutch sample; guardrails in R6.
- `shotQuality` incorporates information the position-only model lacks (shot type, dribbles), which caps fidelity; documented.

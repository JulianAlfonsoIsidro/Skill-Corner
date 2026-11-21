# Requirements: Clutch Shot Regret

Ground truth for schema, gotchas and sample sizes: `KIRO_CONTEXT.md` (workspace root). Do not invent fields.

## Introduction

For every shot in 10 SkillCorner ACB games, compute **decision regret** = best available shot quality − taken shot quality, then test whether regret is higher in clutch time. Shot quality for the shot taken is SkillCorner's `shotQuality` (0-100). It is extended to the four non-shooting teammates through a model trained on tracking-frame features.

The work has two parts. Part A is an offline headless Python pipeline that writes JSON to `exports/`. Part B is a read-only web app over those files. The analysis must stand without the UI.

## Glossary

- **Release frame**: tracking frame whose `frameIdx` equals the shot's `startFrame`.
- **Regret**: `best_available_quality − taken_quality`, where the best is taken over the shooter and pass-reachable teammates.
- **Clutch**: `period >= 4` AND `gameClock <= 300` AND score margin <= threshold (default 5; OT included).
- **Usable**: the shot's chance has `usable == true` (`qualityIndex >= 3`).

## Requirements

### R1. Event-to-tracking frame join (first milestone)
**User story:** As an analyst, I want a verified join between events and tracking so that every later number is trustworthy.

Acceptance criteria:
1. WHEN a shot's `startFrame` is looked up in its game's tracking data THEN the loader SHALL return the frame with `frameIdx == startFrame`.
2. WHEN the frame is returned THEN the shooter's tracked `xyz` x,y SHALL match `shots.location` within a documented tolerance, and the check SHALL be reported for a known shot.
3. WHEN a frame has empty `homePlayers`/`awayPlayers` or `ball == {}` THEN the loader SHALL treat it as dead time and refuse to use it.
4. WHEN a frame is used THEN the loader SHALL verify exactly 10 players are present.
5. The join SHALL also be checked in aggregate: the match rate over all shots of all 10 games is reported, and unmatched shots are listed with a reason.

### R2. Shot filtering
**User story:** As a judge, I want only trustworthy shots counted so that results are defensible.

1. The pipeline SHALL keep only shots whose chance has `usable == true`.
2. The pipeline SHALL exclude shots with `fouled == true`.
3. The pipeline SHALL exclude shots with null `shotQuality` from model training and from regret computation, and report how many were dropped.
4. WHEN any of the 10 players at the release frame has `isDetected == 0` or `predError` above a configured threshold THEN counterfactual scoring for that player SHALL be skipped, and the exclusion SHALL be counted.
5. Every exclusion stage SHALL log its count (funnel report) so the final sample size is traceable.

### R3. Position-based features for any player
**User story:** As an analyst, I want one feature definition that applies to shooters and non-shooters so that counterfactual scores are comparable to real ones.

1. For any offensive player at the release frame, the system SHALL compute distance to hoop, shot angle, three/two flag, closest-defender distance (min over the 5 defenders) and contest angle (whether the nearest defender is between player and hoop).
2. The feature function SHALL use only tracking positions. It SHALL NOT use `dribblesBefore`, `shotType`, `complexShotType`, `releaseTime`, or `catchAndShoot`.
3. The hoop SHALL be the offensive hoop on the negative-x side, per the coordinate convention in KIRO_CONTEXT section 3. Attack direction SHALL be validated per period rather than assumed.
4. Features computed for the shooter from tracking SHALL be the same code path used for teammates.

### R4. Quality model
**User story:** As an analyst, I want a model that reproduces `shotQuality` so that non-shooters' quality is on the same scale.

1. The system SHALL train a gradient-boosting model (or GAM) on all valid real shots (about 1459) to predict `shotQuality` from the R3 features.
2. The system SHALL hold out shots and report held-out MAE, RMSE and R². Validation SHALL be grouped by game so that no game is in both train and test.
3. IF held-out error is not tight enough to resolve differences between teammates THEN the report SHALL say so, and regret results SHALL be flagged as low-confidence.
4. The system SHALL produce SHAP values and a summary plot or table for interpretability.
5. The fitted model SHALL be saved to disk with its feature list and version.
6. For out-of-fold predictions, regret computed for training shots SHALL use predictions from models that did not see that shot's game, to avoid optimistic bias.

### R5. Regret computation
**User story:** As a coach, I want to know when a better shot was available so that I can review decisions.

1. For each shot the system SHALL score all 5 offensive players at the release frame.
2. The taken-shot value SHALL be the real `shotQuality`. The model-predicted value for the shooter SHALL also be stored so a model-vs-real gap is visible.
3. A teammate SHALL count as an option only if a passing lane exists from the ball handler's position (ball xy at release) to the teammate, based on defender proximity to the lane segment and a configurable threshold.
4. `best_available_quality` SHALL be the maximum over the shooter and pass-reachable teammates.
5. Regret SHALL be clipped below at 0 in the headline metric, or the reported metric SHALL state whether negatives are kept. The choice SHALL be documented because model error can make raw values negative.
6. Each shot row SHALL record `best_alt_player_id` and `pass_reachable`.

### R6. Clutch analysis and statistical guardrails
**User story:** As a judge, I want an honest clutch result so that I can trust the claim or its absence.

1. Each shot SHALL be labeled `is_clutch` and `clutch_margin_band` for margin thresholds 5, 6 and 10.
2. Score margin SHALL be computed from `shots` + `free_throws`, not from `chances.ptsScored`.
3. The system SHALL compare clutch and non-clutch regret at group level and SHALL bootstrap the clutch metric (resampling shots, at least 5000 draws) to give a 95% interval for the clutch mean, the non-clutch mean and their difference.
4. The system SHALL report the clutch shot count for each margin definition next to every estimate.
5. The system SHALL NOT produce per-player clutch rankings or per-player clutch statistics in any output. The player filter in the app applies to the shot set only and SHALL show the shot count with a small-sample warning.
6. A null result SHALL be reported as a null, with the interval.
7. The result SHALL be reproduced under all three margin definitions as a sensitivity table.

### R7. Export contract (A → B)
**User story:** As a front-end developer, I want a fixed JSON contract so that the app needs no analytics code.

1. `exports/shots_regret.json` SHALL be an array with one row per shot containing: `shot_id, game_id, chance_id, period, game_clock, shot_clock, shooter_id, team_id, location, three, outcome, taken_quality, best_available_quality, regret, best_alt_player_id, pass_reachable, margin, is_clutch, clutch_margin_band`.
2. `exports/frames/{shot_id}.json` SHALL contain `offense:[{player_id,x,y,quality,is_shooter,reachable}], defense:[{player_id,x,y}], ball:[x,y], hoop:[x,y]`.
3. The pipeline SHALL additionally write `exports/summary.json` with the bootstrap results, sensitivity table, funnel counts and model validation metrics, for the distribution view and reporting.
4. `shot_id` SHALL be unique across games (for example `{game_id}_{shot id}`).
5. The pipeline SHALL validate its output against a JSON schema before finishing.
6. Player ids SHALL be mapped through `player_id_aliases.csv` to `canonical_player_id` where an alias exists.

### R8. Headless operation
1. Part A SHALL run from one command (`python -m src.pipeline`) with no UI and no network.
2. Part A SHALL be deterministic given a fixed random seed.

### R9. Court replay view (Part B)
**User story:** As a coach, I want to see the court at release so that I can judge the decision myself.

1. The view SHALL draw an overhead half court showing the 5 offensive players, the defenders, the ball and the hoop at the release frame.
2. The shot taken and the best available shot SHALL both be marked and distinguishable.
3. Offensive players SHALL be colored by shot quality on a legend-labeled scale.
4. The regret value SHALL be shown prominently.
5. Teammates that were not pass-reachable SHALL be visibly marked as such.

### R10. Distribution view (Part B)
**User story:** As a judge, I want to see the clutch vs non-clutch regret side by side with uncertainty.

1. The view SHALL show the regret distribution for clutch and non-clutch shots next to each other.
2. The view SHALL show the bootstrap confidence band read from `summary.json`, and the shot count of each group.
3. IF the clutch group is smaller than 50 shots THEN the view SHALL show a warning.

### R11. Filters (Part B)
1. The app SHALL provide a clutch toggle, a margin slider (restricted to values for which the data exports a band), a game picker and a player picker.
2. Filters SHALL apply to the distribution view and the shot inspector.
3. WHEN a filter is applied THEN the app SHALL show the number of matching shots.

### R12. Shot inspector (Part B)
**User story:** As an analyst, I want to find the biggest-regret shots quickly.

1. The app SHALL show a sortable table of shots with at least game, period, clock, shooter, taken quality, best available quality and regret.
2. Clicking a row SHALL load that shot in the court replay view.

### R13. Separation of concerns
1. Part B SHALL only read files in `exports/` and SHALL NOT compute counterfactuals, train, or read raw tracking.
2. Part A SHALL NOT import anything from the app.

## Out of scope
Per-player clutch rankings, live data, rebuilding a generic shot-quality model for shots already taken, defensive or rebounding value, multi-step action sequences.

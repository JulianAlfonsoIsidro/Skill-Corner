# Implementation Plan: Clutch Shot Regret

Ordering: Part A first and headless, Part B last. Milestone 1 gates everything.

> Milestone 1 result (2026-11-19): `startFrame == frameIdx` confirmed, and the clock matches the event clock exactly. Shooter tracked xy equals `shots.location` (median 0.00 ft, p99 1.38 ft) for 1433/1433 shots that have a location (26 of 1459 have `location == null`), **but only after a per-(game, team, period) 180° flip**. `shots.location` is normalised so offense attacks -x; raw tracking is not. `loader.attack_flip_map` computes the flip. Every later frame consumer (features, regret, export) must apply it to all 10 players and the ball.

- [x] 1. Project scaffolding (src/config.py done; requirements.txt, schemas/ and tests/ still to add)
  - Create `src/`, `tests/`, `schemas/`, `exports/`, `models/`; `requirements.txt` (pandas, numpy, scikit-learn, shap, jsonschema, joblib, matplotlib, pytest); `src/config.py` with paths, seed, thresholds.
  - Confirm tracking files are real (not LFS stubs, > 1 MB) in a `check_data` helper.
  - _Requirements: R8_

- [x] 2. MILESTONE 1: loader and frame join (2.1-2.3 done, 2.4 tests pending)
  - [x] 2.1 Implement `loader.py`: events, game data, streaming `TrackingIndex`, `get_frame`, `is_valid`, `positions_at`
    - Handle dead-time frames and verify 10 players
    - _Requirements: R1.1, R1.3, R1.4_
  - [x] 2.2 Write `validate_join.py`: pick one known shot, load `startFrame`, fetch the tracking frame, check shooter xy against `shots.location`, print tolerance and result
    - Determine the tolerance empirically, and confirm the coordinate and direction conventions
    - _Requirements: R1.2_
  - [x] 2.3 Run the aggregate join check over all shots in the 10 games; report match rate and unmatched reasons
    - If the match is poor, test off-by-N frame offsets before proceeding
    - _Requirements: R1.5_
  - [x] 2.4 Tests for dead-time and short-roster handling
  - CHECKPOINT: do not continue until the join is confirmed.

- [x] 3. Shot table
  - [x] 3.1 `shots.py`: join shots, chances, possessions; add `usable`, `fouled`, offensive team from roster
    - _Requirements: R2.1, R2.2, R2.3_
  - [x] 3.2 Running score from shots + free throws; per-shot margin; `is_clutch` and `clutch_margin_band`
    - Check final scores against `data/matches.json` `home_score`/`away_score`
    - _Requirements: R6.1, R6.2_
  - [x] 3.3 Funnel report; confirm counts against the expected ~1459 shots and 87/101/144 clutch shots
    - _Requirements: R2.5, R6.4_
  - [x] 3.4 Alias mapping from `player_id_aliases.csv`
    - _Requirements: R7.6_

- [x] 4. Features
  - [x] 4.1 Determine attack direction per team per period and normalise coordinates so offense attacks negative x
    - _Requirements: R3.3_
  - [x] 4.2 `features.py` with the five features; no shooter-only fields; assertion test on feature names
    - _Requirements: R3.1, R3.2, R3.4_
  - [x] 4.3 Cross-check: feature distance/three against `shots.distance` and `shots.three` for shooters
    - _Requirements: R3.1_
  - [x] 4.4 Unit tests on hand-built frames (contest angle, defender between)

- [x] 5. Quality model
  - [x] 5.1 Build the training table (shooter features at release → `shotQuality`)
  - [x] 5.2 `model.py`: HistGradientBoosting, GroupKFold by game, metrics, out-of-fold predictions
    - _Requirements: R4.1, R4.2, R4.6_
  - [x] 5.3 SHAP summary and persisted model
    - _Requirements: R4.4, R4.5_
  - [x] 5.4 Write the held-out validation note (include the low-confidence flag logic)
    - _Requirements: R4.3_

- [x] 6. Regret
  - [x] 6.1 Detection/`predError` gate and its counters
    - _Requirements: R2.4_
  - [x] 6.2 Pass-reachability gate, with unit tests (defender in lane, behind passer, beyond max distance)
    - _Requirements: R5.3_
  - [x] 6.3 `regret.py`: score 5 players, best available, regret, `regret_raw`, `best_alt_player_id`
    - _Requirements: R5.1, R5.2, R5.4, R5.5, R5.6_
  - [x] 6.4 Sanity review: inspect the 20 highest-regret shots by hand, check for geometry bugs

- [x] 7. Statistics
  - [x] 7.1 `stats.py`: bootstrap CIs, difference CI, permutation test
    - _Requirements: R6.3_
  - [x] 7.2 Sensitivity table over margin bands 5/6/10, plus lane-radius sensitivity
    - _Requirements: R6.4, R6.7_
  - [x] 7.3 Confirm no function or output exposes per-player clutch stats
    - _Requirements: R6.5_

- [x] 8. Export and pipeline
  - [x] 8.1 JSON schemas for shots, frames and summary
  - [x] 8.2 `pipeline.py` orchestration and atomic export; schema validation
    - _Requirements: R7.1–R7.5, R8.1, R8.2_
  - [x] 8.3 Run the full pipeline; verify the determinism of two consecutive runs
  - [x] 8.4 Write `RESULTS.md`: findings, intervals, null if applicable, limitations (static counterfactual, model fidelity)
    - _Requirements: R6.6_
  - CHECKPOINT: results exist and are reviewable with no UI.

- [x] 9. Web app scaffold
  - Vite + React + TS in `web/`; copy or link `exports/` to `web/public/exports`; data store loading both JSON files
  - _Requirements: R11, R13_

- [x] 10. Court replay view
  - SVG half court, player coloring, shooter and best-alternative markers, non-reachable styling, regret label
  - _Requirements: R9_

- [x] 11. Shot inspector
  - Sortable table, row click selects shot and loads its frame file
  - _Requirements: R12_

- [x] 12. Filters and distribution view
  - [x] 12.1 Clutch toggle, margin slider, game and player pickers, match count, small-sample warnings
    - _Requirements: R11_
  - [x] 12.2 Distribution view with CI band from `summary.json` and the small-n warning
    - _Requirements: R10_

- [x] 13. Final checks
  - App only fetches from `exports/`; no per-player clutch aggregates shown; README with run instructions (`python -m src.pipeline`, then `npm run dev` in `web/`)
  - _Requirements: R6.5, R13_

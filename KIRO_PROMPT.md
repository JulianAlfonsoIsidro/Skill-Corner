# Kiro prompt — Clutch Shot Regret

Paste this into Kiro to kick off spec generation. It references `docs/KIRO_CONTEXT.md`
in this repo for the exact data schema; keep that file in the workspace so Kiro reads it.

---

Build a basketball analytics project called **Clutch Shot Regret** on SkillCorner ACB
open-data tracking (10 games). Read `docs/KIRO_CONTEXT.md` in this repo first — it has the
full data schema, join keys, gotchas, clutch definition, measured sample sizes, and the
exported JSON contract. Treat that file as ground truth and do not invent fields.

## Goal
For every shot taken, compute whether it was the best available shot on the floor at the
moment of release, and measure **decision regret** = best-available shot quality − taken
shot quality. Then test whether regret increases in clutch time (period >= 4, last 5
minutes, close margin). Use SkillCorner's existing `shotQuality` (0-100) as the value of
the shot taken, and extend it to the non-shooting teammates using their tracked positions.

## Build it in two clearly separated parts

### Part A — offline Python pipeline (`src/`, run once, outputs JSON to `exports/`)
1. `loader.py` — load `{id}_dynamic_events.json` and the gzipped tracking JSONL; provide a
   function returning all 10 player positions + ball at a given `frameIdx`. Handle dead-time
   frames (empty player arrays) and verify 10 players before use.
2. `features.py` — for ANY player at the release frame, compute: distance to hoop, shot
   angle, three/two, closest-defender distance (min over the 5 defenders in the frame),
   contest angle (is nearest defender between player and hoop). Features must be identical
   for shooter and non-shooters. Do NOT use shooter-only fields (dribblesBefore, shotType,
   releaseTime).
3. `model.py` — train a model on all real shots to reproduce `shotQuality` from those frame
   features (gradient boosting or a GAM; add SHAP for interpretability). Hold out shots to
   validate it reproduces `shotQuality` tightly. Save the fitted model.
4. `regret.py` — at each shot's release frame, score all 5 offensive players through the
   model, pick the best, compute regret = best − taken. Add a pass-reachability gate (a
   teammate only counts if a passing lane exists) so unreachable players don't inflate the
   best-available value.
5. `pipeline.py` — orchestrate over all 10 games; write `exports/shots_regret.json` and
   `exports/frames/{shot_id}.json` per the contract in KIRO_CONTEXT section 7.

### Part B — thin web app (reads `exports/*.json` only; never computes counterfactuals)
- Court replay view: overhead court at the release frame, 5 offensive players, the shot
  taken and the best available shot both marked, colored by shot quality, regret value
  called out.
- Distribution view: regret distribution clutch vs non-clutch side by side, with a bootstrap
  confidence band.
- Filters: clutch toggle, margin slider, game picker, player picker.
- Shot inspector: sortable table of shots by regret; clicking a row loads it in the replay.

Hard rule: Part A writes files, Part B only reads them. The analysis must stand without the UI.

## Statistical guardrails (bake into the spec)
- Clutch sample is ~87-144 shots total. Support GROUP-level clutch vs non-clutch claims only,
  NOT per-player clutch rankings. Train on all ~1459 shots, apply to the clutch subset.
- Bootstrap the clutch regret metric for confidence bands. A well-argued null is acceptable.
- Filter to `usable == true` chances and gate on `isDetected`/`predError` for counterfactual
  positions.

## Deliverables
Generate the three Kiro specs: **requirements** (user stories for an analyst/coach/judge),
**design** (module boundaries, the A→B JSON contract, data flow), and **tasks** (ordered,
starting with the loader + frame join as the first validated milestone).

Tech: Python 3 + pandas + scikit-learn for Part A. For Part B pick a lightweight stack
(React or plain HTML/JS + a court-drawing lib). Keep Part A runnable headless so results
exist before any UI.

First milestone before anything else: prove the event→tracking frame join on a known shot
(load its `startFrame`, pull that tracking frame, confirm the shooter's tracked xy matches
`shots.location`). Everything depends on that join being correct.

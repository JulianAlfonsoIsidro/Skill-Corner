# Sanity review of the highest-regret shots (task 6.4, R5)

Source: `python -m src.sanity_review` (calls `src.regret.run_regret` on the 10 real games, 1060 scored shots).
Raw data: `models/sanity_review_data.json`. Coordinates are normalised (offense attacks -x, hoop at (-40.75, 0)), feet.
Quality is `shotQuality` on a 0-100 scale. "Alt" is the best-alternative player.

## Top 20 by regret

| # | shot_id | per | clock (s) | margin | shooter | alt | shooter xy | alt xy | ball xy | taken q | best q | regret | d hoop shooter | d hoop alt | pass len | def→alt | def→lane | reach |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | shot-114243-4-145 | 4 | 164.5 | 25 | 59184 | 59183 | (-40.4, 2.2) | (-42.4, -4.4) | (-39.5, -1.5) | 26.7 | 100.3 | 73.6 | 2.3 | 4.7 | 4.1 | 9.5 | 6.1 | Y |
| 2 | shot-114243-4-133 | 4 | 334.3 | 21 | 59221 | 28648 | (-43.0, -0.5) | (-42.6, 6.9) | (-42.2, 1.0) | 13.6 | 72.0 | 58.5 | 2.3 | 7.1 | 5.9 | 7.9 | 4.1 | Y |
| 3 | shot-188630-1-29 | 1 | 50.0 | 7 | 59162 | 34962 | (-43.7, -6.1) | (-37.9, -0.6) | (-41.4, -3.6) | 15.4 | 73.0 | 57.6 | 6.7 | 2.9 | 4.5 | 4.9 | 3.6 | Y |
| 4 | shot-114099-2-55 | 2 | 335.9 | 3 | 18363 | 59132 | (-43.4, 22.8) | (-43.1, -2.3) | (-42.5, 22.9) | 40.0 | 97.5 | 57.5 | 23.0 | 3.3 | 25.2 | 8.5 | 5.1 | Y |
| 5 | shot-178442-1-31 | 1 | 64.3 | 6 | 35821 | 35376 | (-38.6, 22.9) | (-41.3, 1.9) | (-37.9, 23.2) | 48.1 | 97.5 | 49.5 | 23.0 | 2.0 | 21.5 | 4.6 | 4.6 | Y |
| 6 | shot-179612-3-104 | 3 | 40.0 | 7 | 22729 | 59126 | (-10.7, 2.5) | (-38.9, -7.6) | (-9.9, 0.1) | 19.3 | 63.1 | 43.8 | 30.2 | 7.8 | 29.9 | 9.0 | 4.4 | Y |
| 7 | shot-188630-2-63 | 2 | 53.5 | 15 | 59157 | 32336 | (-38.9, 4.1) | (-41.0, 0.2) | (-39.5, -0.1) | 35.0 | 78.5 | 43.4 | 4.5 | 0.3 | 1.4 | 3.7 | 3.6 | Y |
| 8 | shot-114234-4-116 | 4 | 471.2 | 4 | 59106 | 59107 | (-41.2, 3.9) | (-39.2, -3.8) | (-39.7, 1.1) | 49.5 | 91.3 | 41.8 | 3.9 | 4.1 | 5.0 | 6.4 | 3.2 | Y |
| 9 | shot-184439-1-5 | 1 | 512.5 | 3 | 59117 | 34854 | (-40.3, -1.0) | (-36.8, -22.5) | (-40.4, 0.7) | 4.5 | 42.5 | 37.9 | 1.1 | 22.9 | 23.5 | 8.2 | 2.0 | Y |
| 10 | shot-184439-4-138 | 4 | 20.7 | 5 | 59174 | 34919 | (-20.4, 18.9) | (-23.4, -7.7) | (-19.8, 18.6) | 14.1 | 46.4 | 32.3 | 27.8 | 18.9 | 26.6 | 8.2 | 3.7 | Y |
| 11 | shot-188630-2-62 | 2 | 54.4 | 15 | 32336 | 59156 | (-38.2, -1.1) | (-39.1, -6.3) | (-39.0, -2.1) | 25.6 | 57.2 | 31.6 | 2.8 | 6.5 | 4.2 | 4.7 | 2.6 | Y |
| 12 | shot-114243-3-88 | 3 | 403.5 | 11 | 25271 | 28247 | (-41.7, 5.8) | (-42.5, 9.1) | (-38.9, 9.3) | 15.9 | 45.9 | 29.9 | 5.9 | 9.2 | 3.6 | 5.0 | 2.0 | Y |
| 13 | shot-188630-3-69 | 3 | 492.4 | 14 | 59163 | 59160 | (-16.1, 1.3) | (-34.3, -19.9) | (-15.1, 0.7) | 22.9 | 52.3 | 29.4 | 24.7 | 20.9 | 28.2 | 10.6 | 3.5 | Y |
| 14 | shot-179612-4-141 | 4 | 37.0 | 8 | 22729 | 59127 | (-19.4, 5.5) | (-35.0, 5.8) | (-18.2, 4.1) | 12.0 | 41.2 | 29.2 | 22.1 | 8.2 | 16.9 | 3.9 | 3.3 | Y |
| 15 | shot-114099-4-149 | 4 | 11.6 | 4 | 59134 | 22895 | (-17.7, -6.4) | (-37.0, -22.3) | (-18.0, -8.3) | 12.7 | 40.1 | 27.3 | 24.0 | 22.6 | 23.5 | 6.6 | 1.2 | Y |
| 16 | shot-178442-1-1 | 1 | 558.0 | 3 | 23056 | 35376 | (-23.6, -14.8) | (-35.2, -22.8) | (-22.0, -16.8) | 17.8 | 45.1 | 27.3 | 22.6 | 23.4 | 14.5 | 8.8 | 3.5 | Y |
| 17 | shot-188630-2-47 | 2 | 332.8 | 14 | 59160 | 59290 | (-39.8, -5.2) | (-32.5, 3.9) | (-40.5, -4.5) | 27.9 | 55.2 | 27.3 | 5.3 | 9.1 | 11.6 | 8.2 | 1.2 | Y |
| 18 | shot-114243-3-83 | 3 | 469.7 | 14 | 35806 | 18503 | (-34.7, 2.1) | (-28.5, -1.3) | (-34.2, 0.4) | 24.5 | 51.5 | 27.0 | 6.4 | 12.3 | 5.9 | 7.4 | 2.6 | Y |
| 19 | shot-184439-4-140 | 4 | 12.4 | 7 | 25431 | 59175 | (-18.3, -4.3) | (-17.8, 11.5) | (-17.9, -7.8) | 13.8 | 40.7 | 26.9 | 22.8 | 25.7 | 19.3 | 8.5 | 3.4 | Y |
| 20 | shot-184439-2-44 | 2 | 399.2 | 9 | 59119 | 59121 | (-37.9, -1.4) | (-37.6, -22.6) | (-38.7, -0.9) | 22.6 | 49.1 | 26.5 | 3.2 | 22.8 | 21.7 | 13.5 | 3.1 | Y |

Clock is `startGameClock` as stored in the events (seconds). Ball-to-shooter distance in these rows is 0.7-4.5 ft; shooter xy equals the event `location` to 0.0 ft in every row but one (0.3 ft).

## Hand inspection

- **Flip / side / hoop end.** All 20 shooters and all 20 alts are on the attacking half (x < 0 or near the hoop at -40.75) and shooter distance to the hoop matches the shot type: layups and putbacks at 1-7 ft, corner threes at 23 ft (rows 4, 5), long threes at 22-30 ft. Across all 1060 shots the normalised shooter xy matches the event `shots.location` (median 0.0 ft, p95 0.34 ft, none above 3 ft). The flip and the hoop position are correct.
- **Ball at the shooter.** Ball-to-shooter distance has median 1.4 ft, p95 3.3 ft, 6.9% above 3 ft and 0.8% above 6 ft. The release frame sits a few frames after hands leave the ball, so a small offset is expected. Not a bug. The pass length for the lane test is measured from the ball, as designed.
- **Teammates behind the baseline / out of bounds.** None of the 20 alts is out of bounds, and none of the 1060 best alternatives is (|x| > 46.5 or |y| > 25). Across all frames 9 of 5300 offensive and 3 of 5300 defensive positions exceed the court by up to about 3.5 ft (e.g. x = -49.5), which is tracking noise or inbounding players. These players were never selected as best alt.
- **Lane gate.** Every top-20 alt has nearest-defender-to-lane distance of 1.2 ft or more. Lane distance here is to the clamped segment, so values below 3.0 ft (rows 9, 12, 15, 17, 18...) are defenders beside or behind the receiver or passer (projection outside (0, 1)), which the gate intentionally ignores; no defender with t in (0, 1) is within 3 ft. No misfire seen. Several lanes are short passes of 1.4-6 ft where the "lane" is almost nothing, which is the static-counterfactual weakness below, not a gate bug.
- **Alt plausibility.** Positions are real teammate positions in plausible spots (corner threes, cutter at the rim, trailing big). Nothing is stacked on the shooter.
- **Model extrapolation.** Row 1 has the highest predicted quality, 100.3, which is above the maximum observed `shotQuality` (99.5; the only value above 100 in the data). It is a tree-model overshoot of 0.8, immaterial. The more relevant effect: 9 of the top 20 alts stand within 8 ft of the hoop with a defender 4-10 ft away. The model scores such a spot at 70-100 because open attempts at the rim are mostly made in training. Real shots from 0-6 ft have mean quality 55 and many are contested putbacks or tip-ins (rows 1, 2, 9, 11 have the shooter 1-3 ft from the hoop at quality 5-27). Handing the ball to a second player already at the rim is rarely feasible, so regret there is inflated.

## Broader checks (1060 scored shots)

| check | result |
|---|---|
| shooter xy vs event location | median 0.0 ft, p95 0.34 ft, 0 above 3 ft |
| ball xy vs shooter xy | median 1.4 ft, p95 3.3 ft, 6.9% > 3 ft, 0.8% > 6 ft |
| positions outside court (±47.2 x, ±25 y) | 9 offense, 3 defense out of 10,600 (max about 3.5 ft out) |
| best alt outside court | 0 |
| shooters in the defensive half after flip | 5 (x between 1 and 24; real long shots, since xy equals event location) |
| share of shots with regret > 0 | 34.2% (363 shots); median 8.6, p90 20.8, p99 52.5 |
| best available quality above 100 | 1 shot (100.33) |
| regret > 0 where alt within 6 ft of hoop | 6.6% of those shots; mean regret 3.52 overall, 4.11 excluding alt within 6 ft of hoop |

Spearman correlation of regret (all shots) with possible artifacts: pass length +0.79, number of reachable teammates +0.54, defender distance to alt +0.51, taken quality -0.44, predicted taken quality -0.30, distance of alt to hoop +0.30, ball-to-shooter distance +0.03.

Interpretation: the correlation with pass length is mostly because alt = shooter gives regret 0 and pass length 0. Among the 363 shots with regret > 0 the Spearman correlations are weak for pass length (-0.01) and alt distance to hoop (-0.24); alt quality is +0.44. The ball-to-shooter offset is uncorrelated with regret (+0.03), so the release-frame offset does not drive the metric. The negative correlation with taken quality is mechanical (low taken quality leaves room for regret) and is expected.

## Conclusion

No geometry bug found. Flip, hoop end, ball and shooter alignment, court bounds, and the lane gate all behave as designed, so no code change and no regression test were needed. Only `src/sanity_review.py` (and a small helper test, `tests/test_sanity_review.py`) were added.

## Caveats for RESULTS.md

1. The counterfactual is static and does not ask whether the receiver can catch and finish. The largest regret values come from shooters with low realised quality (putbacks, tip-ins, contested layups at 1-7 ft, 5-35 quality) paired with a teammate near the rim scored at 70-100. Present the top regret shots as "upper-bound-style", not as errors.
2. Predicted quality is position-only; it cannot see shot type or dribbles (design R3.2), so rim shots from rebounds are scored as if they were open set plays.
3. Model output slightly exceeds the observed range (max 100.3 vs 99.5); regret is not clipped from above, effect negligible.
4. Release-frame ball positions are 1-4 ft from the shooter; the pass segment starts at the ball, not the shooter.
5. A few tracked positions sit up to 3.5 ft outside the court. No best alt was affected.
6. Shot context in the top 20: 14 of 20 occur with a margin above 5, so clutch status should not be inferred from this list.

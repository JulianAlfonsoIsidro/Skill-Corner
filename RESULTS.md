# Clutch Shot Regret: Results

All numbers come from `exports/summary.json` (seed 42, 5000 bootstrap resamples, 95% percentile CIs, lane radius 3 ft, max pass distance 50 ft, pred-error max 2.0). Regret is in the same units as `shotQuality` (points scale used by the dataset).

## Headline

**No detectable clutch effect.** In every margin band, clutch shots show a slightly higher mean regret than non-clutch shots, but every 95% CI for the difference includes 0 and every permutation p-value is above 0.19. The data are compatible with no difference and with a difference of a couple of points in either direction. This is a null result, not evidence of no effect.

## Data funnel

| Stage | n |
|---|---|
| All shots | 1459 |
| Usable chance | 1366 |
| Not fouled | 1234 |
| Dropped: null shotQuality | 21 |
| shotQuality present | 1213 |
| Dropped: shooter not detected or prediction error | 153 (74 not detected, 79 prediction error) |
| **Training / regret rows exported** | **1060** |

Teammates skipped during counterfactual scoring: 248 not detected, 48 prediction error. Other drop reasons (dead time, short roster, no ball, missing, shooter not in frame) were 0.

## Shot-quality model

HistGradientBoosting, 5-fold GroupKFold by game, out-of-fold predictions used for regret.

| Metric | Pooled | Per-fold range |
|---|---|---|
| MAE | 8.09 | 7.51 to 8.95 |
| RMSE | 12.02 | 10.98 to 12.82 |
| R² | 0.566 | 0.435 to 0.630 |

**Low-confidence flag: raised.** The noise of a difference between two predictions (√2 × RMSE = 16.99) is 1.77 times the typical gap between teammates' predicted quality (9.61), above the limit of 1.0. R² (0.566) is above the 0.3 minimum, so the flag comes from the noise-to-gap ratio alone. Individual regret values are therefore noisy, and the model cannot reliably separate teammates whose true quality differs by less than about 17 points.

## Clutch vs non-clutch (headline regret, lane radius 3 ft)

Clutch means period ≥ 4, ≤ 300 s on the game clock, and absolute score margin within the band.

| Margin | n clutch | n non-clutch | Mean regret, clutch [95% CI] | Mean regret, non-clutch [95% CI] | Difference [95% CI] | Permutation p |
|---|---|---|---|---|---|---|
| ≤ 5 | 72 | 988 | 4.14 [2.54, 5.93] | 3.48 [3.02, 3.96] | +0.66 [-1.00, 2.53] | 0.472 |
| ≤ 6 | 81 | 979 | 4.07 [2.60, 5.72] | 3.48 [3.02, 3.96] | +0.60 [-0.94, 2.31] | 0.491 |
| ≤ 10 | 115 | 945 | 4.38 [3.06, 5.79] | 3.42 [2.95, 3.93] | +0.96 [-0.46, 2.43] | 0.200 |

Share of shots with regret > 0 (clutch vs non-clutch): 38.9% vs 33.9% (≤ 5), 40.7% vs 33.7% (≤ 6), 40.9% vs 33.4% (≤ 10). Share with regret > 10: 18.1% vs 13.6%, 17.3% vs 13.6%, 18.3% vs 13.3%.

The direction is consistent (clutch higher) and the point estimate grows with the wider band, but the intervals are wide and all contain 0. With n = 72 to 115 clutch shots, the study can only rule out large effects (roughly more than 2.5 points of mean regret).

Note that overall mean regret is only 3.52 and 34.2% of shots have any positive regret, so most shots show no better reachable option.

## Sensitivity checks

**Comparing teammates against the shooter's predicted quality** (removes model bias from the difference). Regret is smaller overall and the clutch difference shrinks and changes sign:

| Margin | Difference [95% CI] | Permutation p |
|---|---|---|
| ≤ 5 | +0.06 [-1.21, 1.49] | 0.933 |
| ≤ 6 | -0.13 [-1.32, 1.21] | 0.848 |
| ≤ 10 | +0.27 [-0.81, 1.44] | 0.669 |

This weakens the headline direction: part of the small positive difference in the main table may come from a gap between the model and the real `shotQuality`, not from shot selection.

**Lane radius** (margin ≤ 5 / ≤ 6 / ≤ 10 differences):

| Radius | Mean regret | Share regret > 0 | Diff ≤ 5 [CI] | Diff ≤ 6 [CI] | Diff ≤ 10 [CI] |
|---|---|---|---|---|---|
| 2 ft | 6.13 | 49.2% | +0.54 [-1.43, 2.67] (p 0.659) | +0.40 [-1.42, 2.34] (p 0.727) | +0.47 [-1.24, 2.26] (p 0.638) |
| 3 ft (default) | 3.52 | 34.2% | +0.66 [-1.00, 2.53] (p 0.472) | +0.60 [-0.94, 2.31] (p 0.491) | +0.96 [-0.46, 2.43] (p 0.200) |
| 4 ft | 2.18 | 21.1% | -0.01 [-1.19, 1.36] (p 0.994) | -0.14 [-1.26, 1.09] (p 0.861) | +0.27 [-0.75, 1.43] (p 0.685) |

The overall level of regret depends strongly on lane radius (2.18 to 6.13), while the clutch conclusion (CI includes 0 everywhere) does not.

## Method choices

- **Regret clipping.** Headline regret is `max(0, best − taken)` (`regret_clipped_at_zero: true`). Unclipped `regret_raw` is exported. Clipping means the metric measures only missed better options and never rewards a shot for beating its alternatives. It also raises the mean relative to the raw value.
- **Reachability gate.** A teammate counts only if no defender is within the lane radius of the pass segment, the defender projects between the endpoints, and the pass is under 50 ft. The shooter is always reachable.
- **Out-of-fold predictions** score every training shot, so no shot is scored by a model that trained on its game.

## Limitations

1. **Static counterfactual.** Regret is computed from the frame at release. It ignores the time cost of the pass, defender rotation after the pass, and the teammate's catch-and-shoot skill. It is an upper-bound-style indicator of a missed option, not the true value of passing.
2. **Model fidelity.** R² is about 0.57 (0.43 to 0.63 across folds). `shotQuality` includes information that position-only features lack, such as shot type and dribbles. The low-confidence flag is raised, so per-shot regret is noisy and small differences are not interpretable.
3. **Thin clutch sample.** 72 to 115 clutch shots out of 1060, drawn from a limited set of games. Intervals are wide, and the three margin bands overlap heavily (the ≤ 5 shots are a subset of the ≤ 10 shots), so they are not independent confirmations.
4. **Selection by detection.** 153 shots were dropped because the shooter was not detected or had a large prediction error, and 296 teammate evaluations were skipped. If these drops differ between clutch and non-clutch moments, results could be biased. This was not tested.
5. **No per-player clutch statistics.** The analysis is pooled across all players. Per-player clutch regret is not computed or reported, because per-player clutch samples would be far too small to support any claim, and no function in the code produces them.
6. **Observational.** The numbers describe associations in this sample. They say nothing about causes of shot selection, and they do not evaluate any individual player's decisions.

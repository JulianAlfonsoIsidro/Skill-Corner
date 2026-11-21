# Shot-quality model: held-out validation note (R4.3)

All numbers come from the real data (10 games), produced by `python -m src.validation`
(raw output in `models/validation_report.json`).

## Setup
- Model: `HistGradientBoostingRegressor`, 6 position-only features, target `shotQuality`.
- Training rows: 1060 (funnel: 1459 shots, 1366 usable, 1234 not fouled, 1213 with `shotQuality`, 153 dropped for shooter not detected or `predError` > 2 ft).
- Validation: 5-fold `GroupKFold` by `game_id`, 10 games, so no game is in both train and test. Metrics are pooled over the out-of-fold (OOF) predictions.
- Target: mean 43.57, std 18.25.

## Held-out metrics
| | MAE | RMSE | R² |
|---|---|---|---|
| Pooled OOF | 8.09 | 12.02 | 0.566 |

Per fold (2 games each):

| fold | MAE | RMSE | R² |
|---|---|---|---|
| 1 | 8.52 | 12.44 | 0.565 |
| 2 | 7.51 | 10.98 | 0.630 |
| 3 | 7.91 | 12.06 | 0.562 |
| 4 | 7.59 | 11.67 | 0.611 |
| 5 | 8.95 | 12.82 | 0.435 |

Spread: MAE 7.51 to 8.95, RMSE 10.98 to 12.82, R² 0.435 to 0.630. With two games per fold, the spread is noisy, and fold 5 is clearly the weakest.

## Calibration (OOF predictions in 5 equal-count bins)
| bin | n | mean predicted | mean actual | bias (pred − actual) |
|---|---|---|---|---|
| 1 (lowest) | 212 | 28.85 | 30.87 | −2.02 |
| 2 | 212 | 35.58 | 36.06 | −0.48 |
| 3 | 212 | 39.56 | 39.82 | −0.26 |
| 4 | 212 | 45.23 | 44.87 | +0.36 |
| 5 (highest) | 212 | 69.32 | 66.25 | +3.07 |

Overall mean residual (actual − predicted) is −0.14, so there is no global bias. The model is mildly over-spread at the extremes: it over-predicts the top bin by about 3 points and under-predicts the bottom bin by about 2. The top bin matters most for regret, because the best available alternative is a maximum over predictions, and a maximum picks up positive prediction error. Expect regret to be biased upward somewhat.

## SHAP notes (mean |SHAP|, final model, 1060 rows)
| feature | mean abs SHAP |
|---|---|
| dist_to_hoop | 9.78 |
| closest_def_dist | 6.02 |
| shot_angle | 1.87 |
| defender_between | 1.79 |
| contest_angle | 1.52 |
| is_three | 0.00 |

- Distance to hoop and closest defender distance carry nearly all the signal.
- `is_three` has zero importance. It is a deterministic function of position (arc/corner geometry), so `dist_to_hoop` plus `shot_angle` already encode it. It is redundant, not wrong. It can stay for interpretability or be dropped.
- Plot: `models/shap_summary.png`; values: `models/shap_summary.json`.

## Low-confidence flag
Rule (implemented in `src/validation.py: decide_low_confidence`, thresholds in `src/config.py`):

1. Regret compares predicted quality between players in the same shot. The error of a difference of two independent predictions is about `sqrt(2) × RMSE` (a conservative assumption; errors for teammates in the same frame are probably positively correlated, which would lower it).
2. `typical_teammate_gap` = median over shots of the median pairwise absolute difference between the 5 offensive players' predicted qualities at release.
3. Flag `low_confidence` if `sqrt(2) × RMSE > LOW_CONF_NOISE_RATIO × typical_teammate_gap` (default ratio 1.0), or if `R² < LOW_CONF_MIN_R2` (default 0.3).

Outcome on the real data:
- `sqrt(2) × RMSE` = 16.99; typical teammate gap = 10.16; ratio = 1.67 (limit 1.0). R² 0.566 is above 0.3.
- **`low_confidence = true`.** Model error is larger than the typical difference between teammates, so single-shot regret values cannot be resolved reliably. Report regret only in aggregate (clutch vs non-clutch with intervals), label it low-confidence everywhere, and do not read individual shots as proof of a bad decision. Aggregate comparisons are less affected, since the model's errors affect clutch and non-clutch shots alike, but a systematic upward bias from the max operation (see calibration) applies to both.

## Limitations
- Position-only features (R3.2): the model never sees shot type, dribbles before the shot, release time or catch-and-shoot. `shotQuality` in the data does incorporate such information, which caps fidelity (R² 0.57) and is a main reason for the unexplained variance.
- Only 10 games and 1060 rows; per-fold metrics vary because each fold holds two games.
- 153 shots were excluded because the shooter was not detected or had `predError` above 2 ft, so the model is trained on well-tracked shots only.
- Teammate predictions come from the final model (fit on all rows) for the gap estimate; teammates are scored on positions where they were not shooting, so the model is applied slightly out of its training distribution (catch-and-shoot context is unknown).
- The teammate gap uses model predictions, which are themselves shrunk toward the mean relative to true quality (OOF prediction std 15.5 vs target std 18.2), so the true gaps are probably a bit larger than 10.16. The flag would still trigger unless the gap were above 17.0.

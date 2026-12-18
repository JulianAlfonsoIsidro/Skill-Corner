# Clutch Shot Regret

This project asks whether ACB shots taken in high-pressure, close-score situations show more missed passing value than similar non-clutch shots. It combines event and player-tracking data into a position-only shot-quality model, identifies reachable teammates as static pass alternatives, and exports group-level regret statistics for a browser dashboard.

**Main result:** no detectable clutch effect was found. At a 5-point margin, the estimated mean-regret difference was **+0.66 points** (95% CI: **-1.00 to +2.53**, permutation p = 0.472). The confidence interval includes zero for all tested margin bands. This is a null result, not evidence that clutch shooting is unchanged.

## Method

Clutch means period 4 or later, 300 seconds or less remaining, and an absolute score margin within the selected band. Regret is:

`max(0, predicted quality of the best reachable option - observed quality of the taken shot)`

A teammate is reachable only when the pass is at most 50 feet and no defender is within 3 feet of the pass segment. The default model is HistGradientBoosting with five-fold GroupKFold validation by game. Predictions are out-of-fold, so every shot is scored by a model that did not train on its game.

The pipeline produces 1,060 regret rows from 1,459 shots after chance, detection, prediction-error, and schema validation filters. The model has pooled RMSE 12.02 and R² 0.566. The study raises a low-confidence flag because the estimated difference noise is 1.77 times the typical gap between teammate predictions.

| Margin (points) | Clutch / non-clutch n | Mean difference [95% CI] | Permutation p |
|---:|---:|---:|---:|
| 5 | 72 / 988 | +0.66 [-1.00, +2.53] | 0.472 |
| 6 | 81 / 979 | +0.60 [-0.94, +2.31] | 0.491 |
| 10 | 115 / 945 | +0.96 [-0.46, +2.43] | 0.200 |

## Reproduction

The competition datasets are intentionally not included. Place the provided data under `data/` with the expected match and aggregate files, install dependencies, and run:

```bash
pip install -r requirements.txt
python -m src.pipeline
python -m pytest
cd web
npm install
npm run dev
```

`src/` contains loading, feature engineering, validation, training, counterfactual scoring, uncertainty, and export code. `tests/` contains the model and pipeline test suite. `exports/` contains validated demo results and frame replay JSON for the dashboard; it is replaced when the pipeline reruns. `web/` is a React/Vite viewer that reads only exported JSON.

To create a static dashboard:

```bash
cd web
npm run build
```

## Interpretation and limitations

Regret is a static, upper-bound-style indicator: it ignores pass travel time, post-release defender rotation, and catch-and-shoot skill. It does not identify poor individual decisions. Shot-quality predictions omit untracked features such as dribble count and shot type, and the low-confidence flag means individual differences are noisy. Shot-quality intervals are validated on observed shooter shots, not hypothetical teammate positions. Candidate-player prediction errors are approximated as independent. Sensitivity checks show that lane radius changes the overall level of regret, but the clutch conclusion remains non-significant.

Bootstrap confidence intervals use 5,000 resamples and seed 42. All reported aggregates are pooled across games and players; the UI and pipeline do not produce per-player clutch claims.

## Repository

- Source license: [MIT License](LICENSE.md)
- Results detail: [RESULTS.md](RESULTS.md)
- Data/model validation: [models/VALIDATION.md](models/VALIDATION.md) and [models/SANITY_REVIEW.md](models/SANITY_REVIEW.md)

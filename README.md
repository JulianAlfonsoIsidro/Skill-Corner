# Clutch Shot Regret

Skill Corner hackathon project. For every NBA shot attempt, the pipeline estimates how much expected value was lost compared with the best available pass alternative ("regret"). The web app compares regret in clutch and non-clutch situations.

## Layout

- `src/`: analysis pipeline (loads tracking and event data, trains models, computes regret, writes `exports/`).
- `data/`: raw match data and aggregates (pipeline input only).
- `exports/`: pipeline output (`shots_regret.json`, `summary.json`, `frames/{shot_id}.json`).
- `web/`: static React app. It only reads the JSON files in `exports/`. It contains no model code and never reads raw tracking data.

## Setup

```
pip install -r requirements.txt
cd web
npm install
```

## Run

1. Run the pipeline from the repo root. This writes `exports/`:

   ```
   python -m src.pipeline
   ```

2. Start the web app:

   ```
   cd web
   npm run dev
   ```

   `npm run dev` (and `npm run build`) first copies `../exports` to `web/public/exports`. If `exports/` is missing, the app shows an empty state telling you to run the pipeline.

To produce a static build, run `npm run build` in `web/`.

## Tests

```
python -m pytest
```

## Notes

- Clutch aggregates are reported for the whole dataset only, never per player. The player filter narrows the shot list and replay views, and the clutch distribution view ignores it.
- Groups with few shots show small-sample warnings. Treat those differences as exploratory.
- Shot-quality prediction ranges use held-out residuals from calibration models trained without either the game being scored or the calibration games. Their reported coverage is measured on held-out observed shooter shots; transfer to hypothetical teammate positions is not validated. Regret ranges and best-option probabilities use residual resampling; candidate-player errors are treated as independent because the current data cannot estimate their within-frame correlation. Regret ranges and probabilities are model-based approximations, not calibrated decision guarantees. Summary metadata reports cross-fitted interval coverage and these limitations.

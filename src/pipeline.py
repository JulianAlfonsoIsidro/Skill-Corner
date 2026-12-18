"""Part A orchestration: shots -> frames -> features -> model -> regret -> stats -> exports.

Run with ``python -m src.pipeline``. Headless, seeded, no network.

Exports (R7) are validated against ``schemas/*.json`` in memory, written to a temporary
directory next to ``exports/`` and then swapped in, so a validation or write failure leaves
the previous exports untouched (design: "Error handling"). Only group-level statistics are
produced (R6.5); player ids appear only as row/frame identifiers.
"""
from __future__ import annotations

import json
import logging
import math
import shutil
from pathlib import Path

import pandas as pd

from . import config

log = logging.getLogger(__name__)

SCHEMA_DIR = config.ROOT / "schemas"
BANDS = (5, 6, 10)


class ExportValidationError(ValueError):
    """Raised when an export document does not satisfy its JSON schema."""


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def shot_uid(game_id, shot_id) -> str:
    """Export shot_id, unique across games (R7.4)."""
    return f"{game_id}_{shot_id}"


def _native(o):
    """Recursively convert numpy/pandas scalars to JSON-safe python; NaN/inf -> None."""
    if isinstance(o, dict):
        return {(k if isinstance(k, str) else str(_native(k))): _native(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_native(v) for v in o]
    if o is None or isinstance(o, (str, bool)):
        return o
    if hasattr(o, "item") and not isinstance(o, (list, tuple)):  # numpy scalar
        o = o.item()
    if isinstance(o, float):
        return o if math.isfinite(o) else None
    if o is pd.NA or o is pd.NaT:
        return None
    return o


def _load_schema(name: str) -> dict:
    return json.loads((SCHEMA_DIR / name).read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# export builders
# ---------------------------------------------------------------------------
def build_shot_rows(regret_rows: list[dict], shot_df: pd.DataFrame) -> list[dict]:
    """One shots_regret.json row per scored shot (R7.1).

    regret_rows: output of regret.score_shot/run_regret rows (raw shot_id + game_id).
    shot_df: shots.build_shot_table frame (raw shot_id), supplies event/clutch fields.
    `pass_reachable` is whether the best available player is pass-reachable (R5.6); it is
    True by construction when the best alternative is the shooter or a gated teammate.
    """
    meta = shot_df.set_index(["game_id", "shot_id"], drop=False)
    out = []
    for r in regret_rows:
        s = meta.loc[(r["game_id"], r["shot_id"])]
        loc = None if pd.isna(s["loc_x"]) else [float(s["loc_x"]), float(s["loc_y"])]
        best = r["best_alt_player_id"]
        row = {
            "shot_id": shot_uid(r["game_id"], r["shot_id"]),
            "game_id": r["game_id"],
            "chance_id": s["chance_id"],
            "period": s["period"],
            "game_clock": s["game_clock"],
            "shot_clock": s["shot_clock"],
            "shooter_id": s["shooter_id"],
            "team_id": s["team_id"],
            "location": loc,
            "three": bool(s["three"]),
            "outcome": bool(s["outcome"]),
            "taken_quality": r["taken_quality"],
            "best_available_quality": r["best_available_quality"],
            "regret": r["regret"],
            "best_alt_player_id": best,
            "pass_reachable": bool(r["pass_reachable"].get(best, True)),
            "margin": int(s["margin"]),
            "is_clutch": bool(s["is_clutch"]),
            "clutch_margin_band": s["clutch_margin_band"],
            "regret_raw": r["regret_raw"],
            "predicted_taken_quality": r["predicted_taken_quality"],
        }
        for key in ("regret_interval_90", "regret_interval_95", "probability_positive_regret",
                    "uncertainty_draws"):
            if key in r:
                row[key] = r[key]
        out.append(_native(row))
    out.sort(key=lambda d: d["shot_id"])
    return out


def build_frame_docs(regret_rows: list[dict]) -> dict[str, dict]:
    """frames/{shot_id}.json documents (R7.2); coordinates are already normalised."""
    docs = {}
    for r in regret_rows:
        docs[shot_uid(r["game_id"], r["shot_id"])] = _native({
            "offense": r["offense"], "defense": r["defense"],
            "ball": r["ball"], "hoop": r["hoop"],
        })
    return docs


def build_summary(funnel: list[dict], model_metrics: dict, low_conf: dict | None,
                  regret_df: pd.DataFrame, lane_table: dict, n_boot: int = 5000,
                  uncertainty_metrics: dict | None = None) -> dict:
    """summary.json (R7.3): funnel, model metrics, clutch tables, sensitivity, params.

    regret_df needs regret, regret_pred and clutch_5/6/10 columns (one row per shot).
    """
    from . import stats
    clutch = stats.margin_band_sensitivity(regret_df, "regret", BANDS, n_boot, config.SEED)
    clutch_pred = stats.margin_band_sensitivity(regret_df, "regret_pred", BANDS, n_boot, config.SEED)
    model = {k: model_metrics[k] for k in ("mae", "rmse", "r2", "folds")}
    if "per_fold" in model_metrics:
        model["per_fold"] = model_metrics["per_fold"]
    if low_conf is not None:
        model["low_confidence"] = low_conf
    if uncertainty_metrics is not None:
        model["uncertainty"] = uncertainty_metrics
    return _native({
        "funnel": funnel,
        "model": model,
        "clutch": clutch,
        "sensitivity": {
            "margin_bands": clutch,
            "margin_bands_regret_pred": clutch_pred,
            "lane_radius": lane_table,
        },
        "params": {"lane_radius": config.LANE_RADIUS, "pred_error_max": config.PRED_ERROR_MAX,
                   "max_pass_dist": config.MAX_PASS_DIST, "seed": config.SEED,
                   "n_boot": n_boot, "regret_clipped_at_zero": True},
    })


# ---------------------------------------------------------------------------
# validation + atomic export
# ---------------------------------------------------------------------------
def validate_exports(shots_rows: list[dict], frame_docs: dict[str, dict], summary: dict) -> None:
    """Validate all documents against schemas/*.json; raise ExportValidationError."""
    from jsonschema import Draft7Validator

    def check(doc, schema_name, label):
        v = Draft7Validator(_load_schema(schema_name))
        errs = sorted(v.iter_errors(doc), key=lambda e: list(e.absolute_path))
        if errs:
            e = errs[0]
            path = "/".join(str(p) for p in e.absolute_path)
            raise ExportValidationError(f"{label} invalid at '{path}': {e.message} "
                                        f"(+{len(errs) - 1} more)")

    check(shots_rows, "shots_regret.schema.json", "shots_regret.json")
    check(summary, "summary.schema.json", "summary.json")
    for sid, doc in frame_docs.items():
        check(doc, "frame.schema.json", f"frames/{sid}.json")
    ids = [r["shot_id"] for r in shots_rows]
    if len(set(ids)) != len(ids):
        raise ExportValidationError("shot_id is not unique across shots_regret.json")
    if set(ids) != set(frame_docs):
        raise ExportValidationError("frame files and shots_regret.json shot_ids differ")


def _dump(path: Path, doc) -> None:
    path.write_text(json.dumps(doc, allow_nan=False, indent=None, separators=(",", ":")),
                    encoding="utf-8")


def write_exports(shots_rows: list[dict], frame_docs: dict[str, dict], summary: dict,
                  export_dir: Path | str = config.EXPORTS) -> Path:
    """Validate, write to a temp dir beside export_dir, then atomically swap it in.

    On any failure the existing export_dir is left as it was and the temp dir is removed.
    """
    export_dir = Path(export_dir)
    validate_exports(shots_rows, frame_docs, summary)  # before touching the disk

    tmp = export_dir.with_name(export_dir.name + ".tmp")
    old = export_dir.with_name(export_dir.name + ".old")
    for p in (tmp, old):
        if p.exists():
            shutil.rmtree(p)
    try:
        (tmp / "frames").mkdir(parents=True)
        _dump(tmp / "shots_regret.json", shots_rows)
        _dump(tmp / "summary.json", summary)
        for sid, doc in frame_docs.items():
            _dump(tmp / "frames" / f"{sid}.json", doc)
        had_old = export_dir.exists()
        if had_old:
            export_dir.rename(old)
        try:
            tmp.rename(export_dir)
        except Exception:
            if had_old:
                old.rename(export_dir)
            raise
    except Exception:
        if tmp.exists():
            shutil.rmtree(tmp, ignore_errors=True)
        raise
    if old.exists():
        shutil.rmtree(old, ignore_errors=True)
    return export_dir


# ---------------------------------------------------------------------------
# orchestration
# ---------------------------------------------------------------------------
def run(export_dir: Path | str = config.EXPORTS, model_dir: Path | str = config.MODELS,
        n_boot: int = 5000, radii=None, save_model: bool = True) -> dict:
    """Full pipeline. Returns the summary dict."""
    from . import explain, model as model_mod, regret, shots, stats, training_table, uncertainty, validation

    radii = tuple(radii) if radii is not None else stats.LANE_RADII

    shot_df, _, _ = shots.build_shot_table()                                   # 1
    table, tr_funnel = training_table.build_training_table(shot_df)           # 2, 3
    oof, metrics, game_models = model_mod.cross_validate_with_models(table, seed=config.SEED)
    calibration_residuals = uncertainty.calibration_residuals_by_game(table, config.SEED)
    uncertainty_metrics = uncertainty.cross_fitted_calibration_report(oof, calibration_residuals)
    metrics["uncertainty"] = uncertainty_metrics
    final = model_mod.fit_final(table, seed=config.SEED)
    if save_model:
        explain.save_model(final, model_dir, n_train=len(table), metrics=metrics)

    rows, drops, counters = regret.run_regret(
        shot_df, game_models, final, calibration_residuals=calibration_residuals)  # 4
    if not rows:
        raise RuntimeError("no shots scored; refusing to export")

    shots_rows = build_shot_rows(rows, shot_df)
    frame_docs = build_frame_docs(rows)

    flags = shot_df.copy()
    flags["shot_id"] = [shot_uid(g, s) for g, s in zip(flags["game_id"], flags["shot_id"])]
    uid_rows = [{**r, "shot_id": shot_uid(r["game_id"], r["shot_id"])} for r in rows]
    regret_df = pd.DataFrame(uid_rows)[["shot_id", "regret", "regret_pred"]].merge(
        flags[["shot_id"] + [f"clutch_{b}" for b in BANDS]], on="shot_id", how="inner")

    def rows_for_radius(r):
        if float(r) == float(config.LANE_RADIUS):
            return uid_rows
        rr, _, _ = regret.run_regret(shot_df, game_models, final, lane_radius=float(r))
        return [{**x, "shot_id": shot_uid(x["game_id"], x["shot_id"])} for x in rr]

    lane_table = stats.lane_radius_sensitivity(rows_for_radius, flags, radii, "regret",
                                               BANDS, n_boot, config.SEED)

    gap_inputs = [[o["quality"] for o in r["offense"] if o["quality"] is not None] for r in rows]
    try:
        gap = validation.typical_teammate_gap(gap_inputs)
        low_conf = validation.decide_low_confidence(metrics["rmse"], metrics["r2"], gap)
    except ValueError:
        low_conf = None

    funnel = list(tr_funnel) + counters.funnel()
    funnel += [{"stage": f"regret drop: {k}", "n": int(v)} for k, v in sorted(drops.items())]
    funnel.append({"stage": "regret rows exported", "n": len(shots_rows)})

    summary = build_summary(funnel, metrics, low_conf, regret_df, lane_table, n_boot,
                            uncertainty_metrics)
    write_exports(shots_rows, frame_docs, summary, export_dir)

    for f in funnel:
        print(f"{f['stage']}: {f['n']}")
    return summary


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    summary = run()
    print("model:", {k: summary["model"][k] for k in ("mae", "rmse", "r2", "folds")})
    for b, c in summary["clutch"].items():
        print(f"clutch<={b}: n={c['n_clutch']} diff={c['diff']} ci={c['ci_diff']} p={c['perm_p']}")


if __name__ == "__main__":
    main()

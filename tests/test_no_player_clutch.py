"""R6.5: no function or output exposes per-player clutch statistics."""
import ast
import importlib
import inspect
import pkgutil

import numpy as np
import pandas as pd

import src
from src import stats

PLAYER_PARAMS = ("player", "shooter", "athlete")
STAT_WORDS = ("clutch", "aggregate", "per_player", "player_stat", "leaderboard", "ranking")


def _src_modules():
    for m in pkgutil.iter_modules(src.__path__):
        yield importlib.import_module(f"src.{m.name}")


def _is_player_param(name: str) -> bool:
    return any(p in name.lower() for p in PLAYER_PARAMS)


def test_no_function_takes_player_id_and_returns_clutch_stats():
    offenders = []
    for mod in _src_modules():
        tree = ast.parse(inspect.getsource(mod))
        for n in ast.walk(tree):
            if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            params = [a.arg for a in n.args.args + n.args.kwonlyargs]
            if any(_is_player_param(p) for p in params) and any(w in n.name.lower() for w in STAT_WORDS):
                offenders.append(f"{mod.__name__}.{n.name}{params}")
    assert not offenders, offenders


def test_stats_module_functions_take_no_player_argument():
    for name, fn in inspect.getmembers(stats, inspect.isfunction):
        if fn.__module__ != stats.__name__:
            continue
        assert not any(_is_player_param(p) for p in inspect.signature(fn).parameters), name


def test_group_comparison_output_has_no_player_keys():
    rng = np.random.default_rng(0)
    cell = stats.compare_groups(rng.random(30), rng.random(60), n=5000)
    assert not [k for k in cell if _is_player_param(k)]

    df = pd.DataFrame({"regret": rng.random(90), "player_id": rng.integers(0, 5, 90)})
    for b in stats.MARGIN_BANDS:
        df[f"clutch_{b}"] = rng.random(90) < 0.3
    out = stats.margin_band_sensitivity(df, n=5000)
    for band, cell in out.items():
        assert not [k for k in cell if _is_player_param(k)], band
    assert "player_id" not in str(out.keys())

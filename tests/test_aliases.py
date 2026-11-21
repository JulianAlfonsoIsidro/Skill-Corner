"""Tests for player id alias mapping (R7.6)."""
import numpy as np
import pandas as pd
import pytest
from hypothesis import given, strategies as st

from src import config, shots

ALIASES = {237: 129, 129: 129}


def test_alias_mapped_and_unknown_passthrough():
    assert shots.canonical_player_id(237, ALIASES) == 129
    assert shots.canonical_player_id(999, ALIASES) == 999


def test_missing_ids_pass_through():
    assert shots.canonical_player_id(None, ALIASES) is None
    assert np.isnan(shots.canonical_player_id(float("nan"), ALIASES))


def test_series_mapping_keeps_missing():
    out = shots.canonicalise_series(pd.Series([237, 999, np.nan]), ALIASES)
    assert out.iloc[0] == 129 and out.iloc[1] == 999 and np.isnan(out.iloc[2])


def test_load_aliases_skips_missing_rows(tmp_path):
    p = tmp_path / "a.csv"
    p.write_text("player_id,player_name,canonical_player_id\n1,A,2\n,B,3\n4,C,\n")
    assert shots.load_aliases(p) == {1: 2}


@given(st.integers(min_value=1, max_value=10**6))
def test_idempotent(pid):
    once = shots.canonical_player_id(pid, ALIASES)
    assert shots.canonical_player_id(once, ALIASES) == once


@pytest.mark.skipif(not (config.DATA / "player_id_aliases.csv").exists(), reason="no CSV")
def test_real_csv():
    df = pd.read_csv(config.DATA / "player_id_aliases.csv")
    assert {"player_id", "canonical_player_id"} <= set(df.columns)
    al = shots.load_aliases()
    assert len(al) == len(df)
    assert al[59237] == 59129 and al[92815] == 59180
    assert all(al.get(v, v) == v for v in al.values())  # canonical ids are fixed points

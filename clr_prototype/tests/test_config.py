from __future__ import annotations
from pathlib import Path
from clr_prototype.config import load_config, resolve_weights, resolve_threshold

def test_load_config_explicit_path(tmp_config_file):
    cfg = load_config(str(tmp_config_file))
    assert "weights" in cfg and "threshold" in cfg
    assert 0 <= cfg["threshold"] <= 1

def test_resolve_weights_merges_globals_and_overrides(sample_config_dict):
    global_w = sample_config_dict["weights"]
    clause_over = {"regex": 1.0, "fuzzy": 0.0}
    merged = resolve_weights(global_w, clause_over)
    assert merged["regex"] == 1.0
    assert merged["fuzzy"] == 0.0
    # untouched keys remain
    assert merged["exact"] == global_w["exact"]

def test_resolve_threshold_precedence():
    # per-clause overrides global; cli override is already resolved outside, so pass as None
    global_thr = 0.6
    assert resolve_threshold(global_thr, clause_threshold=0.8, cli_override=None) == 0.8
    assert resolve_threshold(global_thr, clause_threshold=None, cli_override=None) == 0.6

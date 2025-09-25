# tests/test_tag.py
from __future__ import annotations
from clr_prototype.tag import resolve_library, tag_contract
from clr_prototype.text import normalize, tokenize
from clr_prototype.utils import to_row

def test_resolve_library_merges_and_attaches(minimal_library):
    global_w = {"exact": 0.6, "regex": 0.5, "all_kw": 0.3, "any_kw": 0.2, "near": 0.25, "fuzzy": 0.1}
    resolved = resolve_library(minimal_library, global_w, effective_global_threshold=0.6)
    assert all("_weights" in it and "_threshold" in it for it in resolved)
    # per-clause override applied
    b = [it for it in resolved if it["id"] == "BREACH_NOTIFICATION"][0]
    assert b["_threshold"] == 0.7

def test_tag_contract_top_vs_emit_all(minimal_library, sample_contract_text):
    global_w = {"exact": 0.7, "regex": 0.6, "all_kw": 0.3, "any_kw": 0.2, "near": 0.25, "fuzzy": 0.0}
    resolved = resolve_library(minimal_library, global_w, effective_global_threshold=0.6)

    # top match per clause
    results = tag_contract(sample_contract_text, resolved, emit_all=False)
    rows = [to_row(r["rule"].__dict__, r["match"]) for r in results]
    ids = {r["matched_id"] for r in rows}
    assert "BREACH_NOTIFICATION" in ids and "TERMINATION_REGULATORY" in ids

    # emit all (should be >= top-only)
    results_all = tag_contract(sample_contract_text, resolved, emit_all=True)
    assert len(results_all) >= len(results)

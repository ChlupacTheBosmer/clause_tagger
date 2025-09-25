from __future__ import annotations
from clr_prototype.rules import (
    contains_all, contains_any, window_near,
    exact_substring, regex_any, fuzzy_best,
    score_clause_rule, decide
)
from clr_prototype.text import normalize, tokenize

def test_contains_all_any_numeric_safe():
    toks = tokenize(normalize("notify within 72 hours of breach"))
    assert contains_all(toks, ["notify", "breach"]) is True
    any_present, found = contains_any(toks, ["72", 72, None, "security"])
    assert any_present is True
    assert "72" in found

def test_window_near_true():
    toks = tokenize(normalize("we shall notify the customer of a breach as soon as possible"))
    matched = window_near(toks, a="notify", b="breach", window=6)
    assert matched == True

def test_window_near_false():
    toks = tokenize(normalize("we shall notify the customer of a breach as soon as possible"))
    matched = window_near(toks, a="notify", b="breach", window=2)
    assert matched == False

def test_exact_regex_fuzzy_gating():
    # raw clause (with punctuation)
    raw = "The Service Provider shall notify the Customer of any confirmed security breach within 72 hours."
    text = normalize(raw)  # normalized clause text

    # canonical phrase (normalized the same way)
    canon = normalize("The Service Provider shall notify the Customer of any confirmed security breach within 72 hours")

    # exact_substring should hit
    hit = exact_substring(text, canon)
    assert hit is True  # returns a bool in your rules.py

    # regex should match
    assert regex_any(text, [r"(?i)notify.*breach.*72\s*hours"]) is not None

    # fuzzy similarity should be very high
    assert fuzzy_best(text, [canon]) >= 0.98

def test_score_clause_rule_and_decide_exclusions_and_weights():
    clause = "1. Breach Notification\nThe Service Provider shall notify the Customer of any confirmed security breach within 72 hours."
    norm = normalize(clause)
    toks = tokenize(norm)
    lib_item = {
        "id": "BREACH_NOTIFICATION",
        "title": "Breach Notification",
        "category": "Security",
        "canonical_phrases": ["the service provider shall notify the customer of any confirmed security breach within 72 hours"],
        "regexes": [r"(?i)notify.*(breach|incident).*72\s*hours"],
        "keywords_all": ["notify", "breach"],
        "keywords_any": ["72", "incident", "security"],
        "near": {"window": 10, "pairs": [["notify", "breach"]]},
        "exclusions": {"regexes": [r"(?i)example only"]},
    }
    weights = {"exact": 0.7, "regex": 0.6, "all_kw": 0.3, "any_kw": 0.2, "near": 0.25, "fuzzy": 0.1}
    res = score_clause_rule(norm, toks, lib_item, weights=weights)
    assert res.score > 0.7
    assert decide(res, threshold=0.7) is True

    # Now an exclusion should block
    lib_item_bad = dict(lib_item)
    lib_item_bad["exclusions"] = {"regexes": [r"(?i)within\s+72\s+hours"]}  # overbroad: blocks true clause
    res2 = score_clause_rule(norm, toks, lib_item_bad, weights=weights)
    assert res2.score == 0.0
    assert decide(res2, threshold=0.1) is False

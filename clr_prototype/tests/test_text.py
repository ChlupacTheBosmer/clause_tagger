from __future__ import annotations
from clr_prototype.text import normalize, tokenize, split_into_clauses

def test_normalize_and_tokenize_basic():
    s = "Notify Customer within 72 hours."
    n = normalize(s)
    assert "notify" in n and "customer" in n
    toks = tokenize(n)
    assert toks == ["notify", "customer", "within", "72", "hours"]

def test_split_into_clauses_headings(sample_contract_text):
    clauses = split_into_clauses(sample_contract_text)
    assert len(clauses) >= 3
    # first clause should include a heading-like line
    assert "Breach Notification".lower() in clauses[0]["text"].lower()

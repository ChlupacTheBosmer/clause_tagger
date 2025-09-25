# tests/test_utils.py
from __future__ import annotations
from pathlib import Path
import json, csv
import pytest
from clr_prototype.utils import load_library, save_jsonl, save_csv, load_contract, to_row

def test_load_library_minimal(tmp_library_file):
    items = load_library(str(tmp_library_file))
    assert isinstance(items, list) and len(items) >= 2
    # sanity: required keys exist
    for it in items:
        for k in ("id", "title", "category"):
            assert k in it

def test_read_contract_txt(tmp_contract_txt):
    text = load_contract(tmp_contract_txt)
    assert "Breach Notification".lower() in text.lower()

def test_read_contract_unsupported(tmp_path):
    p = tmp_path / "contract.docx"
    p.write_bytes(b"%PDF? no actually")  # wrong ext
    from clr_prototype.utils import load_contract
    with pytest.raises(ValueError):
        load_contract(p)

def test_save_jsonl_and_csv(tmp_path):
    rows = [
        {"matched_id": "X", "title": "Demo", "category": "T", "score": 0.9, "contract_clause_start": 0, "contract_clause_end": 10, "evidence": [], "matched_text": "foo"},
        {"matched_id": "Y", "title": "Test", "category": "S", "score": 0.8, "contract_clause_start": 20, "contract_clause_end": 30, "evidence": [], "matched_text": "bar"},
    ]
    j = tmp_path / "out.jsonl"
    c = tmp_path / "out.csv"
    save_jsonl(str(j), rows)
    save_csv(str(c), rows)
    # inspect JSONL
    lines = j.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    obj = json.loads(lines[0])
    assert obj["matched_id"] == "X"
    # inspect CSV
    with c.open(newline="", encoding="utf-8") as f:
        r = list(csv.DictReader(f))
    assert len(r) == 2 and r[0]["title"] == "Demo"

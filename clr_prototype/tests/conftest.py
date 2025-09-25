from __future__ import annotations
import textwrap
import json
import csv
import pytest
from pathlib import Path

@pytest.fixture
def sample_config_dict():
    return {
        "weights": {"exact": 0.7, "regex": 0.6, "all_kw": 0.3, "any_kw": 0.2, "near": 0.25, "fuzzy": 0.1},
        "threshold": 0.65,
    }

@pytest.fixture
def tmp_config_file(tmp_path, sample_config_dict) -> Path:
    p = tmp_path / "config.yaml"
    import yaml
    p.write_text(yaml.safe_dump(sample_config_dict), encoding="utf-8")
    return p

@pytest.fixture
def minimal_library() -> list[dict]:
    # Small library with two clauses: Breach + Termination
    return [
        {
            "id": "BREACH_NOTIFICATION",
            "title": "Breach Notification",
            "category": "Security",
            "relevance": "high",
            "priority": 10,
            "canonical_phrases": [
                "the service provider shall notify the customer of any confirmed security breach within 72 hours"
            ],
            "regexes": [r"(?i)notify.*(breach|incident).*72\s*hours"],
            "keywords_all": ["notify", "breach"],
            "keywords_any": ["72", "hours", "security", "incident"],
            "near": {"window": 10, "pairs": [["notify", "breach"]]},
            "weights": {"fuzzy": 0.0},  # tighten
            "threshold": 0.7,
            "exclusions": {
                "regexes": [r"(?i)no\s+fixed\s+time\s+limit"]
            }
        },
        {
            "id": "TERMINATION_REGULATORY",
            "title": "Termination (for Regulatory Reasons)",
            "category": "Termination",
            "relevance": "high",
            "priority": 5,
            "canonical_phrases": [
                "the customer may terminate this agreement with immediate effect if continuation of the services would cause the customer to be in breach of applicable laws"
            ],
            "keywords_all": ["terminate", "customer"],
            "keywords_any": ["laws", "regulatory", "requirements"],
            "near": {"window": 12, "pairs": [["terminate", "laws"]]},
            "threshold": 0.6,
        },
    ]

@pytest.fixture
def sample_contract_text() -> str:
    # Two clauses; include heading-like first line to exercise split and heading boost paths
    return textwrap.dedent("""
        1. Breach Notification
        The Service Provider shall notify the Customer of any confirmed security breach within 72 hours of becoming aware.

        2. Termination
        The Customer may terminate this Agreement with immediate effect if continuation of the Services would cause the Customer to be in breach of applicable laws or regulatory requirements.

        3. Boilerplate
        This section talks about notices and signatures only.
    """).strip()

@pytest.fixture
def tmp_library_file(tmp_path, minimal_library) -> Path:
    p = tmp_path / "clause_library.yaml"
    import yaml
    p.write_text(yaml.safe_dump(minimal_library, sort_keys=False), encoding="utf-8")
    return p

@pytest.fixture
def tmp_contract_txt(tmp_path, sample_contract_text) -> Path:
    p = tmp_path / "contract.txt"
    p.write_text(sample_contract_text, encoding="utf-8")
    return p

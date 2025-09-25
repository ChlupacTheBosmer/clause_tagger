from __future__ import annotations
from typing import Dict, Any, Optional
from pathlib import Path
import copy
import os
import yaml


# built-in defaults (last fallback)
DEFAULT_CONFIG: Dict[str, Any] = {
    "weights": {
        "exact": 0.65,
        "regex": 0.55,
        "all_kw": 0.30,
        "any_kw": 0.15,
        "near": 0.25,
        "fuzzy": 0.20,
        "semantic": 0.80
    },
    "threshold": 1.0,
}

WEIGHT_KEYS = {"exact", "regex", "all_kw", "any_kw", "near", "fuzzy", "semantic"}

def _normalize_weights(w: Dict[str, Any]) -> Dict[str, float]:
    out = {k: float(DEFAULT_CONFIG["weights"][k]) for k in WEIGHT_KEYS}
    for k, v in (w or {}).items():
        if k in WEIGHT_KEYS:
            try:
                out[k] = float(v)
            except Exception:
                pass
    return out

def load_config(
    path: Optional[str] = None,
    use_env: bool = True,
    env_var: str = "CLAUSE_TAGGER_CONFIG",
    search_cwd_default: bool = True,
) -> Dict[str, Any]:
    """Load global weights/threshold with precedence: explicit path > env var > ./config.yaml > built-in defaults."""
    cfg = copy.deepcopy(DEFAULT_CONFIG)

    def _try_merge(p: Path):
        try:
            data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
            if "weights" in data:
                cfg["weights"] = _normalize_weights(data["weights"])
            if "threshold" in data:
                cfg["threshold"] = float(data["threshold"])
            return True
        except Exception:
            return False

    # explicit path
    if path:
        p = Path(path)
        if p.is_file():
            _try_merge(p)
            return cfg

    # env var
    if use_env:
        env_path = os.getenv(env_var)
        if env_path:
            p = Path(env_path)
            if p.is_file():
                _try_merge(p)
                return cfg

    # ./config.yaml (repo default)
    if search_cwd_default:
        p = Path.cwd() / "config.yaml"
        if p.is_file():
            _try_merge(p)
            return cfg

    # built-in
    return cfg

def resolve_weights(global_weights: Dict[str, float], clause_overrides: Optional[Dict[str, Any]]) -> Dict[str, float]:
    """
    Merge global weights with per-clause 'weights' override.
    Unknown keys ignored; values coerced to float.
    """
    merged = dict(global_weights)
    for k, v in (clause_overrides or {}).items():
        if k in WEIGHT_KEYS:
            try:
                merged[k] = float(v)
            except Exception:
                pass
    return merged

def resolve_threshold(
    global_threshold: float,
    clause_threshold: Optional[Any],
    cli_override: Optional[float] = None,
) -> float:
    """
    Unified precedence for threshold:
      Per-clause > CLI override > Global
    """
    if clause_threshold is not None:
        try:
            return float(clause_threshold)
        except Exception:
            pass
    if cli_override is not None:
        return float(cli_override)
    return float(global_threshold)

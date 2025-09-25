from dataclasses import dataclass
from typing import List, Dict, Any, Tuple
import regex as re
from typing import Optional
from rapidfuzz.distance import Levenshtein

from clr_prototype.semantic import best_semantic_similarity


@dataclass
class MatchHit:
    rule_type: str
    detail: str
    score: float

@dataclass
class RuleResult:
    clause_id: str
    title: str
    category: str
    relevance: str
    score: float
    hits: List[MatchHit]

def _norm_kw_list(lst) -> List[str]:
    """Coerce a mixed list (ints/str/None) to clean, lowercased strings, dropping empties."""
    if not lst:
        return []
    out = []
    for k in lst:
        if k is None:
            continue
        s = str(k).strip().lower()
        if s:
            out.append(s)
    return out

def contains_all(tokens: List[str], req: List[str]) -> bool:
    """Return True if all required tokens appear in the clause token set."""
    bag = set(tokens)
    req_norm = _norm_kw_list(req)
    return all(k in bag for k in req_norm)

def contains_any(tokens: List[str], opts: List[str]) -> Tuple[bool, List[str]]:
    """Return (any_present, found_tokens) for optional tokens in the clause token set."""
    bag = set(tokens)
    opts_norm = _norm_kw_list(opts)
    found = [k for k in opts_norm if k in bag]
    return (len(found) > 0, found)

def window_near(tokens: List[str], a: str, b: str, window: int) -> bool:
    """Count how many (token_a, token_b) pairs occur within a given token window (order independent)."""
    a = a.lower(); b = b.lower()
    idx = [i for i,t in enumerate(tokens) if t == a]
    jdx = [j for j,t in enumerate(tokens) if t == b]
    if not idx or not jdx:
        return False
    for i in idx:
        for j in jdx:
            if abs(i - j) <= window:
                return True
    return False

def exact_substring(text: str, phrase: str) -> bool:
    """Return the first canonical phrase that appears as a substring of the normalized clause text, or None."""
    return phrase.lower() in text.lower()

def regex_any(text: str, patterns: List[str]) -> List[str]:
    """Return the first regex pattern that matches the normalized clause text, or None."""
    hits = []
    for p in patterns:
        if re.search(p, text):
            hits.append(p)
    return hits

def fuzzy_best(text: str, phrases: List[str]) -> float:
    """Return best Levenshtein similarity (0..1) between the normalized clause text and any canonical phrase."""
    if not phrases:
        return 0.0
    scores = [
        1.0 - Levenshtein.normalized_distance(phrase.lower(), text.lower())
        for phrase in phrases
    ]
    return max(scores) if scores else 0.0

def heading_boost(clause_text: str, lib_item: Dict[str, Any]) -> float:
    """Small boost if the clause's first line (heading) contains most title tokens; avoids relying on numbering."""
    first_line = clause_text.strip().splitlines()[0].lower() if clause_text else ""
    title = (lib_item.get("title") or "").lower()
    if not first_line or not title:
        return 0.0
    # loose contains: all title tokens (>=3 chars) present?
    title_tokens = [t for t in re.findall(r"\w+", title) if len(t) >= 3]
    if title_tokens and all(t in first_line for t in title_tokens):
        return 0.1  # small, safe boost
    return 0.0

def fails_exclusions(text: str, lib_item: Dict[str, Any]) -> bool:
    """Return True if any exclusion keyword/regex is present; used to block likely false positives."""
    ex = lib_item.get("exclusions") or {}
    # keyword exclusions (simple)
    for w in _norm_kw_list(ex.get("keywords")):
        if w in text:
            return True
    # regex exclusions (more sophisticated)
    for p in ex.get("regexes") or []:
        if re.search(p, text):
            return True
    return False

def coalesce_weights(base: Dict[str, float], override: Optional[Dict[str, float]]):
    if not override: return base
    merged = dict(base)
    for k, v in override.items():
        if k in base and isinstance(v, (int, float)):
            merged[k] = float(v)
    return merged

def score_clause_rule(normalized_text: str,
                      tokens: List[str],
                      lib_item: Dict[str, Any],
                      weights: Dict[str, float]) -> RuleResult:
    """
    Compute additive score and evidence for one library item vs one clause
    using weights (exact/regex/keywords/NEAR/fuzzy).
    """

    hits: List[MatchHit] = []
    score = 0.0

    # hard block early by exclusions
    if fails_exclusions(normalized_text, lib_item):
        return RuleResult(
            clause_id=lib_item["id"],
            title=lib_item.get("title", lib_item["id"]),
            category=lib_item.get("category", "Uncategorized"),
            relevance=lib_item.get("relevance", "unknown"),
            score=0.0,
            hits=[])

    # exact phrase(s)
    for phrase in lib_item.get("canonical_phrases", []) or []:
        if exact_substring(normalized_text, phrase):
            score += weights["exact"]
            hits.append(MatchHit("exact", phrase, weights["exact"]))
            break  # only count once

    # regex
    re_hits = regex_any(normalized_text, (lib_item.get("regexes") or []))
    if re_hits:
        score += weights["regex"]
        hits.append(MatchHit("regex", f"{len(re_hits)} pattern(s) matched", weights["regex"]))

    # keywords all
    all_kw = lib_item.get("keywords_all") or []
    if all_kw and contains_all(tokens, all_kw):
        score += weights["all_kw"]
        hits.append(MatchHit("all_kw", ", ".join(all_kw), weights["all_kw"]))

    # keywords any
    any_kw = lib_item.get("keywords_any") or []
    any_present, found = contains_any(tokens, any_kw) if any_kw else (False, [])
    if any_present:
        # Scale by fraction found to keep it deterministic yet graded
        frac = max(0.4, min(1.0, len(found) / max(1, len(any_kw))))
        add = weights["any_kw"] * frac
        score += add
        hits.append(MatchHit("any_kw", f"found: {', '.join(found)}", add))

    # near rules
    near_cfg = lib_item.get("near") or {}
    window = int(near_cfg.get("window", 10))
    pairs = near_cfg.get("pairs") or []
    near_count = 0
    for a, b in pairs:
        if window_near(tokens, a, b, window):
            near_count += 1
    if near_count > 0:
        add = weights["near"] * min(1.0, near_count / max(1, len(pairs)))
        score += add
        hits.append(MatchHit("near", f"{near_count}/{len(pairs)} pairs within {window}", add))

    # fuzzy backup (only if we don't have exact/regex)
    if not any(h.rule_type in ("exact", "regex") for h in hits):
        fuzzy = fuzzy_best(normalized_text, lib_item.get("canonical_phrases") or [])
        # Only count if it’s reasonably high to avoid false positives
        if fuzzy >= 0.8:
            add = weights["fuzzy"] * (fuzzy - 0.8) / 0.2  # scale 0.8..1.0 -> 0..1
            score += add
            hits.append(MatchHit("fuzzy", f"{fuzzy:.2f}", add))

    # heading boost (tiny)
    hb = heading_boost(lib_item.get("raw_clause_text", "") or "", lib_item)
    if hb > 0:
        score += hb
        hits.append(MatchHit("heading", "title tokens found in heading", hb))

    # semantic matching
    sem = 0.0
    if lib_item.get("canonical_phrases"):
        sem = best_semantic_similarity(normalized_text, [p.lower() for p in lib_item["canonical_phrases"]])
        if sem > 0:
            hits.append(MatchHit("semantic", f"cosine={sem:.3f}", sem * weights.get("semantic", 0.0)))
            score += hits[-1].score

    return RuleResult(
        clause_id=lib_item["id"],
        title=lib_item.get("title", lib_item["id"]),
        category=lib_item.get("category", "Uncategorized"),
        relevance=lib_item.get("relevance", "unknown"),
        score=round(score, 4),
        hits=hits
    )

def decide(result: RuleResult, threshold: float) -> bool:
    """Return True if the rule result score meets or exceeds the provided threshold."""
    return result.score >= threshold

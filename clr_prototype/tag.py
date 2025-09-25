from typing import List, Dict, Any
from clr_prototype.rules import score_clause_rule, decide
from clr_prototype.text import split_into_clauses, normalize, tokenize
from clr_prototype.config import resolve_weights, resolve_threshold


def resolve_library(
    library: List[Dict[str, Any]],
    global_weights: Dict[str, float],
    effective_global_threshold: float
) -> List[Dict[str, Any]]:
    """
    Attach effective weights and threshold to each library entry
    as `_weights` and `_threshold` (per-clause overrides > global).
    """
    resolved = []
    for item in library:
        eff_w = resolve_weights(global_weights, item.get("weights"))
        eff_thr = resolve_threshold(
            global_threshold=effective_global_threshold,
            clause_threshold=item.get("threshold"),
            cli_override=None,  # NOT used here already resolved
        )
        new_item = dict(item)
        new_item["_weights"] = eff_w
        new_item["_threshold"] = eff_thr

        resolved.append(new_item)
    return resolved

def tag_contract(
        contract_text: str,
        library: List[Dict[str, Any]],
        emit_all: bool = False
) -> List[Dict[str, Any]]:
    """
    Score every clause against the resolved library and return matches
    (either top match per clause or all above threshold).
    """

    clauses = split_into_clauses(contract_text)
    results = []
    for cl in clauses:
        norm = normalize(cl["text"])
        toks = tokenize(norm)

        scored = []
        for item in library:
            item_local = dict(item)
            item_local["raw_clause_text"] = cl["text"] # heading line
            scored.append(score_clause_rule(
                normalized_text=norm,
                tokens=toks,
                lib_item=item_local,
                weights=item["_weights"]
            ))

        # per-clause threshold (if present) overrides global threshold
        above = [r for r, item in zip(scored, library) if decide(r, item["_threshold"])]

        if emit_all:
            for r in above:
                results.append({"match": cl, "rule": r})
        else:
            if above:
                # tie-break - if tie by score then library priority already in load sort seq
                top = sorted(above, key=lambda x: (-x.score, x.clause_id))[0]
                results.append({"match": cl, "rule": top})
    return results


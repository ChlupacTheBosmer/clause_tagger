from __future__ import annotations
import argparse
from pathlib import Path

from clr_prototype.config import load_config
from clr_prototype.utils import (
    load_library,
    load_contract,
    save_jsonl,
    save_csv,
    html_report,
    to_row
)
from clr_prototype.tag import resolve_library, tag_contract


def main():
    """CLI entry point: load config/library/contract, resolve library, run tagging, and write JSONL/CSV/optional HTML."""
    ap = argparse.ArgumentParser(description="Rule-based clause tagger (CLR prototype)")
    ap.add_argument("--library", required=True, help="Path to clause_library.yaml")
    ap.add_argument("--contract", required=True, help="Path to raw contract file (.txt or .pdf)")
    ap.add_argument("--out_dir", default="out", help="Output directory (JSONL/CSV/HTML go here)")
    ap.add_argument("--config", help="Path to config.yaml (optional). Else: ENV/./config.yaml/built-ins.")
    ap.add_argument("--threshold", type=float,
                    help="CLI override for GLOBAL threshold (per-clause thresholds still win)")
    ap.add_argument("--emit_all", action="store_true", help="Emit all matches per clause above threshold")
    ap.add_argument("--html", action="store_true", help="Also generate highlighted HTML report")
    ap.add_argument("--verbose", action="store_true", help="Print per-clause evidence")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # load config (global weights + global threshold)
    cfg = load_config(args.config)
    global_weights = cfg["weights"]
    global_threshold = cfg["threshold"]

    # resolve CLI threshold override
    effective_global_threshold = args.threshold if args.threshold is not None else global_threshold

    # load library and pre-resolve (globals vs per-clause)
    library = load_library(args.library)
    resolved_library = resolve_library(
        library=library,
        global_weights=global_weights,
        effective_global_threshold=effective_global_threshold,
    )

    # load contract (.txt or .pdf)
    text = load_contract(Path(args.contract))

    # tag
    results = tag_contract(
        contract_text=text,
        library=resolved_library,
        emit_all=args.emit_all,
    )

    # write outputs (based on contract basename)
    base = Path(args.contract).stem
    out_jsonl = out_dir / f"{base}.matches.jsonl"
    out_csv   = out_dir / f"{base}.matches.csv"
    save_jsonl(str(out_jsonl), [to_row(r["rule"].__dict__, r["match"]) for r in results])
    save_csv(str(out_csv),     [to_row(r["rule"].__dict__, r["match"]) for r in results])

    # (optional) HTML report
    if args.html:
        rows = [to_row(r["rule"].__dict__, r["match"]) for r in results]
        out_html = out_dir / f"{base}.report.html"
        html_report(text, rows, out_html, out_csv, out_jsonl)
        print(f"[OK] HTML report: {out_html}")

    # console summary
    rows = [to_row(r["rule"].__dict__, r["match"]) for r in results]
    if rows:
        topk = sorted(rows, key=lambda x: -x["score"])[:5]
        print("Top matches:")
        for r in topk:
            print(f"- [{r['matched_id']}] {r['title']} | score={r['score']:.2f} "
                  f"| span=({r['contract_clause_start']},{r['contract_clause_end']})")
    else:
        print("No matches above threshold.")

    # if verbose: print per-clause evidence
    if args.verbose:
        for r in results:
            print(f"\nClause [{r['match']['start']}:{r['match']['end']}]")
            print(r["match"]["text"][:200].replace("\n", " "))
            ev = [(h.rule_type, h.detail, h.score) for h in r["rule"].hits]
            print(" ->", r["rule"].clause_id, f"score={r['rule'].score:.2f}", ev)


if __name__ == "__main__":
    main()

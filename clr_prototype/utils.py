import json
from typing import List, Dict, Any
import yaml
from typing import Tuple
import html
import csv
from pathlib import Path
from pypdf import PdfReader


def load_library(path: str) -> List[Dict[str, Any]]:
    """Load the clause library YAML and return entries sorted by (priority desc, id asc)."""
    with open(path, "r", encoding="utf-8") as f:
        lib = yaml.safe_load(f)
    if not isinstance(lib, list):
        raise ValueError("clause_library.yaml must be a list of clauses")
    # stable sort by priority desc, then id
    lib.sort(key=lambda x: (-int(x.get("priority", 0)), x.get("id","")))

    return lib

def save_jsonl(path: str, rows: List[Dict[str, Any]]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

def to_row(clause_obj: Dict[str, Any], match: Dict[str, Any]) -> Dict[str, Any]:
    """Flatten a match into a serializable row for CSV/JSONL/HTML (ids, title, category, score, span, evidence, text)."""
    row = {
        "contract_clause_start": match["start"],
        "contract_clause_end": match["end"],
        "contract_clause_text": match["text"],
        "matched_id": clause_obj["clause_id"],
        "title": clause_obj["title"],
        "category": clause_obj["category"],
        "relevance": clause_obj["relevance"],
        "score": clause_obj["score"],
        "evidence": [{"rule": h.rule_type, "detail": h.detail, "score": h.score} for h in clause_obj["hits"]],
    }
    return row

def save_csv(path: str, rows: List[Dict[str, Any]]) -> None:
    if not rows:
        with open(path, "w", newline="", encoding="utf-8") as f:
            f.write("")  # empty file
        return
    keys = list(rows[0].keys())
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for r in rows:
            # flatten evidence for CSV
            ev = r.get("evidence", [])
            r = dict(r)
            r["evidence"] = " | ".join(f"{e['rule']}:{e['detail']}:{e['score']}" for e in ev)
            w.writerow(r)

def load_contract(path: Path) -> str:
    """Read .txt or extract text from a text-based .pdf into a single string."""
    ext = path.suffix.lower()
    if ext == ".txt":
        return path.read_text(encoding="utf-8")
    elif ext == ".pdf":
        reader = PdfReader(str(path))
        pages = [(p.extract_text() or "") for p in reader.pages]
        return "\n\n".join(pages)
    else:
        raise ValueError(f"Unsupported extension '{ext}'. Use .txt or .pdf")

def dedupe_by_span(rows: List[Dict]) -> List[Dict]:
    """Drop duplicate rows with the same clause span, keeping the highest score per span."""
    best = {}
    for r in rows:
        key = (r["contract_clause_start"], r["contract_clause_end"])
        if key not in best or r["score"] > best[key]["score"]:
            best[key] = r
    return [best[k] for k in sorted(best.keys())]

def relevance_class(relevance: str) -> str:
    """Map a relevance label to a CSS class used by the HTML report."""
    r = (relevance or "").lower()
    if r.startswith("high"):
        return "rel-high"
    if r.startswith("med"):
        return "rel-med"
    if r.startswith("low"):
        return "rel-low"
    return "rel-unknown"

def build_segments(text: str, spans: List[Tuple[int,int,Dict]]) -> List[str]:
    """Build highlighted HTML segments and summary table rows for the HTML report."""
    out = []
    cursor = 0
    for i, (start, end, meta) in enumerate(spans):
        if start > cursor:
            out.append(html.escape(text[cursor:start]))
        frag = html.escape(text[start:end])
        tip = f"[{meta['matched_id']}] {meta['title']} | {meta['category']} | relevance={meta['relevance']} | score={meta['score']:.2f}"
        anchor = f"hl_{i}"
        rel_class = relevance_class(meta.get("relevance"))
        out.append(
            f'<a id="{anchor}"></a>'
            f'<span class="hl {rel_class}" title="{html.escape(tip)}">{frag}</span>'
        )
        cursor = end
    if cursor < len(text):
        out.append(html.escape(text[cursor:]))
    return out

def html_report(contract_text: str, rows: List[Dict], out_html: Path, out_csv: Path, out_jsonl: Path) -> None:
    """Generate a standalone HTML report with highlighted matches and a summary table linking CSV/JSONL outputs."""
    rows = dedupe_by_span(rows)
    spans = [(r["contract_clause_start"], r["contract_clause_end"], r) for r in rows]
    spans.sort(key=lambda x: x[0])

    segments = build_segments(contract_text, spans)
    highlighted_doc = "".join(segments).replace("\n", "<br>\n")

    table_rows = []
    for i, r in enumerate(rows):
        anchor = f"hl_{i}"
        table_rows.append(
            f"<tr>"
            f"<td><a href='#{anchor}'>[{html.escape(r['matched_id'])}]</a></td>"
            f"<td>{html.escape(r['title'])}</td>"
            f"<td>{html.escape(r['category'])}</td>"
            f"<td>{html.escape(str(r['relevance']))}</td>"
            f"<td>{r['score']:.2f}</td>"
            f"<td>({r['contract_clause_start']}, {r['contract_clause_end']})</td>"
            f"</tr>"
        )

    css = """
    <style>
      body { font-family: system-ui, -apple-system, Segoe UI, Roboto, Helvetica, Arial, sans-serif; margin: 24px; }
      h1 { margin-bottom: 0.25rem; }
      .meta { color: #666; margin-bottom: 1rem; }
      table { border-collapse: collapse; width: 100%; margin: 1rem 0; }
      th, td { padding: 8px 10px; border-bottom: 1px solid #e5e7eb; text-align: left; vertical-align: top; }
      th { background: #f9fafb; position: sticky; top: 0; }
      .legend { font-size: 0.9rem; margin-bottom: 1rem; }
      .hl { padding: 2px 3px; border-radius: 4px; border: 1px solid rgba(0,0,0,0.12); }
      .rel-high { background: #fde2e1; }
      .rel-med  { background: #fff0c2; }
      .rel-low  { background: #e1f3ff; }
      .rel-unknown { background: #eee; }
      .doc { white-space: normal; line-height: 1.5; font-size: 0.98rem; }
      .filelinks { margin: 8px 0 16px; }
      .filelinks a { margin-right: 12px; }
      .mono { font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }
    </style>
    """

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Clause Tagging Report</title>
{css}
</head>
<body>
  <h1>Clause Tagging Report</h1>
  <div class="meta">Generated by demo_highlight.py</div>

  <div class="filelinks">
    <a class="mono" href="{out_csv.name}">matches.csv</a>
    <a class="mono" href="{out_jsonl.name}">matches.jsonl</a>
  </div>

  <div class="legend">
    <strong>Legend:</strong>
    <span class="hl rel-high">high relevance</span>
    <span class="hl rel-med">medium relevance</span>
    <span class="hl rel-low">low relevance</span>
  </div>

  <h2>Matched Clauses</h2>
  <table>
    <thead><tr>
      <th>ID</th><th>Title</th><th>Category</th><th>Relevance</th><th>Score</th><th>Span</th>
    </tr></thead>
    <tbody>
      {''.join(table_rows) if table_rows else '<tr><td colspan="6"><em>No matches above threshold.</em></td></tr>'}
    </tbody>
  </table>

  <h2>Contract (highlighted)</h2>
  <div class="doc">{highlighted_doc}</div>
</body>
</html>
"""
    out_html.write_text(html_doc, encoding="utf-8")
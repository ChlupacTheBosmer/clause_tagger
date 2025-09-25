import regex as re
from typing import List, Dict

HEADING_NUMERIC_RE = re.compile(
    r"(?im)^(?:(?:section|article)\s+)?\d+(?:\.\d+)*(?:\s*[).:-])?\s+\S.+$"
)
HEADING_ROMAN_RE = re.compile(
    r"(?im)^(?:(?:section|article)\s+)?[ivxlcdm]+(?:\.\d+)*(?:\s*[).:-])?\s+\S.+$"
)


def _is_all_caps_heading(line: str) -> bool:
    """
    Heuristic: a short-ish line with high uppercase ratio and no trailing period
    acts like a heading. e.g., 'BREACH NOTIFICATION', 'SERVICE CONTINUITY:'
    """
    s = line.strip()
    if not s:
        return False
    # reject very long lines (likely body text)
    if len(s) < 3 or len(s) > 120:
        return False
    # many headings end with ':'; allow it
    if s.endswith("."):
        return False
    letters = [ch for ch in s if ch.isalpha()]
    if not letters:
        return False
    upper_ratio = sum(1 for ch in letters if ch.isupper()) / len(letters)
    return upper_ratio >= 0.75

def _is_title_case_heading(line: str, prev_blank: bool) -> bool:
    """
    Heuristic: Short line, each word TitleCased, preceded by a blank line.
    Handles headings like 'Data Transmission' that aren't numbered/ALL-CAPS.
    """
    s = line.strip()
    if not prev_blank:
        return False
    if len(s) < 3 or len(s) > 120:
        return False
    if s.endswith("."):
        return False
    words = s.split()
    if not words:
        return False
    # allow small words to be lowercase (of, and, the)
    small = {"of", "and", "the", "for", "to", "in", "on", "or", "a", "an"}
    ok = 0
    for w in words:
        if w.lower() in small:
            ok += 1
        elif w[:1].isupper() and (len(w) == 1 or w[1:].islower()):
            ok += 1
    return ok / max(1, len(words)) >= 0.8

def _is_colon_heading(line: str, prev_blank: bool) -> bool:
    """
    A line ending with ':' and preceded by a blank line is often a heading.
    """
    s = line.strip()
    return prev_blank and len(s) >= 3 and s.endswith(":") and not s.endswith("..:")


def _find_heading_indices(text: str) -> list[int]:
    """
    Scan the text line-by-line and collect absolute start indices of heading lines.
    Uses numeric/roman patterns + ALL-CAPS + 'colon heading' heuristic.
    """
    indices: list[int] = []
    lines = text.splitlines(keepends=True)
    pos = 0
    for i, line in enumerate(lines):
        raw = line.rstrip("\r\n")
        stripped = raw.strip()
        if not stripped:
            pos += len(line)
            continue

        # Strong patterns first
        if HEADING_NUMERIC_RE.match(stripped) or HEADING_ROMAN_RE.match(stripped):
            indices.append(pos)
            pos += len(line)
            continue

        # Heuristics
        prev_blank = (i > 0 and lines[i - 1].strip() == "")
        if (_is_all_caps_heading(raw)
                or _is_colon_heading(raw, prev_blank)
                or _is_title_case_heading(raw, prev_blank)):
            indices.append(pos)

        pos += len(line)

    # De-duplicate / keep in order
    indices = sorted(set(indices))
    return indices


def _split_by_paragraphs(text: str, start_at: int = 0) -> list[dict]:
    """
    Split by blank lines, returning spans relative to original text.
    Uses a progressive find from 'pos' to keep offsets correct even
    if paragraphs repeat text.
    """
    chunks = [p for p in re.split(r"\n\s*\n", text) if p.strip()]
    out = []
    pos = start_at
    for c in chunks:
        c_stripped = c.strip()
        # Find c_stripped starting at pos to avoid matching earlier duplicate
        start = text.find(c_stripped, pos)
        if start == -1:
            # fallback to unstripped search
            start = text.find(c, pos)
            if start == -1:
                # give up; skip this chunk
                continue
            end = start + len(c)
        else:
            end = start + len(c_stripped)
        pos = end
        out.append({"start": start, "end": end, "text": text[start:end]})
    return out


def split_into_clauses(text: str) -> list[dict]:
    """
    Split contract text into clause-like blocks with byte offsets.
    Strategy:
      1) Try heading-based segmentation (numeric/roman, ALL-CAPS, colon headings).
      2) Inside each heading chunk, if there are blank-line breaks, split into
         paragraphs but keep the first 'heading paragraph' joined with its body.
      3) If no headings detected, split by blank-line paragraphs globally.

    Returns list of dicts: {'start', 'end', 'text'} with offsets into original text.
    """
    # 1) Find heading starts
    heading_starts = _find_heading_indices(text)

    if not heading_starts:
        # 3) No headings at all → plain paragraphs
        return _split_by_paragraphs(text, start_at=0)

    # Ensure sentinel end
    heading_starts = sorted(heading_starts)
    heading_starts.append(len(text))

    out: list[dict] = []
    for i in range(len(heading_starts) - 1):
        start = heading_starts[i]
        end = heading_starts[i + 1]
        chunk = text[start:end]

        # 2) Inside a heading chunk, split on blank lines if present…
        if "\n\n" in chunk:
            # local paragraph split with absolute offsets
            inner = _split_by_paragraphs(text, start_at=start)
            # Filter to only paragraphs that are within [start, end)
            inner = [p for p in inner if start <= p["start"] < end]

            if inner:
                # Keep heading line with first body paragraph if the first looks like a heading
                first_para = inner[0]["text"]
                lines0 = first_para.splitlines()
                first_line = lines0[0].strip() if lines0 else ""
                # Consider it a title-only paragraph ONLY if it’s a single line that looks like a heading
                is_title_only = (
                        len(lines0) == 1 and (
                        HEADING_NUMERIC_RE.match(first_line)
                        or HEADING_ROMAN_RE.match(first_line)
                        or _is_all_caps_heading(first_line)
                        or _is_colon_heading(first_line, prev_blank=True)
                        or _is_title_case_heading(first_line, prev_blank=True)
                )
                )

                if is_title_only and len(inner) >= 2:
                    # merge first (title-only) paragraph with its immediate body
                    merged_start = inner[0]["start"]
                    merged_end = inner[1]["end"]
                    merged_text = text[merged_start:merged_end]
                    out.append({"start": merged_start, "end": merged_end, "text": merged_text})
                    for p in inner[2:]:
                        out.append(p)
                else:
                    # either the first paragraph already contains body (no need to merge),
                    # or there is no second paragraph
                    out.extend(inner)
            else:
                # no inner paragraphs found (unlikely), keep chunk
                out.append({"start": start, "end": end, "text": chunk})
        else:
            # No blank-line breaks; keep the chunk
            out.append({"start": start, "end": end, "text": chunk})

    # Optional: drop trivial whitespace-only spans (defensive)
    out = [c for c in out if c["text"].strip()]

    return out

WORD_RE = re.compile(r"\w+", re.UNICODE)

def tokenize(text: str) -> List[str]:
    """Unicode word tokenization for keyword/NEAR matching (lowercased tokens)."""
    return WORD_RE.findall(text.lower())

PUNCT_RE = re.compile(r"[^\w\s]", re.UNICODE)
WS_RE = re.compile(r"\s+")

def normalize(s: str) -> str:
    """Lowercase, strip punctuation, and collapse whitespace to a matching-friendly form."""
    s = s.lower()
    s = PUNCT_RE.sub(" ", s)
    s = WS_RE.sub(" ", s).strip()
    return s
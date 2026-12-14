"""Turns Notion Markdown (tables, numbered blocks, bullet notes) into row dicts."""

import re

from .contrast import is_contrast_header, parse_contrast_block
from .textutil import clean_md, inline_html


def extract_table_headers(markdown_text: str) -> list[str]:
    headers: list[str] = []
    lines = [ln.strip() for ln in markdown_text.splitlines() if ln.strip().startswith("|")]
    for idx, line in enumerate(lines):
        parts = [clean_md(cell) for cell in line.strip("|").split("|")]
        if not parts or all(re.fullmatch(r"[:\-]+", p) for p in parts if p):
            continue
        next_parts = (
            [clean_md(cell) for cell in lines[idx + 1].strip("|").split("|")]
            if idx + 1 < len(lines)
            else []
        )
        if next_parts and all(re.fullmatch(r"[:\-]+", p) for p in next_parts if p):
            for col_i, h in enumerate(parts):
                label = h if h else f"Column {col_i + 1}"
                if label not in headers:
                    headers.append(label)
            return headers
    return headers or ["Japanese", "Reading", "Meaning", "Notes"]


def get_row_lookup_value(row: dict[str, str], lookup_column: str) -> str:
    col = (lookup_column or "").strip()
    if not col:
        return (row.get("word") or row.get("term") or "").strip()

    m = re.fullmatch(r"(?:col(?:umn)?[:\s#-]*)?(\d+)", col, flags=re.IGNORECASE)
    if m:
        col_idx = int(m.group(1)) - 1
        cols = row.get("_columns") or []
        if 0 <= col_idx < len(cols):
            return cols[col_idx].strip()

    col_map = row.get("_by_header") or {}
    if col in col_map:
        return col_map[col].strip()
    col_lower = col.lower()
    for k, v in col_map.items():
        if k.lower() == col_lower:
            return v.strip()

    aliases = {
        "japanese": "word",
        "word": "word",
        "term": "term",
        "expression": "word",
        "reading": "reading",
        "kana": "reading",
        "furigana": "reading",
        "meaning": "meaning",
        "definition": "meaning",
        "notes": "notes",
        "note": "notes",
    }
    if col_lower in aliases and row.get(aliases[col_lower]):
        return row[aliases[col_lower]].strip()

    return (row.get("word") or row.get("term") or "").strip()


def _unwrap_grouped_lines(text: str) -> str:
    out: list[str] = []
    paren_depth = 0
    bracket_depth = 0
    for ch in text:
        if ch == "(":
            paren_depth += 1
            out.append(ch)
        elif ch == ")":
            paren_depth = max(0, paren_depth - 1)
            out.append(ch)
        elif ch == "[":
            bracket_depth += 1
            out.append(ch)
        elif ch == "]":
            bracket_depth = max(0, bracket_depth - 1)
            out.append(ch)
        elif ch in ("\r", "\n") and (paren_depth > 0 or bracket_depth > 0):
            if out and not out[-1].endswith(" "):
                out.append(" ")
        else:
            out.append(ch)
    return "".join(out)


def detect_input_format(markdown_text: str) -> str:
    text = markdown_text or ""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    pipe_lines = [ln for ln in lines if ln.startswith("|")]
    has_sep = any(
        re.fullmatch(r"[:\-\|\s]+", ln.strip("|")) and "-" in ln
        for ln in pipe_lines
    )
    if len(pipe_lines) >= 2 and has_sep:
        return "table"

    unwrapped = _unwrap_grouped_lines(text)
    numbered_starts = [ln for ln in unwrapped.splitlines() if _NUM_HEADER_RE.match(ln.strip())]
    # "1. Term (reading) — summary" style headers => numbered blocks
    numbered_headers = [
        ln for ln in numbered_starts
        if re.search(r"\s(?:—|–|―|::)\s", ln) or re.search(r"\svs\.?\s", ln, re.IGNORECASE) or re.match(r"^\s*(?:#{1,6}\s+)?\d+\.\s+.+\(.+\)\s*$", ln)
    ]
    if numbered_headers:
        return "numbered"
    bullet_terms = [ln for ln in lines if re.match(r"^[*\-•]\s+[^:]{1,90}:\s*\S", ln)]
    if len(bullet_terms) >= 2:
        return "bullets"
    if numbered_starts:
        return "numbered"

    if pipe_lines:
        return "table"
    return "numbered"


def _slug_key(label: str) -> str:
    return re.sub(r"[^a-zA-Z0-9]+", "_", clean_md(label).lower()).strip("_")


_NUM_HEADER_RE = re.compile(r"^(?:#{1,6}\s+)?\d+\.\s+\S+")


_KV_KEY = r"[A-Za-z][A-Za-z0-9 /_-]{0,40}"


def _md_key_value(content: str):
    """'**Part of speech:** Noun' / '**Part of speech**: Noun' / 'Part of speech: Noun' -> (key, value)."""
    m = (
        re.match(rf"^\*\*({_KV_KEY}):\*\*\s*(.*)$", content)
        or re.match(rf"^\*\*({_KV_KEY})\*\*\s*:\s*(.*)$", content)
        or re.match(rf"^({_KV_KEY}):\s*(.*)$", content)
    )
    return (m.group(1).strip(), m.group(2).strip()) if m else None


def parse_numbered_blocks(markdown_text: str) -> list[dict[str, str]]:
    unwrapped = _unwrap_grouped_lines(markdown_text or "")
    lines = unwrapped.splitlines()

    blocks: list[list[str]] = []
    current: list[str] = []
    for raw_ln in lines:
        stripped = raw_ln.strip()
        if not stripped:
            if current:
                current.append("")
            continue
        if _NUM_HEADER_RE.match(stripped):
            if current:
                blocks.append(current)
            current = [stripped]
        elif current:
            current.append(raw_ln.rstrip())
    if current:
        blocks.append(current)

    rows: list[dict[str, str]] = []
    for block in blocks:
        non_empty = [ln.strip() for ln in block if ln.strip()]
        if not non_empty:
            continue

        header_raw = re.sub(r"^(?:#{1,6}\s+)?\d+\.\s+", "", non_empty[0]).strip()
        if is_contrast_header(header_raw):
            pairs = [(len(l) - len(l.lstrip()), l.strip()) for l in block[1:] if l.strip()]
            rows.extend(parse_contrast_block(header_raw, pairs))
            continue
        m_dash = re.match(r"^(.+?)\s+(?:—|–|―|::)\s+(.+)$", header_raw)
        if m_dash:
            head_part = m_dash.group(1).strip()
            summary_part = m_dash.group(2).strip()
        else:
            head_part = header_raw
            summary_part = ""

        reading_part = ""
        m_paren = re.match(r"^(.+?)\s*\(([^()]+)\)\s*$", head_part)
        if m_paren:
            candidate_reading = m_paren.group(2).strip()
            # Only treat as reading if it contains kana, kanji, or letters (romaji).
            # Pure numbers/punctuation like (1), (2), (a), (b) are not readings.
            if re.search(r"[぀-ヿ一-鿿A-Za-z]", candidate_reading):
                term_part = clean_md(m_paren.group(1))
                reading_part = clean_md(candidate_reading)
            else:
                term_part = clean_md(head_part)
        else:
            term_part = clean_md(head_part)

        detail = [(len(l) - len(l.lstrip()), l.strip()) for l in block[1:] if l.strip()]
        meta_kv: dict[str, str] = {}
        structure_html = ""
        examples_items: list[str] = []
        body_html_parts: list[str] = []
        in_examples = False
        examples_indent = -1

        for indent, line in detail:
            if re.match(r"^(?:[-*•]\s+)?\(\s*add\b.*\)\s*$", line, re.IGNORECASE):
                continue  # skip "(Add 1–2 of your own sentences here)" placeholders
            bullet_match = re.match(r"^[-*•]\s+(.+)$", line)
            if bullet_match:
                content = bullet_match.group(1).strip()
                kv = _md_key_value(content)
                if in_examples and (indent > examples_indent or kv is None):
                    examples_items.append(content)
                    body_html_parts.append(f"&nbsp;&nbsp;• {inline_html(content)}")
                    continue
                if kv:
                    key_raw, val_raw = kv
                    slug = _slug_key(key_raw)
                    if slug in {"examples", "example"}:
                        in_examples = True
                        examples_indent = indent
                        if val_raw:
                            examples_items.append(val_raw)
                            body_html_parts.append(f"<b>{clean_md(key_raw)}:</b> {inline_html(val_raw)}")
                        else:
                            body_html_parts.append(f"<b>{clean_md(key_raw)}:</b>")
                    else:
                        in_examples = False
                        if slug:
                            meta_kv[slug] = clean_md(val_raw)
                            if slug == "structure":
                                structure_html = inline_html(val_raw)
                        body_html_parts.append(f"<b>{clean_md(key_raw)}:</b> {inline_html(val_raw)}")
                else:
                    in_examples = False
                    body_html_parts.append(f"• {inline_html(content)}")
            else:
                if in_examples:
                    examples_items.append(line)
                    body_html_parts.append(f"&nbsp;&nbsp;• {inline_html(line)}")
                else:
                    body_html_parts.append(inline_html(line))

        summary_clean = clean_md(summary_part)
        meaning_val = (
            meta_kv.get("meaning")
            or summary_clean
            or meta_kv.get("definition")
            or meta_kv.get("summary")
            or ""
        )
        notes_pieces = []
        for k, v in meta_kv.items():
            if k not in {"meaning", "definition", "summary"} and v:
                notes_pieces.append(f"{k.replace('_', ' ').title()}: {v}")
        if examples_items:
            notes_pieces.append("Examples: " + " / ".join(clean_md(x) for x in examples_items))
        notes_val = " | ".join(notes_pieces)

        if not summary_part and meta_kv.get("meaning"):
            # the meaning is already shown as the summary; don't repeat it in the body
            body_html_parts = [x for x in body_html_parts if not x.startswith("<b>Meaning:</b>")]
        body_html = "<br>".join(body_html_parts)

        row_dict: dict[str, str] = {
            "word": term_part,
            "term": term_part,
            "summary": summary_clean,
            "body": body_html,
            "reading": reading_part,
            "meaning": meaning_val,
            "notes": notes_val,
            "_columns": [term_part, reading_part, meaning_val, notes_val],
            "_by_header": {
                "Term": term_part,
                "Japanese": term_part,
                "Reading": reading_part,
                "Meaning": meaning_val,
                "Summary": summary_clean,
                "Notes": notes_val,
            },
            "_enabled": True,
        }
        for k, v in meta_kv.items():
            if k not in row_dict:
                row_dict[k] = v
        if structure_html:
            row_dict["structure"] = structure_html
        if examples_items and "examples" not in row_dict:
            row_dict["examples"] = "<br>".join(inline_html(x) for x in examples_items)

        rows.append(row_dict)
    return rows


def parse_bullet_terms(markdown_text: str) -> list[dict[str, str]]:
    """Parse '* Term: definition' study notes. Numbered lines under a bullet become its steps.
    Bullets with no definition (e.g. 'Hardware & Virtualization:') act as section labels.
    Markdown headings (#, ##, ###) are tracked as section context.
    Top-level numbered items (not under a bullet) become separate entries."""
    rows: list[dict[str, str]] = []
    section = ""
    cur: dict | None = None

    # Pre-scan: find all markdown headings and emoji headings and their line numbers
    heading_lines: dict[int, str] = {}
    for i, raw in enumerate((markdown_text or "").splitlines()):
        line = raw.strip()
        m = re.match(r"^(#{1,6})\s+(.+)$", line)
        if m:
            heading_lines[i] = m.group(2).strip()
        elif line and (line.startswith("📚") or line.startswith("💻") or line.startswith("🧠")
                       or line.startswith("🧪") or line.startswith("❓") or line.startswith("➡️")):
            # Emoji headings like "📚 What I Learned" - strip emoji
            heading_lines[i] = re.sub(r"^[^\w\s]+[\s]*", "", line).strip()

    def _current_section(line_idx: int) -> str:
        """Find the most recent heading before line_idx."""
        latest = ""
        for idx, heading in heading_lines.items():
            if idx < line_idx:
                latest = heading
            else:
                break
        return latest

    def _finish():
        nonlocal cur, section
        if cur is None:
            return
        has_def = bool(cur["definition"])
        is_top_level = cur.get("_is_top_level_numbered", False)
        if not has_def and not cur["steps"] and not is_top_level:
            section = cur["term"]
        else:
            definition = inline_html(cur["definition"]) if has_def else ""
            parts = [definition] if definition else []
            if cur["steps"]:
                parts.append("<br>".join(f"{i}. {inline_html(s)}" for i, s in enumerate(cur["steps"], 1)))
            body = "<br>".join(parts)
            summary = clean_md(cur["definition"])
            term = cur["term"]
            rows.append({
                "word": term,
                "term": term,
                "summary": summary,
                "body": body,
                "reading": "",
                "meaning": summary,
                "notes": section,
                "section": cur.get("section", section),
                "extra": cur["extra"],
                "steps": "<br>".join(f"{i}. {inline_html(s)}" for i, s in enumerate(cur["steps"], 1)),
                "_columns": [term, "", summary, section],
                "_by_header": {"Term": term, "Japanese": term, "Meaning": summary,
                               "Summary": summary, "Notes": section, "Section": section},
                "_enabled": True,
            })
        cur = None

    def _is_placeholder(content: str) -> bool:
        """Detect placeholder bullets like '(Explain...)' or '(Add...)'."""
        content_lower = content.lower().strip()
        return (
            content_lower.startswith("(explain") or
            content_lower.startswith("(add") or
            content_lower.startswith("(your") or
            content_lower.startswith("(write") or
            content_lower.startswith("(fill")
        )

    lines = (markdown_text or "").splitlines()
    for line_idx, raw in enumerate(lines):
        line = raw.strip()
        if not line:
            continue

        # Update section from markdown headings
        sec = _current_section(line_idx)
        if sec and sec != section:
            # New section heading - finish current bullet before switching sections
            _finish()
            section = sec

        bullet = re.match(r"^[*\-•]\s+(.+)$", line)
        numbered = re.match(r"^\d+\.\s+(.+)$", line)

        if bullet:
            # If current cur is a top-level numbered entry, treat bullet as its step
            if cur is not None and cur.get("_is_top_level_numbered", False):
                content = bullet.group(1).strip()
                if _is_placeholder(content):
                    continue
                cur["steps"].append(content)
                continue
            _finish()
            content = bullet.group(1).strip()
            if _is_placeholder(content):
                continue  # Skip placeholder bullets
            m = (
                re.match(r"^\*\*([^*]{1,90}?):\*\*\s*(.*)$", content)
                or re.match(r"^\*\*([^*]{1,90}?)\*\*\s*:\s*(.*)$", content)
                or re.match(r"^([^:]{1,90}?):\s*(.*)$", content)
            )
            if not m:
                continue
            term_raw, definition = clean_md(m.group(1)), m.group(2).strip()
            extra = ""
            mp = re.match(r"^(.*?\S)\s*\((.+)\)\s*$", term_raw)
            if mp:
                term_raw, extra = mp.group(1).strip(), mp.group(2).strip()
            cur = {"term": term_raw, "definition": definition, "extra": extra, "steps": [], "section": section}
        elif numbered:
            # Numbered item - if we have a current top-level numbered entry, it's a NEW top-level entry (sibling)
            # Only treat as step if it's a bullet under a top-level entry (handled in bullet branch)
            if cur is not None and cur.get("_is_top_level_numbered", False):
                _finish()
                content = numbered.group(1).strip()
                # Try to parse as "Term: definition"
                m = (
                    re.match(r"^\*\*([^*]{1,90}?):\*\*\s*(.*)$", content)
                    or re.match(r"^\*\*([^*]{1,90}?)\*\*\s*:\s*(.*)$", content)
                    or re.match(r"^([^:]{1,90}?):\s*(.*)$", content)
                )
                if m:
                    term_raw, definition = clean_md(m.group(1)), m.group(2).strip()
                else:
                    term_raw, definition = content, ""
                extra = ""
                mp = re.match(r"^(.*?\S)\s*\((.+)\)\s*$", term_raw)
                if mp:
                    term_raw, extra = mp.group(1).strip(), mp.group(2).strip()
                cur = {"term": term_raw, "definition": definition, "extra": extra, "steps": [], "section": section, "_is_top_level_numbered": True}
            elif cur is not None:
                # Current cur is a bullet entry - numbered is a step
                cur["steps"].append(numbered.group(1).strip())
            else:
                # No current cur - top-level numbered entry
                _finish()
                content = numbered.group(1).strip()
                # Try to parse as "Term: definition"
                m = (
                    re.match(r"^\*\*([^*]{1,90}?):\*\*\s*(.*)$", content)
                    or re.match(r"^\*\*([^*]{1,90}?)\*\*\s*:\s*(.*)$", content)
                    or re.match(r"^([^:]{1,90}?):\s*(.*)$", content)
                )
                if m:
                    term_raw, definition = clean_md(m.group(1)), m.group(2).strip()
                else:
                    term_raw, definition = content, ""
                extra = ""
                mp = re.match(r"^(.*?\S)\s*\((.+)\)\s*$", term_raw)
                if mp:
                    term_raw, extra = mp.group(1).strip(), mp.group(2).strip()
                cur = {"term": term_raw, "definition": definition, "extra": extra, "steps": [], "section": section, "_is_top_level_numbered": True}
    _finish()
    return rows


def parse_notion_table(markdown_text: str) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    current_headers: list[str] = []
    raw_lines = [ln.strip() for ln in markdown_text.splitlines() if ln.strip().startswith("|")]

    for idx, line in enumerate(raw_lines):
        parts = [clean_md(cell) for cell in line.strip("|").split("|")]
        if len(parts) < 2:
            continue

        if all(re.fullmatch(r"[:\-]+", p) for p in parts if p):
            continue

        next_parts = (
            [clean_md(cell) for cell in raw_lines[idx + 1].strip("|").split("|")]
            if idx + 1 < len(raw_lines)
            else []
        )
        if next_parts and all(re.fullmatch(r"[:\-]+", p) for p in next_parts if p):
            current_headers = [h if h else f"Column {i + 1}" for i, h in enumerate(parts)]
            continue

        first_lower = parts[0].lower()
        second_lower = parts[1].lower() if len(parts) > 1 else ""
        if first_lower in {"japanese", "word", "expression", "term"} and second_lower in {
            "reading",
            "kana",
            "furigana",
        }:
            if not current_headers:
                current_headers = [h if h else f"Column {i + 1}" for i, h in enumerate(parts)]
            continue

        headers_for_row = current_headers or [f"Column {i + 1}" for i in range(len(parts))]
        by_header = {
            (headers_for_row[i] if i < len(headers_for_row) else f"Column {i + 1}"): parts[i]
            for i in range(len(parts))
        }

        row_item = {
            "_columns": parts,
            "_by_header": by_header,
            "_enabled": True,
        }
        for i, cell_val in enumerate(parts):
            hdr = headers_for_row[i] if i < len(headers_for_row) else f"column_{i + 1}"
            slug = _slug_key(hdr) or f"column_{i + 1}"
            row_item[slug] = cell_val
            if hdr not in row_item:
                row_item[hdr] = cell_val
        # Keep fallback aliases only if not already set by actual column names
        row_item.setdefault("word", parts[0])
        row_item.setdefault("term", parts[0])
        row_item.setdefault("reading", parts[1] if len(parts) > 1 else "")
        row_item.setdefault("meaning", parts[2] if len(parts) > 2 else "")
        row_item.setdefault("notes", parts[3] if len(parts) > 3 else "")
        row_item.setdefault("summary", parts[2] if len(parts) > 2 else "")
        row_item.setdefault("body", parts[3] if len(parts) > 3 else "")
        rows.append(row_item)
    return rows


def parse_input_rows(markdown_text: str, format_mode: str = "auto") -> tuple[str, list[dict[str, str]]]:
    mode = (format_mode or "auto").lower()
    resolved = detect_input_format(markdown_text) if mode == "auto" else mode
    if resolved == "numbered":
        return resolved, parse_numbered_blocks(markdown_text)
    if resolved == "bullets":
        return resolved, parse_bullet_terms(markdown_text)
    return "table", parse_notion_table(markdown_text)

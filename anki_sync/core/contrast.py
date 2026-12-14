"""Comparison entries such as:

    1. 本気 (ほんき / honki) vs. 正直 (しょうじき / shoujiki)
    * 本気 (honki — serious / earnest): About taking something seriously.
    * 正直 (shoujiki — honest): Contrasts with lying.
    Examples:
    * 本気で勉強している。 (Honki de ...) — I'm studying seriously.

Each side becomes its own word row, and one extra "A vs. B" comparison row is added.
"""

import re

from .kana import reading_to_kana
from .textutil import clean_md, inline_html

VS_RE = re.compile(r"\s+vs\.?\s+", re.IGNORECASE)
_KANA_RE = re.compile(r"[\u3040-\u30ff]")
_DASH_SPLIT = re.compile(r"\s+[—–―-]\s+|[—–―]")
_PLACEHOLDER_RE = re.compile(r"^(?:[-*•]\s+)?\(\s*add\b.*\)\s*$", re.IGNORECASE)


def is_contrast_header(header_raw: str) -> bool:
    return bool(VS_RE.search(header_raw))


def _split_side(text: str) -> tuple[str, str]:
    m = re.match(r"^(.+?)\s*[\(（]([^()（）]*)[\)）]\s*$", text.strip())
    if m:
        return clean_md(m.group(1)), clean_md(m.group(2))
    return clean_md(text), ""


def _match_entry(content: str, sides: list[dict]):
    """'本気 (honki — serious): About ...' -> (side, paren, description) if it starts with a known word."""
    plain = content.replace("**", "")
    for side in sides:
        m = re.match(
            r"^" + re.escape(side["word"]) + r"\s*(?:[\(（]([^()（）]*)[\)）])?\s*[:：]\s*(.*)$", plain
        )
        if m:
            return side, (m.group(1) or "").strip(), m.group(2).strip()
    return None


def _row(term, reading, meaning, summary, body, notes, extra):
    row = {
        "word": term, "term": term, "summary": summary, "body": body,
        "reading": reading, "meaning": meaning, "notes": notes,
        "_columns": [term, reading, meaning, notes],
        "_by_header": {"Term": term, "Japanese": term, "Reading": reading,
                       "Meaning": meaning, "Summary": summary, "Notes": notes},
        "_enabled": True,
    }
    row.update(extra)
    return row


def parse_contrast_block(header_raw: str, detail: list[tuple[int, str]]) -> list[dict]:
    """detail: (indent, text) for the lines under the header. Returns word rows + one comparison row."""
    header_note = ""
    m_dash = re.match(r"^(.+?)\s+(?:—|–|―|::)\s+(.+)$", header_raw)
    if m_dash:
        header_raw, header_note = m_dash.group(1).strip(), clean_md(m_dash.group(2))

    sides: list[dict] = []
    for part in [p.strip() for p in VS_RE.split(header_raw) if p.strip()]:
        word, paren = _split_side(part)
        kana_hint = roma_hint = ""
        if paren:
            if _KANA_RE.search(paren):
                kana_hint = next((s.strip() for s in paren.split("/") if _KANA_RE.search(s)), "")
            elif len(paren.split()) <= 2:
                roma_hint = paren
            else:
                header_note = header_note or paren
        sides.append({"word": word, "kana": kana_hint, "roma": roma_hint, "reading": "",
                      "meaning": "", "nuance": "", "examples": []})
    if len(sides) < 2:
        return []

    examples: list[str] = []
    other_lines: list[str] = []
    in_examples = False
    for _indent, line in detail:
        if _PLACEHOLDER_RE.match(line):
            continue
        content = re.sub(r"^[-*•]\s+", "", line).strip()
        label = content.replace("*", "").strip().rstrip(":：").strip().lower()
        if label in ("example", "examples"):
            in_examples = True
            continue
        entry = _match_entry(content, sides)
        if entry:
            side, paren, desc = entry
            in_examples = False
            reading_part = ""
            if paren:
                bits = _DASH_SPLIT.split(paren, maxsplit=1)
                reading_part = bits[0].strip()
                if len(bits) == 2:
                    side["meaning"], side["nuance"] = bits[1].strip(), desc
                else:
                    side["meaning"] = desc
            else:
                side["meaning"] = desc
            side["reading"] = side["kana"] or reading_part or side["roma"]
            continue
        if in_examples:
            examples.append(content)
        else:
            other_lines.append(content)

    for side in sides:
        side["reading"] = side["reading"] or side["kana"] or side["roma"]
    for ex in examples:
        japanese = re.split(r"\s+[\(（]", ex, maxsplit=1)[0]
        owners = [s for s in sides if s["word"] in japanese]
        if len(owners) == 1:
            owners[0]["examples"].append(ex)

    rows: list[dict] = []
    for i, s in enumerate(sides):
        body_parts = []
        if s["nuance"]:
            body_parts.append(f"<b>Nuance:</b> {inline_html(s['nuance'])}")
        if s["examples"]:
            body_parts.append("<b>Examples:</b>")
            body_parts += [f"&nbsp;&nbsp;• {inline_html(x)}" for x in s["examples"]]
        notes_pieces = []
        if s["nuance"]:
            notes_pieces.append(f"Nuance: {clean_md(s['nuance'])}")
        if s["examples"]:
            notes_pieces.append("Examples: " + " / ".join(clean_md(x) for x in s["examples"]))
        extra = {"_kind": "word", "_contrast": i}
        if s["nuance"]:
            extra["nuance"] = s["nuance"]
        if s["examples"]:
            extra["examples"] = "<br>".join(inline_html(x) for x in s["examples"])
        rows.append(_row(s["word"], s["reading"], s["meaning"], s["meaning"],
                         "<br>".join(body_parts), " | ".join(notes_pieces), extra))

    blocks = []
    if header_note:
        blocks.append(f"<i>{inline_html(header_note)}</i>")
    for s in sides:
        kana = reading_to_kana(s["reading"], s["word"]) if s["reading"] else ""
        head = f"<b>{inline_html(s['word'])}</b>" + (f" ({inline_html(kana)})" if kana else "")
        head += f" — {inline_html(s['meaning'])}" if s["meaning"] else ""
        blocks.append(head + (f"<br>{inline_html(s['nuance'])}" if s["nuance"] else ""))
    if other_lines:
        blocks.append("<br>".join(inline_html(x) for x in other_lines))
    description = "<br><br>".join(blocks)  # everything except the examples
    if examples:
        blocks.append("<b>Examples:</b><br>" + "<br>".join(f"&nbsp;&nbsp;• {inline_html(x)}" for x in examples))
    term = " vs. ".join(s["word"] for s in sides)
    rows.append(_row(term, "", "", "", "<br><br>".join(blocks), "",
                     {"_kind": "comparison", "_tags": ["contrast"], "nuance": description,
                      **({"examples": "<br>".join(inline_html(x) for x in examples)} if examples else {})}))
    return rows

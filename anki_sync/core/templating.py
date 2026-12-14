"""Fills Anki field templates like {japanese} / {reading} from a parsed row."""

import re

from .kana import clean_reading_kana, format_furigana_word
from .speech import example_speech_text, speech_text
from .parsing import _slug_key, detect_input_format, extract_table_headers, parse_bullet_terms, parse_notion_table, parse_numbered_blocks


class _SafeFormatDict(dict):
    def __missing__(self, key):
        if not isinstance(key, str):
            return ""
        if key in self:
            return self[key]
        slug = _slug_key(key)
        if slug and slug in self:
            return self[slug]
        lower_map = {str(k).lower(): v for k, v in self.items()}
        if key.lower() in lower_map:
            return lower_map[key.lower()]
        if slug and slug.lower() in lower_map:
            return lower_map[slug.lower()]
        return ""


def extract_available_placeholders(
    markdown_text: str,
    format_mode: str = "auto",
    parsed_rows: list[dict[str, str]] | None = None,
) -> list[str]:
    mode = (format_mode or "auto").lower()
    resolved = detect_input_format(markdown_text) if mode == "auto" else mode
    if parsed_rows is not None:
        rows = parsed_rows
    elif resolved == "numbered":
        rows = parse_numbered_blocks(markdown_text)
    elif resolved == "bullets":
        rows = parse_bullet_terms(markdown_text)
    else:
        rows = parse_notion_table(markdown_text)

    ordered: list[str] = []
    seen: set[str] = set()

    def _add_key(k: str):
        clean_k = (k or "").strip()
        if clean_k and not clean_k.startswith("_") and clean_k not in seen:
            seen.add(clean_k)
            ordered.append(clean_k)

    if resolved in ("numbered", "bullets"):
        for k in ("term", "summary", "body"):
            _add_key(k)
        for r in rows:
            for k in r.keys():
                if k not in {"word", "word_formatted", "reading", "reading_clean", "meaning", "notes"}:
                    _add_key(k)
    else:
        headers = extract_table_headers(markdown_text)
        for h in headers:
            slug = _slug_key(h)
            if slug:
                _add_key(slug)
        for r in rows:
            for k in r.keys():
                if k not in {"word", "term", "summary", "body", "reading", "reading_clean", "word_formatted", "meaning", "notes"} and k == _slug_key(k):
                    _add_key(k)

    for k in ("speech", "example_speech", "related"):
        _add_key(k)
    return [f"{{{k}}}" for k in ordered]


def format_field_value(template: str, row: dict[str, str], furigana_mode: str = "keep") -> str:
    enriched = _SafeFormatDict(row)
    base_word = row.get("word") or row.get("term") or ""
    enriched["word"] = base_word
    enriched["term"] = row.get("term") or base_word
    enriched["summary"] = row.get("summary") or row.get("meaning") or ""
    enriched["body"] = row.get("body") or row.get("notes") or ""
    enriched["word_formatted"] = format_furigana_word(
        base_word, row.get("reading", ""), furigana_mode
    )
    enriched["reading_clean"] = clean_reading_kana(row.get("reading", ""))
    enriched["speech"] = speech_text(row)
    enriched["example_speech"] = example_speech_text(row)
    formatted = template.format_map(enriched)
    formatted = re.sub(r"<i>\s*</i>", "", formatted)
    formatted = re.sub(r"<b>[^<]*:</b>\s*(?:<br>|$)", "", formatted)
    formatted = re.sub(r"(<br>\s*){2,}", "<br>", formatted)
    return re.sub(r"^(<br>\s*)+|(<br>\s*)+$", "", formatted)

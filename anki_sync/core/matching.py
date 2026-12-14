"""Helpers for tags and for matching Anki notes against a lookup term."""

import re


def parse_tags_input(raw_tags: str) -> list[str]:
    tokens = re.split(r"[,;\n]+", raw_tags)
    tags: list[str] = []
    for token in tokens:
        for piece in token.strip().split():
            cleaned = piece.strip()
            if cleaned and cleaned not in tags:
                tags.append(cleaned)
    return tags


def strip_html_and_spaces(text: str) -> str:
    no_tags = re.sub(r"<[^>]+>", "", text)
    no_entities = (
        no_tags.replace("&nbsp;", " ")
        .replace("&amp;", "&")
        .replace("&lt;", "<")
        .replace("&gt;", ">")
    )
    return re.sub(r"\s+", " ", no_entities).strip()


def note_matches_term(note_info: dict, lookup_term: str, search_field: str, match_mode: str = "exact") -> bool:
    fields = note_info.get("fields") or {}
    target = lookup_term.strip()
    if not target:
        return False

    def _compare(val: str) -> bool:
        if match_mode == "includes":
            return target in val
        return val == target

    if search_field:
        field_obj = fields.get(search_field)
        if not field_obj:
            return False
        val = strip_html_and_spaces(field_obj.get("value", ""))
        return _compare(val)

    for field_obj in fields.values():
        val = strip_html_and_spaces((field_obj or {}).get("value", ""))
        if _compare(val):
            return True
    return False

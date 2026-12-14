"""Row search: does a parsed row match what the user typed in the search box?"""

import re


def row_haystack(row: dict) -> str:
    parts = [str(row.get(k, "")) for k in ("term", "word", "reading", "meaning", "summary", "notes")]
    return re.sub(r"<[^>]+>", " ", " ".join(parts)).lower()


def row_matches(row: dict, query: str) -> bool:
    """Every word typed must appear somewhere in the row (term, reading, meaning, notes)."""
    tokens = (query or "").lower().split()
    if not tokens:
        return True
    haystack = row_haystack(row)
    return all(t in haystack for t in tokens)

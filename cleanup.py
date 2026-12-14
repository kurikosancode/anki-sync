"""Row post-processing: remove pointless notes, and choose which A-vs-B rows to keep."""

import re

_LABEL_ONLY = re.compile(r"<b>[^<]*:</b>\s*(?=<br>|$)")


def compile_patterns(patterns: list[str]) -> tuple[list[re.Pattern], list[str]]:
    """-> (compiled patterns, patterns that were not valid regexes)"""
    good: list[re.Pattern] = []
    bad: list[str] = []
    for p in patterns:
        p = p.strip()
        if not p:
            continue
        try:
            good.append(re.compile(p, re.IGNORECASE))
        except re.error:
            bad.append(p)
    return good, bad


def clean_text(text: str, compiled: list[re.Pattern]) -> str:
    out = text
    for rx in compiled:
        out = rx.sub("", out)
    if out == text:
        return text
    out = re.sub(r"[ \t]{2,}", " ", out)
    without_labels = _LABEL_ONLY.sub("", out)  # "<b>Notes:</b>" left with nothing after it
    if without_labels != out:
        out = re.sub(r"(?:<br>\s*){2,}", "<br>", without_labels)
    out = re.sub(r"^(?:\s*<br>)+|(?:<br>\s*)+$", "", out)
    return out.strip()


def apply_cleanup(rows: list[dict], patterns: list[str]) -> list[str]:
    """Remove matches of the patterns from every text field of every row (in place).
    Returns the patterns that were not valid regexes."""
    compiled, bad = compile_patterns(patterns)
    if not compiled:
        return bad
    for r in rows:
        for k, v in list(r.items()):
            if k.startswith("_"):
                continue
            if isinstance(v, str):
                r[k] = clean_text(v, compiled)
        cols = r.get("_columns")
        if isinstance(cols, list):
            r["_columns"] = [clean_text(c, compiled) if isinstance(c, str) else c for c in cols]
        by_header = r.get("_by_header")
        if isinstance(by_header, dict):
            r["_by_header"] = {k: clean_text(v, compiled) if isinstance(v, str) else v for k, v in by_header.items()}
    return bad


def apply_contrast_mode(rows: list[dict], mode: str) -> list[dict]:
    """For 'A vs. B' entries: 'words' keeps the per-word rows, 'comparison' keeps only the
    A-vs-B row, 'both' keeps everything. Rows that are not part of a comparison are never dropped."""
    if mode == "words":
        return [r for r in rows if r.get("_kind") != "comparison"]
    if mode == "comparison":
        return [r for r in rows if r.get("_kind") != "word"]
    return rows

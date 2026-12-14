"""Splits a whole Notion page into sections, and decides which profile each section belongs to."""

import re
from dataclasses import dataclass

_HEADING = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")
_ENTRY_HEADING = re.compile(r"^#{1,6}\s+(?:\*\*)?\d+\.\s")


@dataclass
class Section:
    title: str
    level: int
    text: str
    line: int


def normalize_title(title: str) -> str:
    """'📝 Vocabulary & Kanji' -> 'vocabulary & kanji' (emoji and Markdown marks removed)."""
    cleaned = re.sub(r"[*_`~]", "", title)
    cleaned = re.sub(r"[^\w\s&/()'\-:]", " ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip().lower()


def split_sections(text: str) -> list[Section]:
    """Every heading except numbered entries ('#### 1. 畳 ...') starts a new section; numbered entry
    headings stay inside the section they belong to."""
    sections: list[Section] = []
    title, level, start, buf = "", 0, 1, []

    def flush():
        body = "\n".join(buf).strip("\n")
        if title or body.strip():
            sections.append(Section(title, level, body, start))

    for lineno, line in enumerate((text or "").splitlines(), start=1):
        m = _HEADING.match(line)
        if m and not _ENTRY_HEADING.match(line):
            flush()
            title, level, start, buf = m.group(2).strip(), len(m.group(1)), lineno, []
        else:
            buf.append(line)
    flush()
    return sections


def match_rule_index(title: str, rules: list[dict]) -> tuple[str | None, int | None]:
    """First rule whose 'match' text is in the section title -> (its profile, its position in the list).
    The position is the section's priority (0 = highest). A profile of '' means ignore the section;
    (None, None) means no rule matches. A match starting with 're:' is a regular expression."""
    norm = normalize_title(title)
    for index, rule in enumerate(rules):
        pattern = (rule.get("match") or "").strip()
        if not pattern:
            continue
        if pattern.lower().startswith("re:"):
            try:
                if re.search(pattern[3:], norm, re.IGNORECASE):
                    return rule.get("profile", ""), index
            except re.error:
                continue
        elif pattern.lower() in norm:
            return rule.get("profile", ""), index
    return None, None


def match_rule(title: str, rules: list[dict]) -> str | None:
    """The profile of the first matching rule ('' = ignore), or None if no rule matches."""
    return match_rule_index(title, rules)[0]

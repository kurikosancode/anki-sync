"""Related words: words that share a kanji, or have exactly the same sound.

Off by default. Results go into the {related} placeholder and/or tags such as kanji::人 and sound::におい.
"""

import re
from dataclasses import dataclass

from .kana import reading_to_kana

_KANJI = re.compile(r"[\u4e00-\u9fff々]")


@dataclass
class Group:
    kind: str            # "kanji" or "sound"
    key: str             # the kanji, or the shared reading
    members: list[int]   # indexes into the rows list

    @property
    def id(self) -> str:
        return f"{self.kind}:{self.key}"


def _to_hiragana(text: str) -> str:
    return "".join(chr(ord(c) - 0x60) if "\u30a1" <= c <= "\u30f6" else c for c in text)


def sound_key(row: dict) -> str:
    """Normalised first reading of a row (kana, no spaces), or '' if it has none."""
    reading = (row.get("reading") or "").split("/")[0].strip()
    if not reading:
        return ""
    kana = reading_to_kana(reading, row.get("word", ""))
    return _to_hiragana(re.sub(r"[\s\-・]", "", kana))


def _eligible(rows: list[dict]) -> list[int]:
    """Row indexes to consider: not comparison rows, and one row per distinct term."""
    seen, out = set(), []
    for i, r in enumerate(rows):
        term = (r.get("term") or r.get("word") or "").strip()
        if r.get("_kind") == "comparison" or not term or term in seen:
            continue
        seen.add(term)
        out.append(i)
    return out


def find_groups(rows: list[dict], same_kanji: bool = True, same_sound: bool = True,
                max_size: int = 6, skip_kanji: str = "") -> list[Group]:
    idxs = _eligible(rows)
    groups: list[Group] = []
    if same_kanji:
        by_kanji: dict[str, list[int]] = {}
        for i in idxs:
            for ch in dict.fromkeys(_KANJI.findall(rows[i].get("term") or rows[i].get("word") or "")):
                if ch not in skip_kanji:
                    by_kanji.setdefault(ch, []).append(i)
        groups += [Group("kanji", ch, m) for ch, m in by_kanji.items() if 2 <= len(m) <= max(2, max_size)]
    if same_sound:
        by_sound: dict[str, list[int]] = {}
        for i in idxs:
            key = sound_key(rows[i])
            if key:
                by_sound.setdefault(key, []).append(i)
        groups += [Group("sound", k, m) for k, m in by_sound.items() if 2 <= len(m) <= max(2, max_size)]
    return groups


def describe(group: Group, rows: list[dict]) -> str:
    words = ", ".join(rows[i].get("term") or rows[i].get("word") or "" for i in group.members)
    label = "Same kanji" if group.kind == "kanji" else "Same sound"
    return f"{label} {group.key}: {words}"


def _member_text(row: dict) -> str:
    term = row.get("term") or row.get("word") or ""
    key = sound_key(row)
    return f"{term} ({key})" if key and key != term else term


def apply_groups(rows: list[dict], groups: list[Group], off: set[str] | frozenset = frozenset(),
                 to_tags: bool = True, to_field: bool = True) -> int:
    """Write each row's related words into row['related'] and row['_tags']. Returns the number of groups used."""
    lines: dict[int, list[str]] = {}
    tags: dict[int, list[str]] = {}
    used = 0
    for g in groups:
        if g.id in off:
            continue
        used += 1
        label = f"Same kanji {g.key}" if g.kind == "kanji" else f"Same sound ({g.key})"
        for i in g.members:
            others = " · ".join(_member_text(rows[j]) for j in g.members if j != i)
            lines.setdefault(i, []).append(f"<b>{label}:</b> {others}")
            tags.setdefault(i, []).append(f"{g.kind}::{g.key}")
    for i, row in enumerate(rows):
        if to_field and i in lines:
            row["related"] = "<br>".join(lines[i])
        if to_tags and i in tags:
            row["_tags"] = list(dict.fromkeys(list(row.get("_tags", [])) + tags[i]))
    return used

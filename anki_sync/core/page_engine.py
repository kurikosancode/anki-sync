"""Whole-page sync: runs each section of a page through its own profile, one after another.

Sections are run in priority order (a lower number wins). A word that appears in several sections is
kept only in the highest-priority one, so a deliberately studied word is never replaced by (or skipped
because of) its simpler entry in another section.
"""

import re
from dataclasses import dataclass, field

from .engine import SyncEngine, SyncResult
from .options import build_options
from .pipeline import rows_from_text


_KANJI_RE = re.compile(r"[一-鿿々]")


@dataclass
class PagePlanItem:
    title: str
    text: str
    profile: str
    settings: dict = field(default_factory=dict)
    priority: int = 0   # 0 = highest; ties keep the order on the page


def head_word(row: dict, mode: str = "word") -> str:
    """The word a row is about, for spotting the same word in two sections.
    mode="word": exact word match (default)
    mode="kanji": match by kanji characters only"""
    base = (row.get("term") or row.get("word") or "").split("/")[0].strip()
    if mode == "kanji":
        return "".join(_KANJI_RE.findall(base))
    return base


def find_overlaps(sections: list[tuple[str, list[dict]]], kanji_mode: str = "skip") -> list[list[tuple[dict, str]]]:
    """sections: [(title, rows)] in priority order. For each one, the rows that a higher-priority
    section already has, as [(row, title of the section that keeps the word)].
    Comparison rows ('A vs. B') never count, and repeats inside one section are left to the engine.

    kanji_mode:
      "skip"    - current behavior: skip if exact word exists in higher section
      "allow"   - allow same kanji across sections; only skip exact same word
      "override"- lower section replaces higher section's entry (reverse priority)"""
    if kanji_mode == "override":
        # Reverse the sections so lower priority runs first (and thus wins)
        sections = list(reversed(sections))

    owner: dict[str, str] = {}
    kanji_owner: dict[str, str] = {}
    result: list[list[tuple[dict, str]]] = []

    for title, rows in sections:
        dropped: list[tuple[dict, str]] = []
        for row in rows:
            if row.get("_kind") == "comparison":
                continue
            word = head_word(row, "word")
            kanji = head_word(row, "kanji")
            if not word:
                continue

            if kanji_mode == "allow" and kanji:
                # Check kanji overlap first
                if kanji in kanji_owner and kanji_owner[kanji] != title:
                    dropped.append((row, kanji_owner[kanji]))
                else:
                    kanji_owner.setdefault(kanji, title)
            elif word in owner and owner[word] != title:
                # Standard exact word match
                dropped.append((row, owner[word]))
            else:
                owner.setdefault(word, title)
        result.append(dropped)

    if kanji_mode == "override":
        result.reverse()
    return result


def run_page_sync(client, plan: list[PagePlanItem], dry_run: bool, tag_context: dict, emit, should_stop,
                  disabled_groups=frozenset()) -> SyncResult:
    """emit(kind, *args) gets "log" and "row_status" events."""
    total = SyncResult()

    # Get kanji coexistence mode from the first plan item's settings (shared across page)
    kanji_mode = plan[0].settings.get("kanji_coexist_mode", "skip") if plan else "skip"

    def forward(kind, *args):
        if kind == "log":
            emit(kind, *args)
        elif kind == "row_status":
            emit(kind, *args)

    # 1. read every section (in priority order)
    prepared = []
    for item in sorted(plan, key=lambda p: p.priority):
        try:
            opts = build_options(item.settings, dry_run, {**tag_context, "profile": item.profile})
            _fmt, rows, bad = rows_from_text(item.text, item.settings, item.title, disabled_groups)
        except Exception as exc:
            total.errors += 1
            emit("log", f"[ERROR] Section '{item.title}': {exc}")
            continue
        prepared.append((item, opts, rows, bad))

    # 2. a word that is in several sections stays only in the highest-priority one
    overlaps = find_overlaps([(item.title, rows) for item, _o, rows, _b in prepared], kanji_mode)
    for (item, _opts, rows, _bad), dropped in zip(prepared, overlaps):
        if not dropped:
            continue
        drop_ids = {id(r) for r, _owner in dropped}
        rows[:] = [r for r in rows if id(r) not in drop_ids]
        for i, r in enumerate(rows):
            r["_ridx"] = i
        for row, owner_title in dropped:
            total.skipped += 1
            emit("log", f"[SKIP]   {row.get('word', '')} in '{item.title}' "
                        f"(also in '{owner_title}', which has priority)")
            total.rows.append({"idx": len(total.rows) + 1, "word": row.get("word", ""), "kind": "skip",
                               "text": f"skip: also in '{owner_title}'", "section": item.title})
            emit("row_status", -1, "skip", f"skip: also in '{owner_title}'",
                 row.get("term") or row.get("word") or "")

    # 3. run the sections
    for item, opts, rows, bad in prepared:
        if should_stop():
            total.stopped = True
            break
        emit("log", f"--- Section '{item.title}' -> profile '{item.profile}' ({len(rows)} row(s)) ---")
        for pattern in bad:
            emit("log", f"[INFO] Ignored invalid clean-up pattern: {pattern}")
        if not rows:
            continue
        res = SyncEngine(client, opts, forward, should_stop).run(rows)
        offset = len(total.rows)
        total.moved += res.moved
        total.created += res.created
        total.skipped += res.skipped
        total.errors += res.errors
        total.updated += res.updated
        total.moved_hist += res.moved_hist
        total.created_hist += res.created_hist
        total.updated_hist += res.updated_hist
        total.tagged_hist += res.tagged_hist
        total.log.append(f"--- Section '{item.title}' -> profile '{item.profile}' ---")
        total.log += res.log
        for r in res.rows:
            total.rows.append({**r, "idx": offset + r["idx"], "section": item.title})
        if res.stopped:
            total.stopped = True
            break
    return total

"""Settings + text -> rows ready for the engine (used by whole-page sync, and tested without Tkinter)."""

from .cleanup import apply_cleanup, apply_contrast_mode
from .constants import DEFAULT_CONFIG
from .grouping import apply_groups, find_groups
from .kana import apply_reading_mode
from .parsing import parse_input_rows


def rows_from_text(text: str, settings: dict, section_title: str = "",
                   disabled_groups: set[str] | frozenset = frozenset()) -> tuple[str, list[dict], list[str]]:
    """-> (detected format, rows, invalid clean-up patterns)."""
    s = {**DEFAULT_CONFIG, **settings}
    fmt, rows = parse_input_rows(text, s["format_mode"])
    rows = apply_contrast_mode(rows, s["contrast_mode"])
    bad = apply_cleanup(rows, s["cleanup_patterns"]) if s["cleanup_enabled"] else []
    apply_reading_mode(rows, s["reading_mode"])
    if s["grouping_enabled"]:
        groups = find_groups(rows, bool(s["group_same_kanji"]), bool(s["group_same_sound"]),
                             int(s["group_max_size"] or 6), str(s["group_skip_kanji"] or ""))
        apply_groups(rows, groups, set(disabled_groups), bool(s["group_to_tags"]), bool(s["group_to_field"]))
    for i, row in enumerate(rows):
        row["_ridx"] = i
        if section_title:
            row.setdefault("section", section_title)
    return fmt, rows, bad

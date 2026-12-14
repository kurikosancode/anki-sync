"""Builds SyncOptions from a settings dictionary (the window's settings, or a saved profile)."""

from .constants import DEFAULT_CONFIG
from .engine import SyncOptions
from .matching import parse_tags_input
from .note_types import flag_templates


def merge_profile_settings(main: dict, profile: dict) -> dict:
    """Settings for one section of a whole-page sync.

    The profile supplies the section-specific values (note type, target deck, field
    mapping...), but the Action (Add only / Match & move) follows the main window, so
    ticking Add only there also applies to every section of the page.
    """
    merged = {**main, **profile}
    if main.get("sync_mode"):
        merged["sync_mode"] = main["sync_mode"]
    return merged


def build_options(settings: dict, dry_run: bool = False, tag_context: dict | None = None) -> SyncOptions:
    s = {**DEFAULT_CONFIG, **settings}
    try:
        max_moves = max(0, int(s.get("max_moves") or 0))
    except (TypeError, ValueError):
        max_moves = 0
    note_type = (s.get("note_type") or "Basic").strip() or "Basic"
    templates = {k: v.strip() for k, v in (s.get("field_mapping") or {}).items() if isinstance(v, str) and v.strip()}
    templates.update(flag_templates(note_type, {
        "add_reverse": bool(s.get("add_reverse")),
        "add_reading_card": bool(s.get("add_reading_card")),
    }))
    overwrite = [x.strip() for x in str(s.get("update_overwrite_fields") or "").split(",") if x.strip()]
    return SyncOptions(
        dry_run=dry_run,
        sync_mode=s["sync_mode"],
        source_deck=(s.get("source_deck") or "").strip(),
        target_deck=(s.get("target_deck") or "").strip() or "Learned",
        note_type=note_type,
        lookup_column=(s.get("lookup_column") or "").strip() or "Japanese",
        search_field=(s.get("search_field") or "").strip(),
        match_mode=s.get("match_mode") or "exact",
        max_moves=max_moves,
        kana_fallback=bool(s.get("kana_fallback")),
        skip_target_dups=bool(s.get("skip_target_duplicates")),
        skip_row_dups=bool(s.get("skip_duplicate_rows")),
        furigana_mode=s.get("furigana_mode") or "keep",
        new_tags=parse_tags_input(s.get("new_card_tags") or ""),
        moved_tags=parse_tags_input(s.get("moved_card_tags") or ""),
        field_templates=templates,
        elsewhere_action=s.get("elsewhere_action") or "auto",
        update_mode=s.get("update_mode") or "fill_empty",
        update_overwrite_fields=overwrite,
        tag_context=dict(tag_context or {}),
    )

"""The sync logic itself, free of Tkinter so it can be tested with a fake Anki.

SyncMixin.run_sync (sync_engine.py) gathers the settings from the window, then hands
them to SyncEngine.run() on a background thread.
"""

from dataclasses import dataclass, field
from typing import Callable

from .kana import clean_reading_kana
from .matching import note_matches_term, strip_html_and_spaces
from .parsing import get_row_lookup_value
from .tags import expand_tags
from .templating import format_field_value

KANA_LOOKUP_COLUMNS = {"japanese", "word", "expression", "term"}


@dataclass
class SyncOptions:
    dry_run: bool = False
    sync_mode: str = "match_and_move"      # "match_and_move" or "add_only"
    source_deck: str = ""
    target_deck: str = "Learned"
    note_type: str = "Basic"
    lookup_column: str = "Japanese"
    search_field: str = ""
    match_mode: str = "exact"              # "exact" or "includes"
    max_moves: int = 0                     # 0 = unlimited
    kana_fallback: bool = True
    skip_target_dups: bool = True
    skip_row_dups: bool = True
    furigana_mode: str = "keep"
    new_tags: list[str] = field(default_factory=list)
    moved_tags: list[str] = field(default_factory=list)
    field_templates: dict[str, str] = field(default_factory=dict)
    # word already exists, but not in the source deck:
    #   "auto" = move it (Match & Move) / skip it (Add Only), "skip", or "create" (make a duplicate anyway)
    elsewhere_action: str = "auto"
    # matched notes: "off", "fill_empty" (only blank fields) or "overwrite" (fields in update_overwrite_fields)
    update_mode: str = "fill_empty"
    update_overwrite_fields: list[str] = field(default_factory=list)
    tag_context: dict[str, str] = field(default_factory=dict)  # {date}, {month}, {year}, {profile}


@dataclass
class SyncResult:
    moved: int = 0
    created: int = 0
    skipped: int = 0
    errors: int = 0
    stopped: bool = False
    moved_hist: list[dict] = field(default_factory=list)   # {"cardId", "previousDeck"}
    created_hist: list[int] = field(default_factory=list)  # note ids
    updated: int = 0
    updated_hist: list[dict] = field(default_factory=list)  # {"noteId", "oldFields"}
    tagged_hist: list[dict] = field(default_factory=list)   # {"noteId", "tags"} (only tags that were added)
    rows: list[dict] = field(default_factory=list)          # {"idx", "word", "kind", "text"} one per row
    log: list[str] = field(default_factory=list)


class SyncEngine:
    """Processes parsed rows one by one.

    emit(kind, *args): receives ("log", text) and ("row_status", row_index, kind, text, row_label).
    should_stop(): returns True when the user pressed Stop.
    """

    def __init__(self, client, options: SyncOptions, emit: Callable, should_stop: Callable[[], bool]):
        self.client = client
        self.opts = options
        self.emit = emit
        self.should_stop = should_stop
        self._notes: dict[int, dict] = {}   # note info seen while matching
        self._rows_log: list[dict] = []
        self._log_lines: list[str] = []

    # ---------------------------------------------------------------- helpers
    def _status(self, row: dict, kind: str, text: str):
        ridx = row.get("_ridx", -1)
        label = row.get("term") or row.get("word") or ""
        self._rows_log.append({"idx": ridx + 1, "word": row.get("word", ""), "kind": kind, "text": text,
                               "section": row.get("section", "")})
        self.emit("row_status", ridx, kind, text, label)

    def _log(self, text: str):
        self._log_lines.append(text)
        self.emit("log", text)

    def lookup_term(self, row: dict) -> str:
        return get_row_lookup_value(row, self.opts.lookup_column).split("/")[0].strip()

    def find_matches(self, term: str, deck_name: str, match_mode: str | None = None) -> list[int]:
        """Note ids in deck_name (or any deck if blank) whose fields match term."""
        if not term:
            return []
        o = self.opts
        mode = match_mode or o.match_mode
        parts = []
        if deck_name:
            parts.append(f'deck:"{deck_name}"')
        parts.append(f'{o.search_field}:"{term}"' if o.search_field else f'"{term}"')
        candidates = self.client.call("findNotes", query=" ".join(parts)) or []
        if not candidates:
            return []
        infos = self.client.call("notesInfo", notes=candidates) or []
        matched = []
        for n in infos:
            if isinstance(n, dict) and note_matches_term(n, term, o.search_field, mode):
                self._notes[n["noteId"]] = n
                matched.append(n["noteId"])
        return matched

    def _find_with_fallback(self, row: dict, term: str, deck: str, match_mode: str | None = None) -> tuple[list[int], bool]:
        """Match in a deck (any deck if blank), falling back to the kana reading."""
        o = self.opts
        note_ids = self.find_matches(term, deck, match_mode)
        if note_ids:
            return note_ids, False
        if o.kana_fallback and o.lookup_column.lower() in KANA_LOOKUP_COLUMNS:
            kana_term = clean_reading_kana(row.get("reading", ""))
            if kana_term and kana_term != term:
                note_ids = self.find_matches(kana_term, deck, match_mode)
                return note_ids, bool(note_ids)
        return [], False

    def find_existing(self, row: dict, term: str, match_mode: str | None = None) -> tuple[list[int], bool]:
        """Match in the source deck (Match & Move only). -> (note ids, used_fallback)"""
        if self.opts.sync_mode == "add_only":
            return [], False
        return self._find_with_fallback(row, term, self.opts.source_deck, match_mode)

    def find_anywhere(self, row: dict, term: str, match_mode: str | None = None) -> tuple[list[int], bool]:
        """Match in every deck."""
        return self._find_with_fallback(row, term, "", match_mode)

    def deck_names_of(self, note_ids: list[int]) -> list[str]:
        cards = self.client.call("findCards", query="nid:" + ",".join(str(n) for n in note_ids)) or []
        infos = self.client.call("cardsInfo", cards=cards) if cards else []
        names = [ci.get("deckName", "") for ci in infos or [] if isinstance(ci, dict)]
        return list(dict.fromkeys(n for n in names if n))

    def _note_field(self, info: dict, name: str):
        f = (info.get("fields") or {}).get(name)
        if f is None:
            return None
        return f.get("value", "") if isinstance(f, dict) else str(f)

    def update_fields(self, row: dict, note_ids: list[int], res: SyncResult) -> list[str]:
        """Fill blank fields (or overwrite chosen ones) on matched notes. -> names of fields changed."""
        o = self.opts
        if o.update_mode == "off":
            return []
        wanted = {n: format_field_value(t, row, o.furigana_mode) for n, t in o.field_templates.items()}
        overwrite = {n.strip().lower() for n in o.update_overwrite_fields if n.strip()}
        changed_names: list[str] = []
        for nid in note_ids:
            info = self._notes.get(nid)
            if not info:
                continue
            changes: dict[str, str] = {}
            old_values: dict[str, str] = {}
            for name, new in wanted.items():
                old = self._note_field(info, name)
                if old is None or not strip_html_and_spaces(new):
                    continue  # field doesn't exist on this note type, or nothing to write
                if o.update_mode == "overwrite" and name.lower() in overwrite:
                    if old != new:
                        changes[name], old_values[name] = new, old
                elif not strip_html_and_spaces(old):
                    changes[name], old_values[name] = new, old
            if not changes:
                continue
            if not o.dry_run:
                self.client.call("updateNoteFields", note={"id": nid, "fields": changes})
                res.updated_hist.append({"noteId": nid, "oldFields": old_values})
                for name, value in changes.items():
                    info["fields"][name] = {**(info["fields"].get(name) or {}), "value": value}
            res.updated += 1
            changed_names += [n for n in changes if n not in changed_names]
        return changed_names

    # ---------------------------------------------------------------- actions
    def move_existing(self, row: dict, note_ids: list[int], used_fallback: bool, pos: str, res: SyncResult,
                      origin: str = ""):
        o = self.opts
        matched_total = len(note_ids)
        selected = note_ids[:o.max_moves] if o.max_moves > 0 else note_ids
        moved_tags = expand_tags(o.moved_tags, row, o.tag_context)
        card_ids = self.client.call("findCards", query="nid:" + ",".join(str(n) for n in selected)) or []
        if not o.dry_run:
            if card_ids:
                for ci in self.client.call("cardsInfo", cards=card_ids) or []:
                    if isinstance(ci, dict) and "cardId" in ci:
                        res.moved_hist.append({"cardId": ci["cardId"], "previousDeck": ci.get("deckName", "")})
                self.client.call("changeDeck", cards=card_ids, deck=o.target_deck)
            if moved_tags:
                newly_added: dict[int, list[str]] = {}
                for nid in selected:  # work out which tags are really new *before* adding them
                    have = {t.lower() for t in self._notes.get(nid, {}).get("tags", [])}
                    added = [t for t in moved_tags if t.lower() not in have]
                    if added:
                        newly_added[nid] = added
                self.client.call("addTags", notes=selected, tags=" ".join(moved_tags))
                for nid, added in newly_added.items():
                    res.tagged_hist.append({"noteId": nid, "tags": added})
                    if nid in self._notes:
                        self._notes[nid]["tags"] = list(self._notes[nid].get("tags", [])) + added
        updated_names = self.update_fields(row, selected, res)
        res.moved += 1
        text = f"{'would move' if o.dry_run else 'moved'} {len(card_ids)} card(s)"
        if updated_names:
            text += f", {'would update' if o.dry_run else 'updated'} {', '.join(updated_names)}"
        self._status(row, "move", text)
        tag_info = f" + tags {moved_tags}" if moved_tags else ""
        fb_info = " [kana fallback]" if used_fallback else ""
        upd_info = f" [{'would update' if o.dry_run else 'updated'}: {', '.join(updated_names)}]" if updated_names else ""
        cap_info = (
            f" (capped from {matched_total} matched note(s) to {len(selected)} due to max_moves={o.max_moves})"
            if o.max_moves > 0 and matched_total > o.max_moves else ""
        )
        self._log(f"{pos} [MOVE]   {row['word']} -> {len(card_ids)} card(s) to '{o.target_deck}'{tag_info}{fb_info}{origin}{upd_info}{cap_info}")

    def create_note(self, row: dict, pos: str, res: SyncResult):
        o = self.opts
        fields = {name: format_field_value(tmpl, row, o.furigana_mode) for name, tmpl in o.field_templates.items()}
        tags = list(dict.fromkeys(expand_tags(o.new_tags, row, o.tag_context) + list(row.get("_tags", []))))
        if not o.dry_run:
            payload = {"deckName": o.target_deck, "modelName": o.note_type, "fields": fields, "tags": tags}
            if o.elsewhere_action == "create":
                # the user asked to override duplicate protection, so let Anki accept it
                payload["options"] = {"allowDuplicate": True}
            try:
                created_id = self.client.call("addNote", note=payload)
                if created_id is not None:
                    res.created_hist.append(created_id)
            except Exception as exc:
                err_msg = str(exc).lower()
                if "duplicate" in err_msg or "already exists" in err_msg or "not unique" in err_msg:
                    res.skipped += 1
                    self._status(row, "skip", "skip: duplicate in Anki")
                    self._log(f"{pos} [SKIP]   {row['word']} (Anki duplicate detection: {exc})")
                    return
                raise
        res.created += 1
        self._status(row, "create", "would create" if o.dry_run else "created")
        tag_info = f" + tags {tags}" if tags else ""
        self._log(f"{pos} [CREATE] {row['word']} ({o.note_type}) in '{o.target_deck}'{tag_info}")

    # ---------------------------------------------------------------- one row / all rows
    def process_row(self, row: dict, term: str, pos: str, res: SyncResult):
        o = self.opts
        note_ids, used_fallback = self.find_existing(row, term)
        if note_ids:
            self.move_existing(row, note_ids, used_fallback, pos, res)
            return

        # Check target deck for duplicates (always in add_only; in match_and_move only if skip_target_dups)
        # Try exact match first, then fall back to substring (includes) match for robustness
        check_target = term and (o.sync_mode == "add_only" or o.skip_target_dups)
        if check_target:
            target_matches = self.find_matches(term, o.target_deck)
            if not target_matches and o.match_mode == "exact":
                # Fallback: try substring match in case field contains more than just the term
                target_matches = self.find_matches(term, o.target_deck, match_mode="includes")
            if target_matches:
                res.skipped += 1
                self._log(f"{pos} [SKIP]   {row['word']} (already in '{o.target_deck}')")
                self._status(row, "skip", "skip: already in target")
                return

        # Check other decks - original logic: skip if elsewhere_action != "create"
        # In add_only mode, if elsewhere_action="create", we don't check elsewhere (create duplicate)
        check_elsewhere = o.elsewhere_action != "create" and term and (o.sync_mode == "add_only" or o.source_deck)
        if check_elsewhere:
            found, fb = self.find_anywhere(row, term)
            if not found and o.match_mode == "exact":
                # Fallback: try substring match
                found, fb = self.find_anywhere(row, term, match_mode="includes")
            if found:
                action = o.elsewhere_action
                if action == "auto":
                    action = "skip" if o.sync_mode == "add_only" else "move"
                if action == "move" and o.sync_mode != "add_only":
                    self.move_existing(row, found, fb, pos, res, origin=" [found in another deck]")
                    return
                decks = ", ".join(f"'{d}'" for d in self.deck_names_of(found)) or "another deck"
                res.skipped += 1
                self._log(f"{pos} [SKIP]   {row['word']} (already exists in {decks})")
                self._status(row, "skip", f"skip: exists in {decks.replace(chr(39), '')}")
                return

        self.create_note(row, pos, res)

    def run(self, rows: list[dict]) -> SyncResult:
        o = self.opts
        res = SyncResult()
        seen: set[str] = set()
        total = len(rows)
        if not o.dry_run:
            self.client.call("createDeck", deck=o.target_deck)

        for idx, row in enumerate(rows, start=1):
            if self.should_stop():
                self._log(f"[STOPPED] Cancelled at item {idx}/{total}.")
                res.stopped = True
                break
            pos = f"[{idx}/{total}]"
            term = self.lookup_term(row)
            key = f"{o.lookup_column.lower()}::{term}"
            if o.skip_row_dups and term and key in seen:
                res.skipped += 1
                self._log(f"{pos} [SKIP]   {row['word']} (duplicate row in input)")
                self._status(row, "skip", "skip: duplicate row")
                continue
            if term:
                seen.add(key)
            try:
                self.process_row(row, term, pos, res)
            except Exception as exc:
                res.errors += 1
                self._status(row, "error", "error")
                self._log(f"{pos} [ERROR]  {row['word']} -> {exc}")
        res.rows = self._rows_log
        res.log = self._log_lines
        return res

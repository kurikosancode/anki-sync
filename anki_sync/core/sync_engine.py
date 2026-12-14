"""Talks to Anki: metadata refresh, dry run / sync worker thread, rollback."""

import threading
from datetime import date
from tkinter import messagebox

from .constants import HISTORY_FILE
from .constants import HISTORY_FILE
from .engine import SyncEngine, SyncOptions
from .history import append_record, make_record, record_has_changes, record_time
from .options import build_options


class SyncMixin:
    def request_stop_sync(self):
        if self.is_busy:
            self.cancel_event.set()
            self.status_label.config(text="Anki: Stopping after this item…", foreground="#111111")
            self.log_message("[INFO] Stop requested — finishing current item...")

    def refresh_anki_metadata(self):
        if self.is_busy:
            return
        self._set_busy(True, "Anki: Refreshing…")

        def worker():
            try:
                deck_names = sorted(self.client.call("deckNames") or [])
                model_names = sorted(self.client.call("modelNames") or [])
                self.ui_queue.put(("metadata_loaded", deck_names, model_names))
            except Exception as exc:
                self.ui_queue.put(("metadata_failed", str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def _collect_sync_options(self, dry_run: bool) -> SyncOptions:
        """Read the current window settings into a plain options object."""
        return build_options(self._collect_current_settings_dict(), dry_run, self._tag_context())

    def _tag_context(self) -> dict[str, str]:
        today = date.today()
        return {"date": today.isoformat(), "month": today.strftime("%Y-%m"), "year": str(today.year),
                "profile": (self.sync_profile_var.get() or "").strip()}

    def _rows_for_sync(self) -> tuple[str, list[dict], list[str]]:
        """Parse the editor -> (format, enabled rows with row indexes, invalid clean-up patterns)."""
        resolved_fmt, rows = self._parse_current_input()
        bad_patterns = self._post_process_rows(rows)
        for i, r in enumerate(rows):
            r["_ridx"] = i
        if self.parsed_rows_cache and len(self.parsed_rows_cache) == len(rows):
            for i, r in enumerate(rows):
                r["_enabled"] = bool(self.parsed_rows_cache[i].get("_enabled", True))
        return resolved_fmt, [r for r in rows if r.get("_enabled", True)], bad_patterns

    def run_sync(self, dry_run: bool = False):
        if self.is_busy:
            return
        self._refresh_rows_now()
        self.save_config_to_disk(show_toast=False)
        resolved_fmt, active_rows, bad_patterns = self._rows_for_sync()
        if not active_rows:
            messagebox.showwarning("No Rows Found", "No enabled items could be found.")
            return

        opts = self._collect_sync_options(dry_run)
        if not dry_run and self.models and opts.note_type not in self.models:
            messagebox.showwarning(
                "Note type not found",
                f"The note type '{opts.note_type}' doesn't exist in Anki yet.\n\n"
                "Create it from Settings > Note types, or pick another note type, then try again.")
            return
        mode_label = "DRY RUN (No changes made)" if dry_run else "LIVE SYNC"
        self.cancel_event.clear()
        self._set_busy(True, f"Anki: {'Dry running…' if dry_run else 'Syncing…'}")
        self.ui_queue.put(("clear_log",))
        self.ui_queue.put(("row_status_clear",))
        self.ui_queue.put(
            ("log", f"=== {mode_label} [{resolved_fmt} / {opts.sync_mode}] | Source: '{opts.source_deck or 'ALL DECKS'}' -> Target: '{opts.target_deck}' ===")
        )
        for bad in bad_patterns:
            self.ui_queue.put(("log", f"[INFO] Ignored invalid clean-up pattern: {bad}"))

        def worker():
            try:
                engine = SyncEngine(
                    self.client, opts, lambda *event: self.ui_queue.put(event), self.cancel_event.is_set
                )
                res = engine.run(active_rows)
                record = make_record(opts, res, self.sync_profile_var.get().strip())
                self.last_run = {
                    "title": f"Anki Sync — {'dry run' if dry_run else 'sync'} — {record_time(record)} — "
                             f"{record['profile'] or 'no profile'}",
                    "record": record,
                }
                if not dry_run and record_has_changes(record):
                    append_record(HISTORY_FILE, record)
                updated_note = f", {res.updated} note(s) updated" if res.updated else ""
                self.ui_queue.put(
                    ("log", f"=== Done ({mode_label}): {res.moved} matched/moved, {res.created} created, {res.skipped} skipped, {res.errors} error(s){updated_note} ===")
                )
                self.ui_queue.put(
                    ("sync_finished", dry_run, len(active_rows), res.moved, res.created, res.errors, opts.target_deck)
                )
            except Exception as exc:
                self.ui_queue.put(("sync_fatal", str(exc)))

        threading.Thread(target=worker, daemon=True).start()

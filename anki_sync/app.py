"""Main application class: setup, styles, config, and the UI-update queue."""

import json
import os
import queue
import threading
import tkinter as tk
from tkinter import messagebox
from tkinter import ttk

from .core.anki_client import AnkiConnectClient
from .core.cleanup import apply_cleanup, apply_contrast_mode
from .core.constants import BUILTIN_PROFILES, CONFIG_FILE, DEFAULT_CLEANUP_PATTERNS, DEFAULT_CONFIG, HEIGHT, ICON_PATH, NAME, WIDTH
from .core.kana import apply_reading_mode
from .core.parsing import parse_input_rows
from .ui.main_window import MainWindowMixin
from .ui.settings_window import SettingsWindowMixin
from .ui.profiles import ProfilesMixin
from .ui.note_types_card import NoteTypesMixin
from .core.grouping import apply_groups, find_groups
from .ui.grouping_window import GroupingMixin
from .ui.help_window import HelpMixin
from .ui.history_window import HistoryMixin
from .ui.page_window import PageSyncMixin
from .ui.preview_window import PreviewMixin
from .core.sync_engine import SyncMixin


class AnkiNotionSyncApp(MainWindowMixin, SettingsWindowMixin, NoteTypesMixin, GroupingMixin, PreviewMixin,
                        PageSyncMixin, HelpMixin, HistoryMixin, ProfilesMixin, SyncMixin):
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title(NAME)
        self.root.geometry(f"{WIDTH}x{HEIGHT}")
        self.root.minsize(1000, 680)

        self.client = AnkiConnectClient()
        self.config_data = self.load_config()

        self.profiles: dict[str, dict] = self.config_data.get("_profiles", {}) or {}
        # Seed built-in profiles once; a profile you delete or rename won't come back.
        self._builtin_seeded: list[str] = list(self.config_data.get("_builtin_seeded", []) or [])
        for _name, _prof in BUILTIN_PROFILES.items():
            if _name not in self._builtin_seeded:
                self.profiles.setdefault(_name, json.loads(json.dumps(_prof)))
                self._builtin_seeded.append(_name)
        for _name, _prof in BUILTIN_PROFILES.items():  # add newer keys to already-seeded profiles
            if _name in self.profiles and "reading_mode" not in self.profiles[_name]:
                self.profiles[_name]["reading_mode"] = _prof.get("reading_mode", "keep")
        self.parsed_rows_cache: list[dict] = []
        self.row_check_vars: list[tk.BooleanVar] = []
        self.cancel_event = threading.Event()
        self.decks: list[str] = []
        self.models: list[str] = []
        self.model_fields: list[str] = []
        self.field_entries: dict[str, tk.StringVar] = {}
        self._active_field_entry = None
        self._row_refresh_job = None
        self.row_checks: list[ttk.Checkbutton] = []
        self.row_labels: list[str] = []
        self.row_visible: list[bool] = []
        self.settings_win = None
        self.history_win = None
        self.preview_win = None
        self._preview_idx = 0
        self._preview_job = None
        self._preview_sig = None
        self._preview_data = None
        self._model_cache: dict[str, tuple] = {}
        self._model_fetching: set[str] = set()
        self._row_statuses: dict[int, str] = {}
        self.page_win = None
        self._page_rules_tree = None
        self._page_tree = None
        self.page_rules: list[dict] = []
        self.page_plan: list[dict] = []
        self.groups_win = None
        self.group_off: set[str] = set()
        self.help_win = None
        self._help_index = 0
        self._history_tree = None
        self._history_detail = None
        self.last_run = None  # {"title", "record"} of the last dry run / sync, for Save report
        self.lookup_values: list[str] = ["Japanese", "Term", "Reading", "Meaning", "Notes", "Column 1", "Column 2", "Column 3", "Column 4"]
        # widgets that only exist while the Settings window is open
        self.profile_combo = None
        self.profile_tree = None
        self.profile_name_entry = None
        self.note_type_combo = None
        self.lookup_column_combo = None
        self.search_field_combo = None
        self.mapping_container = None
        self.placeholder_chips_frame = None
        self.detected_cols_label = None

        self.ui_queue: queue.Queue = queue.Queue()
        self.is_busy: bool = False
        self.action_buttons: list[ttk.Widget] = []

        self._init_vars()
        self.setup_styles()
        self.build_ui()
        self.apply_config_to_ui()
        self._select_initial_profile()
        self.apply_window_icon()
        self.root.after(50, self._process_ui_queue)
        self.root.after(150, self.refresh_anki_metadata)

    def _init_vars(self):
        """Create every Tk variable up front so the Settings window can open/close freely."""
        self.sync_profile_var = tk.StringVar()
        self.profile_name_var = tk.StringVar()
        self.format_mode_var = tk.StringVar(value="auto")
        self.sync_mode_var = tk.StringVar(value="match_and_move")
        self.source_deck_var = tk.StringVar()
        self.target_deck_var = tk.StringVar()
        self.new_tags_var = tk.StringVar()
        self.moved_tags_var = tk.StringVar()
        self.note_type_var = tk.StringVar()
        self.lookup_column_var = tk.StringVar(value="Japanese")
        self.search_field_var = tk.StringVar()
        self.match_mode_var = tk.StringVar(value="exact")
        self.max_moves_var = tk.StringVar(value="0")
        self.kana_fallback_var = tk.BooleanVar(value=True)
        self.skip_target_dups_var = tk.BooleanVar(value=True)
        self.skip_row_dups_var = tk.BooleanVar(value=True)
        self.furigana_mode_var = tk.StringVar(value="keep")
        self.reading_mode_var = tk.StringVar(value="keep")
        self.cleanup_enabled_var = tk.BooleanVar(value=True)
        self.cleanup_patterns_var = tk.StringVar(value="\n".join(DEFAULT_CLEANUP_PATTERNS))
        self.contrast_mode_var = tk.StringVar(value="both")
        self.elsewhere_action_var = tk.StringVar(value="auto")
        self.preset_var = tk.StringVar(value="Japanese Vocab")
        self.row_filter_var = tk.StringVar()
        self.row_count_var = tk.StringVar()
        self.grouping_enabled_var = tk.BooleanVar(value=False)
        self.group_same_kanji_var = tk.BooleanVar(value=True)
        self.group_same_sound_var = tk.BooleanVar(value=True)
        self.group_to_tags_var = tk.BooleanVar(value=True)
        self.group_to_field_var = tk.BooleanVar(value=True)
        self.group_max_var = tk.StringVar(value="6")
        self.group_skip_var = tk.StringVar(value="人日大小中上下")
        self.include_tts_var = tk.BooleanVar(value=True)
        self.add_reverse_var = tk.BooleanVar(value=False)
        self.add_reading_card_var = tk.BooleanVar(value=False)
        self.update_mode_var = tk.StringVar(value="fill_empty")
        self.update_overwrite_var = tk.StringVar()

    @staticmethod
    def _alive(widget) -> bool:
        try:
            return widget is not None and bool(widget.winfo_exists())
        except tk.TclError:
            return False

    def _set_values(self, attr: str, values: list[str]):
        widget = getattr(self, attr, None)
        if self._alive(widget):
            try:
                widget["values"] = values
            except tk.TclError:
                pass

    def setup_styles(self):
        style = ttk.Style(self.root)
        for theme in ("clam", "default"):
            if theme in style.theme_names():
                style.theme_use(theme)
                break

        bg, surface, border = "#f5f5f5", "#ffffff", "#dddddd"
        text, muted, active = "#111111", "#6b6b6b", "#ebebeb"
        base = ("Segoe UI", 10)
        self._colors = {"bg": bg, "surface": surface, "border": border, "text": text, "muted": muted}

        self.root.configure(bg=bg)
        style.configure(".", background=bg, foreground=text, bordercolor=border,
                        lightcolor=surface, darkcolor=border, font=base)
        style.configure("TFrame", background=bg)
        style.configure("TLabel", background=bg, foreground=text)
        style.configure("TSeparator", background=border)

        # white "card" surfaces
        style.configure("Card.TFrame", background=surface)
        style.configure("Card.TLabel", background=surface, foreground=text)
        style.configure("CardHeading.TLabel", background=surface, foreground=text, font=("Segoe UI", 11, "bold"))
        style.configure("Field.TLabel", background=surface, foreground=muted, font=("Segoe UI", 9))
        style.configure("Muted.TLabel", background=surface, foreground=muted, font=("Segoe UI", 9))
        style.configure("Status.TLabel", background=bg, foreground=text, font=("Segoe UI", 10, "bold"))
        style.configure("Card.TRadiobutton", background=surface, foreground=text)
        style.configure("Card.TCheckbutton", background=surface, foreground=text)
        style.map("Card.TRadiobutton", background=[("active", surface)])
        style.map("Card.TCheckbutton", background=[("active", surface)])
        for _kind, _color in (("Move", "#1b6e3c"), ("Create", "#1f5fa8"), ("Skip", "#8a8a8a"), ("Error", "#b3261e")):
            style.configure(f"{_kind}.TCheckbutton", background=surface, foreground=_color)
            style.map(f"{_kind}.TCheckbutton", background=[("active", surface)])

        style.configure("TButton", background=surface, foreground=text, bordercolor=border, padding=(12, 6))
        style.map("TButton", background=[("active", active), ("pressed", "#dcdcdc"), ("disabled", "#f0f0f0")],
                  foreground=[("disabled", "#aaaaaa")])
        style.configure("Small.TButton", padding=(8, 4))
        style.configure("Chip.TButton", padding=(8, 2), font=("Segoe UI", 9))
        style.configure("Accent.TButton", background="#111111", foreground="#ffffff",
                        bordercolor="#111111", padding=(16, 6), font=("Segoe UI", 10, "bold"))
        style.map("Accent.TButton", background=[("active", "#333333"), ("pressed", "#000000"), ("disabled", "#bdbdbd")],
                  foreground=[("disabled", "#ffffff")])
        style.configure("TEntry", fieldbackground=surface, foreground=text, bordercolor=border, padding=4)
        style.configure("TCombobox", fieldbackground=surface, foreground=text, bordercolor=border, padding=4)

    def _set_busy(self, busy: bool, status_text: str | None = None):
        self.is_busy = busy
        state = tk.DISABLED if busy else tk.NORMAL
        for btn in self.action_buttons:
            try:
                btn.configure(state=state)
            except Exception:
                pass
        try:
            self.stop_btn.configure(state=tk.NORMAL if busy else tk.DISABLED)
        except Exception:
            pass
        if status_text:
            self.status_label.config(text=status_text, foreground="#111111")

    def _process_ui_queue(self):
        try:
            while True:
                task = self.ui_queue.get_nowait()
                kind = task[0]
                if kind == "log":
                    self.log_message(task[1])
                elif kind == "clear_log":
                    self.log_text.delete("1.0", tk.END)
                elif kind == "row_status":
                    self._set_row_status(*task[1:])
                elif kind == "row_status_clear":
                    self._clear_row_statuses()
                elif kind == "metadata_loaded":
                    deck_names, model_names = task[1], task[2]
                    self.decks = deck_names
                    self.models = model_names
                    self._set_values("source_deck_combo", [""] + deck_names)
                    self._set_values("target_deck_combo", deck_names)
                    self._set_values("note_type_combo", model_names)
                    self._set_busy(
                        False,
                        f"Anki: Connected · {len(deck_names)} decks, {len(model_names)} note types",
                    )
                    self.reload_field_mapping_rows(quiet=True)
                elif kind == "metadata_failed":
                    exc_msg = task[1]
                    self._set_busy(False, "Anki: Not connected — is Anki open?")
                    self.log_message(f"[INFO] {exc_msg}")
                elif kind == "fields_loaded":
                    selected_model, fields, quiet = task[1], task[2], task[3]
                    self.model_fields = fields
                    self._set_values("search_field_combo", [""] + fields)
                    current_map = {
                        k: v.get().strip() for k, v in self.field_entries.items()
                    } or self.config_data.get("field_mapping", {})
                    defaults = {
                        "Front": "{japanese}",
                        "Expression": "{japanese}",
                        "Word": "{japanese}",
                        "Back": "{reading}<br>{meaning}<br><i>{notes}</i>",
                        "Reading": "{reading}",
                        "Meaning": "{meaning}",
                        "Notes": "{notes}",
                    }
                    merged = {}
                    for f in fields:
                        if f in current_map and current_map[f]:
                            merged[f] = current_map[f]
                        elif f in defaults:
                            merged[f] = defaults[f]
                        else:
                            merged[f] = ""
                    self.render_field_mapping_inputs(fields, merged)
                    if not quiet:
                        self.log_message(f"Loaded {len(fields)} fields for note type '{selected_model}'.")
                elif kind == "fields_failed":
                    exc_msg, quiet = task[1], task[2]
                    if not quiet:
                        messagebox.showerror("Field Load Error", exc_msg)
                elif kind == "sync_finished":
                    dry_run, total_rows, moved_count, created_count, error_count, target_deck = task[1:]
                    self._set_busy(False)
                    where = f"'{target_deck}'" if target_deck else "their decks"
                    if not dry_run and error_count == 0:
                        messagebox.showinfo(
                            "Sync Complete",
                            f"Processed {total_rows} words:\n• {moved_count} existing matched & moved to {where}\n• {created_count} new cards created in {where}",
                        )
                elif kind == "preview_refresh":
                    self._preview_refresh(force=True)
                elif kind == "history_changed":
                    self._refresh_history_window()
                elif kind == "set_busy":
                    self._set_busy(task[1], task[2] if len(task) > 2 else None)
                elif kind == "info":
                    messagebox.showinfo(task[1], task[2])
                elif kind == "sync_fatal":
                    exc_msg = task[1]
                    self._set_busy(False)
                    messagebox.showerror("Sync Failed", exc_msg)
                    self.log_message(f"[FATAL] {exc_msg}")
        except queue.Empty:
            pass
        finally:
            if self.root.winfo_exists():
                self.root.after(50, self._process_ui_queue)

    def apply_window_icon(self):
        path = ICON_PATH.strip() if ICON_PATH else ""
        if not path or not os.path.exists(path):
            return
        try:
            ext = os.path.splitext(path)[1].lower()
            if ext == ".ico" and os.name == "nt":
                self.root.iconbitmap(path)
            else:
                img = tk.PhotoImage(file=path)
                self._icon_img = img
                self.root.iconphoto(True, img)
        except Exception as exc:
            self.log_message(f"[INFO] Could not apply icon '{path}': {exc}")

    def _collect_current_settings_dict(self) -> dict:
        mapping = {}
        for field_name, entry in self.field_entries.items():
            val = entry.get().strip()
            if val:
                mapping[field_name] = val
        return {
            "format_mode": self.format_mode_var.get(),
            "sync_mode": self.sync_mode_var.get(),
            "source_deck": self.source_deck_var.get().strip(),
            "target_deck": self.target_deck_var.get().strip() or "Learned",
            "note_type": self.note_type_var.get().strip() or "Basic",
            "lookup_column": self.lookup_column_var.get().strip() or "Japanese",
            "search_field": self.search_field_var.get().strip(),
            "match_mode": self.match_mode_var.get(),
            "exact_match": self.match_mode_var.get() == "exact",
            "max_moves": _to_int(self.max_moves_var.get(), 0, minimum=0),
            "kana_fallback": bool(self.kana_fallback_var.get()),
            "skip_target_duplicates": bool(self.skip_target_dups_var.get()),
            "skip_duplicate_rows": bool(self.skip_row_dups_var.get()),
            "furigana_mode": self.furigana_mode_var.get(),
            "reading_mode": self.reading_mode_var.get(),
            "cleanup_enabled": bool(self.cleanup_enabled_var.get()),
            "cleanup_patterns": [p.strip() for p in (self.cleanup_patterns_var.get() or "").splitlines() if p.strip()],
            "contrast_mode": self.contrast_mode_var.get(),
            "elsewhere_action": self.elsewhere_action_var.get(),
            "note_type_preset": self.preset_var.get(),
            "grouping_enabled": bool(self.grouping_enabled_var.get()),
            "group_same_kanji": bool(self.group_same_kanji_var.get()),
            "group_same_sound": bool(self.group_same_sound_var.get()),
            "group_to_tags": bool(self.group_to_tags_var.get()),
            "group_to_field": bool(self.group_to_field_var.get()),
            "group_max_size": _to_int(self.group_max_var.get(), 6, minimum=2),
            "group_skip_kanji": self.group_skip_var.get(),
            "page_rules": [dict(r) for r in self.page_rules],
            "include_tts": bool(self.include_tts_var.get()),
            "add_reverse": bool(self.add_reverse_var.get()),
            "add_reading_card": bool(self.add_reading_card_var.get()),
            "update_mode": self.update_mode_var.get(),
            "update_overwrite_fields": self.update_overwrite_var.get().strip(),
            "new_card_tags": self.new_tags_var.get().strip(),
            "moved_card_tags": self.moved_tags_var.get().strip(),
            "field_mapping": mapping if mapping else DEFAULT_CONFIG["field_mapping"],
        }

    def _parse_current_input(self) -> tuple[str, list[dict]]:
        """Parse the editor text -> (format, rows). The A-vs-B setting is applied here
        because it changes which rows exist."""
        raw = self.markdown_text.get("1.0", tk.END)
        fmt, rows = parse_input_rows(raw, self.format_mode_var.get())
        return fmt, apply_contrast_mode(rows, self.contrast_mode_var.get())

    def _post_process_rows(self, rows: list[dict], with_groups: bool = True) -> list[str]:
        """Clean-up rules, kana-only readings, then related words (if switched on).
        Returns clean-up patterns that were invalid."""
        bad: list[str] = []
        if self.cleanup_enabled_var.get():
            patterns = [p for p in (self.cleanup_patterns_var.get() or "").splitlines() if p.strip()]
            bad = apply_cleanup(rows, patterns)
        apply_reading_mode(rows, self.reading_mode_var.get())
        if with_groups and self.grouping_enabled_var.get():
            same_kanji, same_sound, max_size, skip = self._grouping_values()
            groups = find_groups(rows, same_kanji, same_sound, max_size, skip)
            apply_groups(rows, groups, set(self.group_off), bool(self.group_to_tags_var.get()),
                         bool(self.group_to_field_var.get()))
        return bad

    def load_config(self) -> dict:
        data = json.loads(json.dumps(DEFAULT_CONFIG))
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    saved = json.load(f)
                if isinstance(saved, dict) and "match_mode" not in saved and "exact_match" in saved:
                    saved["match_mode"] = "exact" if saved["exact_match"] else "includes"
                if isinstance(saved, dict):
                    for k, v in saved.items():
                        if k == "field_mapping" and isinstance(v, dict):
                            data["field_mapping"] = {
                                fk: (fv.replace("{word}", "{japanese}") if isinstance(fv, str) else fv)
                                for fk, fv in v.items()
                            }
                        else:
                            data[k] = v
            except Exception:
                pass
        return data

    def save_config_to_disk(self, show_toast: bool = False):
        current = self._collect_current_settings_dict()
        self.config_data = {
            **current,
            "last_markdown": self.markdown_text.get("1.0", tk.END).strip(),
            "_profiles": self.profiles,
            "_builtin_seeded": self._builtin_seeded,
            "last_profile": (self.sync_profile_var.get() or "").strip()
            if (self.sync_profile_var.get() or "").strip() in self.profiles else "",
        }
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(self.config_data, f, ensure_ascii=False, indent=2)
            if show_toast:
                self.log_message(f"Saved settings to {CONFIG_FILE}")
        except Exception as exc:
            messagebox.showerror("Save Error", f"Failed to save settings:\n{exc}")

    def apply_config_to_ui(self, keep_markdown: bool = False):
        self._refresh_profile_combos()
        self.format_mode_var.set(self.config_data.get("format_mode", "auto"))
        self.sync_mode_var.set(self.config_data.get("sync_mode", "match_and_move"))
        self.source_deck_var.set(self.config_data.get("source_deck", ""))
        self.target_deck_var.set(self.config_data.get("target_deck", "Learned"))
        self.note_type_var.set(self.config_data.get("note_type", "Basic"))
        self.lookup_column_var.set(self.config_data.get("lookup_column", "Japanese"))
        self.search_field_var.set(self.config_data.get("search_field", ""))
        saved_mode = self.config_data.get("match_mode")
        if saved_mode not in ("exact", "includes"):
            saved_mode = "exact" if self.config_data.get("exact_match", True) else "includes"
        self.match_mode_var.set(saved_mode)
        self.max_moves_var.set(str(max(0, int(self.config_data.get("max_moves", 0) or 0))))
        self.kana_fallback_var.set(bool(self.config_data.get("kana_fallback", True)))
        self.skip_target_dups_var.set(bool(self.config_data.get("skip_target_duplicates", True)))
        self.skip_row_dups_var.set(bool(self.config_data.get("skip_duplicate_rows", True)))
        self.furigana_mode_var.set(self.config_data.get("furigana_mode", "keep"))
        self.reading_mode_var.set(self.config_data.get("reading_mode", "keep"))
        self.cleanup_enabled_var.set(bool(self.config_data.get("cleanup_enabled", True)))
        self.cleanup_patterns_var.set("\n".join(self.config_data.get("cleanup_patterns", DEFAULT_CLEANUP_PATTERNS)))
        self.contrast_mode_var.set(self.config_data.get("contrast_mode", "both"))
        self.elsewhere_action_var.set(self.config_data.get("elsewhere_action", "auto"))
        self.preset_var.set(self.config_data.get("note_type_preset", "Japanese Vocab"))
        self.grouping_enabled_var.set(bool(self.config_data.get("grouping_enabled", False)))
        self.group_same_kanji_var.set(bool(self.config_data.get("group_same_kanji", True)))
        self.group_same_sound_var.set(bool(self.config_data.get("group_same_sound", True)))
        self.group_to_tags_var.set(bool(self.config_data.get("group_to_tags", True)))
        self.group_to_field_var.set(bool(self.config_data.get("group_to_field", True)))
        self.group_max_var.set(str(self.config_data.get("group_max_size", 6)))
        self.group_skip_var.set(str(self.config_data.get("group_skip_kanji", "人日大小中上下")))
        self.page_rules = [dict(r) for r in (self.config_data.get("page_rules") or []) if isinstance(r, dict)]
        self.include_tts_var.set(bool(self.config_data.get("include_tts", True)))
        self.add_reverse_var.set(bool(self.config_data.get("add_reverse", False)))
        self.add_reading_card_var.set(bool(self.config_data.get("add_reading_card", False)))
        self.update_mode_var.set(self.config_data.get("update_mode", "fill_empty"))
        self.update_overwrite_var.set(self.config_data.get("update_overwrite_fields", ""))
        self.new_tags_var.set(self.config_data.get("new_card_tags", ""))
        self.moved_tags_var.set(self.config_data.get("moved_card_tags", ""))

        if not keep_markdown:
            self.markdown_text.delete("1.0", tk.END)
            self.markdown_text.insert("1.0", self.config_data.get("last_markdown", ""))

        self._update_detected_format_label()
        mapping = self.config_data.get("field_mapping", DEFAULT_CONFIG["field_mapping"])
        self.render_field_mapping_inputs(list(mapping.keys()), mapping)
        self.refresh_detected_placeholders()
        self._schedule_row_refresh()


def _to_int(value, default: int, minimum: int = 0) -> int:
    """int() that never raises: bad text gives the default."""
    try:
        return max(minimum, int(str(value).strip() or default))
    except (TypeError, ValueError):
        return default

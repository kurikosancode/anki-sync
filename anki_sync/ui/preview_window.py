"""Card preview window: shows how the cards of the selected row will look."""

import copy
import json
import os
import tempfile
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import messagebox, ttk

from ..core.note_types import CSS, NOTE_TYPES
from ..core.preview import build_browser_page, cards_for_note, html_to_segments
from ..core.tags import expand_tags
from ..core.templating import format_field_value

_BASIC = [{"Name": "Card 1", "Front": "{{Front}}", "Back": "{{FrontSide}}<hr id=answer>{{Back}}"}]


class PreviewMixin:
    # ------------------------------------------------------------------ window
    def open_preview(self, row_index: int | None = None):
        if self._alive(self.preview_win):
            self.preview_win.deiconify()
            self.preview_win.lift()
            if row_index is not None:
                self._preview_idx = row_index
            self._preview_refresh(force=True)
            return
        self._preview_idx = row_index or 0
        c = self._colors
        win = tk.Toplevel(self.root)
        self.preview_win = win
        win.title("Anki Sync — Card preview")
        win.configure(bg=c["bg"])
        win.geometry("860x720")
        win.minsize(640, 520)
        win.protocol("WM_DELETE_WINDOW", self.close_preview)
        win.bind("<Escape>", lambda _e: self.close_preview())
        win.bind("<Left>", lambda _e: self._preview_step(-1))
        win.bind("<Right>", lambda _e: self._preview_step(1))

        bottom = ttk.Frame(win, padding=(20, 12))
        bottom.pack(side=tk.BOTTOM, fill=tk.X)
        ttk.Separator(win, orient=tk.HORIZONTAL).pack(side=tk.BOTTOM, fill=tk.X)
        self._icon_btn(bottom, "close", "Close", command=self.close_preview).pack(side=tk.RIGHT)
        self._icon_btn(bottom, "browser", "Browser", command=self._preview_open_browser).pack(side=tk.RIGHT, padx=(0, 8))
        self._pv_dest = ttk.Label(bottom, text="", style="Status.TLabel", font=("Segoe UI", 9), wraplength=520,
                                  justify=tk.LEFT)
        self._pv_dest.pack(side=tk.LEFT)

        top = ttk.Frame(win, padding=(20, 14, 20, 6))
        top.pack(fill=tk.X)
        self._icon_btn(top, "left", "", style="TButton", width=3, command=lambda: self._preview_step(-1)).pack(side=tk.LEFT)
        self._icon_btn(top, "right", "", style="TButton", width=3, command=lambda: self._preview_step(1)).pack(side=tk.LEFT, padx=(4, 12))
        self._pv_title = ttk.Label(top, text="", style="Status.TLabel")
        self._pv_title.pack(side=tk.LEFT)
        self._pv_card_var = tk.StringVar()
        self._pv_card_combo = ttk.Combobox(top, textvariable=self._pv_card_var, state="readonly", width=16)
        self._pv_card_combo.pack(side=tk.RIGHT)
        self._pv_card_combo.bind("<<ComboboxSelected>>", lambda _e: self._preview_refresh(force=True))
        ttk.Label(top, text="Card", style="Status.TLabel", font=("Segoe UI", 9)).pack(side=tk.RIGHT, padx=(0, 6))

        body = ttk.Frame(win, padding=(20, 6, 20, 8))
        body.pack(fill=tk.BOTH, expand=True)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(1, weight=3)
        body.rowconfigure(3, weight=3)
        body.rowconfigure(5, weight=2)

        def make_card(row: int, label: str) -> tuple[tk.Text, ttk.Frame]:
            """Create a card-like frame with centered text area."""
            card_frame = ttk.Frame(body, style="Card.TFrame", padding=16)
            card_frame.grid(row=row, column=0, sticky=tk.NSEW, pady=(0, 8))
            card_frame.columnconfigure(0, weight=1)
            card_frame.rowconfigure(1, weight=1)

            ttk.Label(card_frame, text=label, style="Status.TLabel", font=("Segoe UI", 9)).grid(
                row=0, column=0, sticky=tk.W, pady=(0, 4))

            box = tk.Text(card_frame, wrap=tk.WORD, height=5, relief=tk.FLAT, bg=c["surface"], fg=c["text"],
                          padx=20, pady=16, highlightthickness=1, highlightbackground=c["border"],
                          font=("Segoe UI", 11), cursor="arrow")
            box.grid(row=1, column=0, sticky=tk.NSEW)

            # Configure tags for centered content
            for name, font, fg in (("expr", ("Segoe UI", 26, "bold"), None),
                                   ("reading", ("Segoe UI", 15), "#444444"),
                                   ("meaning", ("Segoe UI", 13), None),
                                   ("listen", ("Segoe UI", 40), None),
                                   ("small", ("Segoe UI", 10), "#555555"),
                                   ("bold", ("Segoe UI", 11, "bold"), None),
                                   ("italic", ("Segoe UI", 11, "italic"), None),
                                   ("mono", ("Consolas", 10), None),
                                   ("rule", ("Segoe UI", 8), "#aaaaaa"),
                                   ("center", ("Segoe UI", 11), None)):
                box.tag_configure(name, font=font, justify=tk.CENTER,
                                  **({"foreground": fg} if fg else {}))
            # expr, reading, meaning, listen should be centered
            for tag in ("expr", "reading", "meaning", "listen", "small", "rule"):
                box.tag_configure(tag, justify=tk.CENTER)
            return box, card_frame

        def make_text(row: int, label: str, mono: bool = False) -> tk.Text:
            ttk.Label(body, text=label, style="Status.TLabel", font=("Segoe UI", 9)).grid(
                row=row - 1, column=0, sticky=tk.W, pady=(6, 2))
            box = tk.Text(body, wrap=tk.WORD, height=5, relief=tk.FLAT, bg=c["surface"], fg=c["text"],
                          padx=14, pady=10, highlightthickness=1, highlightbackground=c["border"],
                          font=("Consolas", 9) if mono else ("Segoe UI", 11), cursor="arrow")
            box.grid(row=row, column=0, sticky=tk.NSEW)
            for name, font, fg in (("expr", ("Segoe UI", 26, "bold"), None), ("reading", ("Segoe UI", 15), "#444444"),
                                   ("meaning", ("Segoe UI", 13), None), ("small", ("Segoe UI", 10), "#555555"),
                                   ("bold", ("Segoe UI", 11, "bold"), None), ("italic", ("Segoe UI", 11, "italic"), None),
                                   ("mono", ("Consolas", 10), None), ("rule", ("Segoe UI", 8), "#aaaaaa")):
                box.tag_configure(name, font=font, **({"foreground": fg} if fg else {}))
            return box

        self._pv_front, _ = make_card(1, "Front")
        self._pv_back, _ = make_card(3, "Back")
        self._pv_fields = make_text(5, "Field values", mono=True)
        self._preview_job = None
        self._preview_sig = None
        self._preview_refresh(force=True)
        self._preview_poll()

    def close_preview(self):
        win = self.preview_win
        self.preview_win = None
        if self._preview_job is not None:
            try:
                self.root.after_cancel(self._preview_job)
            except Exception:
                pass
            self._preview_job = None
        if win is not None:
            try:
                win.destroy()
            except tk.TclError:
                pass

    # ------------------------------------------------------------------ data
    def _preview_templates(self, note_type: str):
        defn = NOTE_TYPES.get(note_type)
        if defn:
            return defn.templates(bool(self.include_tts_var.get())), CSS
        cached = self._model_cache.get(note_type)
        if cached:
            return cached
        self._fetch_model_templates(note_type)
        return _BASIC, ""

    def _fetch_model_templates(self, note_type: str):
        if note_type in self._model_fetching:
            return
        self._model_fetching.add(note_type)

        def worker():
            try:
                tpls = self.client.call("modelTemplates", modelName=note_type) or {}
                css = (self.client.call("modelStyling", modelName=note_type) or {}).get("css", "")
                cards = [{"Name": n, "Front": t.get("Front", ""), "Back": t.get("Back", "")} for n, t in tpls.items()]
                if cards:
                    self._model_cache[note_type] = (cards, css)
                    self.ui_queue.put(("preview_refresh",))
            except Exception:
                pass  # Anki not reachable: the plain Front/Back preview stays

        threading.Thread(target=worker, daemon=True).start()

    def _preview_compute(self) -> dict:
        try:
            _fmt, rows = self._parse_current_input()
            rows = copy.deepcopy(rows)
            self._post_process_rows(rows)
        except Exception as exc:
            return {"error": f"Could not read the input: {exc}"}
        if not rows:
            return {"error": "There are no rows yet. Paste some notes into the editor first."}
        self._preview_idx = max(0, min(self._preview_idx, len(rows) - 1))
        row = rows[self._preview_idx]
        opts = self._collect_sync_options(True)
        defn = NOTE_TYPES.get(opts.note_type)
        fields = {name: "" for name in (defn.fields if defn else [])}
        for name, tmpl in opts.field_templates.items():
            fields[name] = format_field_value(tmpl, row, opts.furigana_mode)
        templates, css = self._preview_templates(opts.note_type)
        tags = list(dict.fromkeys(expand_tags(opts.new_tags, row, opts.tag_context) + list(row.get("_tags", []))))
        return {"rows": len(rows), "row": row, "opts": opts, "fields": fields, "css": css, "tags": tags,
                "cards": cards_for_note(templates, fields), "builtin": defn is not None}

    # ------------------------------------------------------------------ drawing
    def _pv_fill(self, box: tk.Text, markup: str):
        box.configure(state=tk.NORMAL)
        box.delete("1.0", tk.END)
        for text, tags in html_to_segments(markup):
            box.insert(tk.END, text, tags)
        box.configure(state=tk.DISABLED)

    def _preview_refresh(self, force: bool = False):
        if not self._alive(self.preview_win):
            return
        data = self._preview_compute()
        self._preview_data = data
        if "error" in data:
            self._pv_title.configure(text="")
            for box in (self._pv_front, self._pv_back, self._pv_fields):
                self._pv_fill(box, "")
            self._pv_fill(self._pv_front, f"<i>{data['error']}</i>")
            self._pv_card_combo["values"] = []
            self._pv_dest.configure(text="")
            return
        row, opts = data["row"], data["opts"]
        label = row.get("term") or row.get("word") or ""
        self._pv_title.configure(text=f"Row {self._preview_idx + 1} of {data['rows']} — {label}")
        names = [c["name"] for c in data["cards"]]
        self._pv_card_combo["values"] = names
        if self._pv_card_var.get() not in names:
            self._pv_card_var.set(names[0] if names else "")
        card = next((c for c in data["cards"] if c["name"] == self._pv_card_var.get()), None)
        if card:
            self._pv_fill(self._pv_front, card["front"])
            self._pv_fill(self._pv_back, card["back"])
        else:
            self._pv_fill(self._pv_front, "<i>No card would be made: the front of every card is empty.</i>")
            self._pv_fill(self._pv_back, "")
        lines = [f"{k}: {v if v.strip() else '(empty)'}" for k, v in data["fields"].items()]
        box = self._pv_fields
        box.configure(state=tk.NORMAL)
        box.delete("1.0", tk.END)
        box.insert(tk.END, "\n".join(lines))
        box.configure(state=tk.DISABLED)
        status = self._row_statuses.get(self._preview_idx)
        dest = (f"Deck: {opts.target_deck}   ·   Note type: {opts.note_type}   ·   Tags: "
                f"{', '.join(data['tags']) or '(none)'}")
        if status:
            dest += f"\nLast run: {status}"
        if not data["builtin"] and opts.note_type not in self._model_cache:
            dest += "\n(Showing a plain Front/Back card; the real template loads from Anki when it can.)"
        self._pv_dest.configure(text=dest)

    def _preview_signature(self):
        try:
            settings = json.dumps(self._collect_current_settings_dict(), sort_keys=True, default=str)
        except Exception:
            settings = ""
        return (self._preview_idx, settings, self.markdown_text.get("1.0", tk.END))

    def _preview_poll(self):
        if not self._alive(self.preview_win):
            return
        sig = self._preview_signature()
        if sig != self._preview_sig:
            self._preview_sig = sig
            self._preview_refresh()
        self._preview_job = self.root.after(1000, self._preview_poll)

    def _preview_step(self, delta: int):
        if not self._alive(self.preview_win):
            return
        self._preview_idx = max(0, self._preview_idx + delta)
        self._preview_refresh(force=True)

    def _preview_open_browser(self):
        data = self._preview_data if hasattr(self, "_preview_data") else None
        if not data or "error" in data or not data["cards"]:
            messagebox.showinfo("Open in browser", "There is no card to show yet.")
            return
        row = data["row"]
        page = build_browser_page(data["cards"], data["css"], row.get("term") or "Card preview")
        fd, path = tempfile.mkstemp(suffix=".html", prefix="anki_sync_preview_")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(page)
        webbrowser.open(Path(path).as_uri())

"""Main window: sidebar, input editor, row list, log, shortcuts."""

import tkinter as tk
from tkinter import filedialog
from tkinter import messagebox
from tkinter import scrolledtext
from tkinter import ttk

from ..core.matching import strip_html_and_spaces
from ..core.rowfilter import row_matches
from ..core.rowstatus import resolve_status_index
from ..core.parsing import detect_input_format, extract_table_headers, get_row_lookup_value


class MainWindowMixin:
    def _card(self, parent, title: str):
        """White bordered panel with a heading. Returns (outer, body, header_row)."""
        c = self._colors
        outer = tk.Frame(parent, bg=c["surface"], highlightbackground=c["border"], highlightthickness=1, bd=0)
        header = ttk.Frame(outer, style="Card.TFrame")
        header.pack(fill=tk.X, padx=16, pady=(12, 6))
        ttk.Label(header, text=title, style="CardHeading.TLabel").pack(side=tk.LEFT)
        body = ttk.Frame(outer, style="Card.TFrame")
        body.pack(fill=tk.BOTH, expand=True, padx=16, pady=(0, 14))
        return outer, body, header

    # --- Tooltip helper ---
    def _add_tooltip(self, widget, text: str):
        """Attach a hover tooltip to a widget."""
        tip = {"win": None, "after_id": None}

        def show(_e=None):
            if tip["win"] or not text:
                return
            tip["after_id"] = widget.after(500, _create)

        def _create():
            tip["after_id"] = None
            x = widget.winfo_rootx() + 20
            y = widget.winfo_rooty() + widget.winfo_height() + 4
            win = tk.Toplevel(widget)
            win.wm_overrideredirect(True)
            win.wm_geometry(f"+{x}+{y}")
            lbl = tk.Label(win, text=text, bg="#333333", fg="#ffffff",
                           font=("Segoe UI", 9), padx=8, pady=4,
                           relief=tk.SOLID, borderwidth=1, wraplength=300)
            lbl.pack()
            tip["win"] = win

        def hide(_e=None):
            if tip["after_id"]:
                widget.after_cancel(tip["after_id"])
                tip["after_id"] = None
            if tip["win"]:
                tip["win"].destroy()
                tip["win"] = None

        widget.bind("<Enter>", show)
        widget.bind("<Leave>", hide)
        widget.bind("<ButtonPress>", hide)

    def _update_profile_combo_tooltip(self):
        """Update tooltip on sync_profile_combo based on current selection."""
        name = (self.sync_profile_var.get() or "").strip()
        if not name:
            return
        meta = self.get_profile_meta(name)
        desc = meta.get("description", "")
        if desc:
            self._add_tooltip(self.sync_profile_combo, desc)

    def _field(self, parent, label: str, row: int, widget_factory, hint: str | None = None, pady_top: int = 0):
        """Label-above-input form row. Returns the created widget."""
        ttk.Label(parent, text=label, style="Field.TLabel").grid(row=row, column=0, sticky=tk.W, pady=(pady_top, 2))
        widget = widget_factory(parent)
        widget.grid(row=row + 1, column=0, sticky=tk.EW)
        if hint:
            ttk.Label(parent, text=hint, style="Muted.TLabel").grid(row=row + 2, column=0, sticky=tk.W, pady=(2, 0))
        parent.columnconfigure(0, weight=1)
        return widget

    # --- Icon button helper ---
    _ICON_MAP = {
        "sync": "🔄", "dry_run": "🔍", "stop": "⏹", "preview": "👁",
        "open": "📂", "clear": "🗑", "refresh": "🔄", "undo": "↩",
        "history": "📜", "page": "📄", "help": "❓", "settings": "⚙",
        "save": "💾", "add": "➕", "remove": "➖", "up": "⬆", "down": "⬇",
        "left": "◀", "right": "▶", "browser": "🌐", "load": "📥", "copy": "📋",
        "scan": "🔎", "toggle": "☑", "apply": "✓", "cancel": "✕", "close": "✕",
    }

    def _icon_btn(self, parent, icon_key: str, text: str = "", style: str = "TButton", **kwargs) -> ttk.Button:
        """Create a button with an icon (Unicode emoji) + optional text."""
        icon = self._ICON_MAP.get(icon_key, "")
        label = f"{icon} {text}".strip() if text else icon
        btn = ttk.Button(parent, text=label, style=style, **kwargs)
        # Add tooltip with text if icon-only
        if not text and icon_key in self._ICON_MAP:
            self._add_tooltip(btn, text or icon_key.replace("_", " ").title())
        return btn

    def _update_detected_format_label(self):
        raw = self.markdown_text.get("1.0", tk.END)
        mode = self.format_mode_var.get()
        detected = detect_input_format(raw)
        if mode == "auto":
            self.detected_format_label.config(text=f"Detected: {detected}")
        else:
            self.detected_format_label.config(text=f"Manual: {mode}")

    def build_ui(self):
        top_bar = ttk.Frame(self.root, padding=(20, 12))
        top_bar.pack(fill=tk.X)

        self.status_label = ttk.Label(top_bar, text="Anki: Connecting…", style="Status.TLabel")
        self.status_label.pack(side=tk.LEFT)

        self._icon_btn(top_bar, "help", "Help", command=self.open_help).pack(side=tk.RIGHT)
        self._icon_btn(top_bar, "settings", "Settings", command=self.open_settings).pack(side=tk.RIGHT, padx=(0, 8))
        self._icon_btn(top_bar, "save", "Save", command=lambda: self.save_config_to_disk(show_toast=True)).pack(side=tk.RIGHT, padx=(0, 8))
        rollback_btn = self._icon_btn(top_bar, "undo", "Undo", command=self.rollback_last_sync)
        rollback_btn.pack(side=tk.RIGHT, padx=(0, 8))
        self.action_buttons.append(rollback_btn)
        self._icon_btn(top_bar, "history", "History", command=self.open_history).pack(side=tk.RIGHT, padx=(0, 8))
        page_btn = self._icon_btn(top_bar, "page", "Sync Page", command=self.open_page_sync)
        page_btn.pack(side=tk.RIGHT, padx=(0, 8))
        refresh_btn = self._icon_btn(top_bar, "refresh", "Refresh", command=self.refresh_anki_metadata)
        refresh_btn.pack(side=tk.RIGHT, padx=(0, 8))
        self.action_buttons.append(refresh_btn)

        ttk.Separator(self.root, orient=tk.HORIZONTAL).pack(fill=tk.X)

        self.sync_tab = ttk.Frame(self.root, padding=(20, 16, 20, 20))
        self.sync_tab.pack(fill=tk.BOTH, expand=True)
        self.build_sync_tab()

    def build_sync_tab(self):
        self.sync_tab.columnconfigure(0, weight=0)
        self.sync_tab.columnconfigure(1, weight=1)
        self.sync_tab.rowconfigure(0, weight=1)

        # ---------- left sidebar: setup ----------
        sidebar = ttk.Frame(self.sync_tab, width=320)
        sidebar.grid(row=0, column=0, sticky=tk.NS, padx=(0, 16))
        sidebar.grid_propagate(True)

        # Profile
        card, body, _ = self._card(sidebar, "Profile")
        card.pack(fill=tk.X, pady=(0, 12))
        self.sync_profile_combo = ttk.Combobox(body, textvariable=self.sync_profile_var, width=30)
        self.sync_profile_combo.pack(fill=tk.X)
        self.sync_profile_combo.bind("<<ComboboxSelected>>", self._on_sync_profile_selected)
        btns = ttk.Frame(body, style="Card.TFrame")
        btns.pack(fill=tk.X, pady=(8, 0))
        for i, (icon_key, label, cmd) in enumerate((
            ("save", "Save", lambda: self.save_profile(from_sync_tab=True)),
            ("add", "Update", lambda: self.edit_selected_profile(from_sync_tab=True)),
            ("settings", "Rename", lambda: self.rename_selected_profile(from_sync_tab=True)),
            ("remove", "Delete", lambda: self.delete_selected_profile(from_sync_tab=True)),
        )):
            self._icon_btn(btns, icon_key, label, style="Small.TButton", command=cmd).grid(
                row=0, column=i, sticky=tk.EW, padx=(0 if i == 0 else 4, 0))
            btns.columnconfigure(i, weight=1, uniform="pbtn")

        # Format + action
        card, body, _ = self._card(sidebar, "Format & action")
        card.pack(fill=tk.X, pady=(0, 12))
        ttk.Label(body, text="Format", style="Field.TLabel").pack(anchor=tk.W, pady=(0, 2))
        fmt_row = ttk.Frame(body, style="Card.TFrame")
        fmt_row.pack(fill=tk.X)
        format_combo = ttk.Combobox(fmt_row, textvariable=self.format_mode_var,
                                    values=["auto", "numbered", "bullets", "table"], width=12, state="readonly")
        format_combo.pack(side=tk.LEFT)
        format_combo.bind("<<ComboboxSelected>>", lambda _e: self._update_detected_format_label())
        self.detected_format_label = ttk.Label(fmt_row, text="Detected: —", style="Muted.TLabel")
        self.detected_format_label.pack(side=tk.LEFT, padx=(10, 0))

        ttk.Label(body, text="Action", style="Field.TLabel").pack(anchor=tk.W, pady=(14, 4))
        ttk.Radiobutton(body, text="Match & move", variable=self.sync_mode_var,
                        value="match_and_move", style="Card.TRadiobutton").pack(anchor=tk.W, pady=2)
        ttk.Radiobutton(body, text="Add only (skip matching)", variable=self.sync_mode_var,
                        value="add_only", style="Card.TRadiobutton").pack(anchor=tk.W, pady=2)

        # Decks & tags
        card, body, _ = self._card(sidebar, "Decks & tags")
        card.pack(fill=tk.X)
        self.source_deck_combo = self._field(
            body, "Source deck", 0,
            lambda p: ttk.Combobox(p, textvariable=self.source_deck_var),
            hint="Blank = search all decks")
        self.target_deck_combo = self._field(
            body, "Target deck", 3,
            lambda p: ttk.Combobox(p, textvariable=self.target_deck_var), pady_top=12)
        self._field(body, "New card tags", 5,
                    lambda p: ttk.Entry(p, textvariable=self.new_tags_var), pady_top=12)
        self._field(body, "Moved card tags", 7,
                    lambda p: ttk.Entry(p, textvariable=self.moved_tags_var),
                    hint="Tokens: {date} {month} {year} {profile} {section}", pady_top=12)

        # ---------- right: input / rows / log ----------
        right = ttk.Frame(self.sync_tab)
        right.grid(row=0, column=1, sticky=tk.NSEW)
        right.columnconfigure(0, weight=1)
        right.rowconfigure(0, weight=3, minsize=240)
        right.rowconfigure(1, weight=2, minsize=200)
        right.rowconfigure(2, weight=2, minsize=150)

        # Input card
        input_wrap = ttk.Frame(right, padding=(0, 0, 0, 10))
        input_wrap.grid(row=0, column=0, sticky=tk.NSEW)
        card, body, header = self._card(input_wrap, "Notes")
        card.pack(fill=tk.BOTH, expand=True)

        sync_btn = self._icon_btn(header, "sync", "Sync", style="Accent.TButton",
                                  command=lambda: self.run_sync(dry_run=False))
        sync_btn.pack(side=tk.RIGHT)
        self.stop_btn = self._icon_btn(header, "stop", "Stop", command=self.request_stop_sync, state=tk.DISABLED)
        self.stop_btn.pack(side=tk.RIGHT, padx=(0, 8))
        dry_btn = self._icon_btn(header, "dry_run", "Dry Run", command=lambda: self.run_sync(dry_run=True))
        dry_btn.pack(side=tk.RIGHT, padx=(0, 8))
        preview_btn = self._icon_btn(header, "preview", "Preview", command=self.preview_parsed_rows)
        preview_btn.pack(side=tk.RIGHT, padx=(0, 8))
        self.action_buttons.extend([preview_btn, dry_btn, sync_btn])

        tools = ttk.Frame(body, style="Card.TFrame")
        tools.pack(fill=tk.X, pady=(0, 8))
        self._icon_btn(tools, "open", "Open", style="Small.TButton", command=self.load_markdown_file).pack(side=tk.LEFT)
        self._icon_btn(tools, "clear", "Clear", style="Small.TButton", command=self._clear_input).pack(side=tk.LEFT, padx=(8, 0))
        self._icon_btn(tools, "preview", "Card", style="Small.TButton", command=self.open_preview).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Label(tools, text="Ctrl+Enter dry run   ·   Ctrl+Shift+Enter sync",
                  style="Muted.TLabel").pack(side=tk.RIGHT)

        c = self._colors
        self.markdown_text = scrolledtext.ScrolledText(
            body, wrap=tk.NONE, font=("Consolas", 10), height=8, bg=c["surface"], fg=c["text"],
            insertbackground=c["text"], relief=tk.FLAT, borderwidth=0, padx=8, pady=6,
            highlightthickness=1, highlightbackground=c["border"], highlightcolor="#999999")
        self.markdown_text.pack(fill=tk.BOTH, expand=True)

        # Row selection card
        rows_wrap = ttk.Frame(right, padding=(0, 0, 0, 10))
        rows_wrap.grid(row=1, column=0, sticky=tk.NSEW)
        card, body, header = self._card(rows_wrap, "Rows")
        card.pack(fill=tk.BOTH, expand=True)
        self.rows_select_frame = card
        ttk.Label(header, text="Uncheck to skip", style="Muted.TLabel").pack(side=tk.LEFT, padx=(10, 0))
        self._icon_btn(header, "toggle", "Select None", style="Small.TButton",
                       command=lambda: self._set_all_rows_enabled(False)).pack(side=tk.RIGHT)
        self._icon_btn(header, "toggle", "Select All", style="Small.TButton",
                       command=lambda: self._set_all_rows_enabled(True)).pack(side=tk.RIGHT, padx=(0, 8))
        search = ttk.Entry(header, textvariable=self.row_filter_var, width=18)
        search.pack(side=tk.RIGHT, padx=(0, 12))
        search.bind("<KeyRelease>", lambda _e: self._apply_row_filter())
        ttk.Label(header, textvariable=self.row_count_var, style="Muted.TLabel").pack(side=tk.RIGHT, padx=(0, 6))
        ttk.Label(header, text="Search", style="Muted.TLabel").pack(side=tk.RIGHT, padx=(0, 6))

        grid_wrap = ttk.Frame(body, style="Card.TFrame")
        grid_wrap.pack(fill=tk.BOTH, expand=True)
        self.rows_canvas = tk.Canvas(grid_wrap, height=80, bg=c["surface"], highlightthickness=1,
                                     highlightbackground=c["border"], bd=0)
        v_scroll = ttk.Scrollbar(grid_wrap, orient=tk.VERTICAL, command=self.rows_canvas.yview)
        self.rows_canvas.configure(yscrollcommand=v_scroll.set)
        self.rows_inner = ttk.Frame(self.rows_canvas, style="Card.TFrame", padding=(6, 4))
        self.rows_canvas_window = self.rows_canvas.create_window((0, 0), window=self.rows_inner, anchor="nw")

        self.rows_inner.bind("<Configure>",
                             lambda _e: self.rows_canvas.configure(scrollregion=self.rows_canvas.bbox("all")))
        self.rows_canvas.bind("<Configure>",
                              lambda e: self.rows_canvas.itemconfigure(self.rows_canvas_window, width=e.width))
        self._bind_mousewheel(self.rows_canvas)

        self.rows_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        v_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        # Log card
        log_wrap = ttk.Frame(right)
        log_wrap.grid(row=2, column=0, sticky=tk.NSEW)
        card, body, header = self._card(log_wrap, "Log")
        card.pack(fill=tk.BOTH, expand=True)
        self._icon_btn(header, "save", "Report", style="Small.TButton", command=self.save_report).pack(side=tk.RIGHT)
        self.log_text = scrolledtext.ScrolledText(
            body, wrap=tk.WORD, font=("Consolas", 9), height=8, state=tk.NORMAL, bg=c["surface"], fg=c["text"],
            insertbackground=c["text"], relief=tk.FLAT, borderwidth=0, padx=8, pady=6,
            highlightthickness=1, highlightbackground=c["border"], highlightcolor="#999999")
        self.log_text.pack(fill=tk.BOTH, expand=True)

        self.markdown_text.bind("<KeyRelease>", self._schedule_row_refresh)
        self.markdown_text.bind("<<Paste>>", self._schedule_row_refresh)
        self.markdown_text.bind("<<Cut>>", self._schedule_row_refresh)
        self._bind_shortcuts()

    def _bind_shortcuts(self):
        for w in (self.root, self.markdown_text):
            w.bind("<Control-Return>", self._shortcut_dry_run)
            w.bind("<Control-KP_Enter>", self._shortcut_dry_run)
            w.bind("<Control-Shift-Return>", self._shortcut_sync)
            w.bind("<F1>", lambda _e: (self.open_help(), "break")[1])

    def _shortcut_dry_run(self, _event=None):
        if not self.is_busy:
            self.run_sync(dry_run=True)
        return "break"

    def _shortcut_sync(self, _event=None):
        if not self.is_busy and messagebox.askyesno("Sync to Anki", "Run a live sync now?\n(Use Dry Run first if you're unsure.)"):
            self.run_sync(dry_run=False)
        return "break"

    def _clear_input(self):
        self.markdown_text.delete("1.0", tk.END)
        self._refresh_rows_now()

    def _schedule_row_refresh(self, _event=None):
        if self._row_refresh_job is not None:
            try:
                self.root.after_cancel(self._row_refresh_job)
            except Exception:
                pass
        self._row_refresh_job = self.root.after(600, self._refresh_rows_now)

    def _refresh_rows_now(self):
        """Re-parse the editor and rebuild the Row Selection list (no log output)."""
        if self._row_refresh_job is not None:
            try:
                self.root.after_cancel(self._row_refresh_job)
            except Exception:
                pass
            self._row_refresh_job = None
        if self.is_busy or not self._alive(getattr(self, "rows_inner", None)):
            return
        try:
            raw = self.markdown_text.get("1.0", tk.END)
            headers = extract_table_headers(raw)
            dynamic_vals = list(dict.fromkeys(
                ["Japanese", "Term", "Reading", "Meaning", "Notes"] + headers + [f"Column {i+1}" for i in range(len(headers))]))
            self.lookup_values = dynamic_vals
            self._set_values("lookup_column_combo", dynamic_vals)
            _fmt, rows = self._parse_current_input()
            self._update_detected_format_label()
            self._render_row_checks(rows, self.lookup_column_var.get().strip() or "Japanese")
            self.refresh_detected_placeholders(rows)
        except Exception as exc:
            self.log_message(f"[INFO] Could not refresh row list: {exc}")

    def _render_row_checks(self, rows: list[dict], lookup_col: str):
        prev = {lbl: bool(r.get("_enabled", True))
                for lbl, r in zip(self.row_labels, self.parsed_rows_cache)}
        for w in self.rows_inner.winfo_children():
            w.destroy()
        self.row_check_vars.clear()
        self.row_checks = []
        self.row_labels = []
        self.parsed_rows_cache = rows
        self.rows_inner.columnconfigure(0, weight=1, uniform="rowcol")
        self.rows_inner.columnconfigure(1, weight=1, uniform="rowcol")
        for i, r in enumerate(rows):
            label_text = r.get("term") or r.get("word") or get_row_lookup_value(r, lookup_col)
            r["_ridx"] = i
            r["_enabled"] = prev.get(label_text, bool(r.get("_enabled", True)))
            v = tk.BooleanVar(value=r["_enabled"])
            self.row_check_vars.append(v)
            self.row_labels.append(label_text)
            cb = ttk.Checkbutton(
                self.rows_inner,
                text=f"{i+1}. {label_text}",
                variable=v,
                style="Card.TCheckbutton",
                command=lambda idx_i=i, var_v=v: self.parsed_rows_cache[idx_i].update({"_enabled": bool(var_v.get())}),
            )
            cb.grid(row=i // 2, column=i % 2, sticky=tk.W, padx=(4, 18), pady=2)
            cb.bind("<Double-Button-1>", lambda _e, idx_i=i: self.open_preview(idx_i))
            self.row_checks.append(cb)
        self._row_statuses = {}
        self._apply_row_filter()

    def _set_row_status(self, idx: int, kind: str, text: str, label: str | None = None):
        target = resolve_status_index(idx, label or "", self.row_labels, set(self._row_statuses))
        if target is None:
            return
        self._row_statuses[target] = text
        if 0 <= target < len(self.row_checks) and self._alive(self.row_checks[target]):
            self.row_checks[target].configure(
                text=f"{target+1}. {self.row_labels[target]}   →  {text}",
                style=f"{kind.title()}.TCheckbutton")

    def _clear_row_statuses(self):
        self._row_statuses = {}
        for i, cb in enumerate(self.row_checks):
            if self._alive(cb):
                cb.configure(text=f"{i+1}. {self.row_labels[i]}", style="Card.TCheckbutton")

    def _bind_mousewheel(self, canvas: tk.Canvas):
        """Scroll a canvas with the wheel only while the pointer is over it."""
        def _on_wheel(event):
            if getattr(event, "delta", 0):
                canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
            elif event.num == 4:
                canvas.yview_scroll(-1, "units")
            elif event.num == 5:
                canvas.yview_scroll(1, "units")

        def _enter(_e):
            canvas.bind_all("<MouseWheel>", _on_wheel)
            canvas.bind_all("<Button-4>", _on_wheel)
            canvas.bind_all("<Button-5>", _on_wheel)

        def _leave(_e):
            canvas.unbind_all("<MouseWheel>")
            canvas.unbind_all("<Button-4>")
            canvas.unbind_all("<Button-5>")

        canvas.bind("<Enter>", _enter)
        canvas.bind("<Leave>", _leave)

    def load_markdown_file(self):
        path = filedialog.askopenfilename(
            title="Open notes file",
            filetypes=[("Markdown / Text files", "*.md *.txt"), ("All files", "*.*")],
        )
        if not path:
            return
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
        self.markdown_text.delete("1.0", tk.END)
        self.markdown_text.insert("1.0", content)
        self._update_detected_format_label()
        self.log_message(f"Loaded file: {path}")

    def log_message(self, msg: str):
        self.log_text.insert(tk.END, msg + "\n")
        self.log_text.see(tk.END)

    def _set_all_rows_enabled(self, enabled: bool):
        """Tick or untick the rows that are currently shown (all rows when the search box is empty)."""
        for idx, var in enumerate(self.row_check_vars):
            if idx < len(self.row_visible) and not self.row_visible[idx]:
                continue
            var.set(enabled)
            if idx < len(self.parsed_rows_cache):
                self.parsed_rows_cache[idx]["_enabled"] = enabled

    def _apply_row_filter(self):
        """Show only the rows that match the search box, laid out without gaps."""
        query = self.row_filter_var.get()
        shown: list[int] = []
        self.row_visible = []
        for i, cb in enumerate(self.row_checks):
            ok = i < len(self.parsed_rows_cache) and row_matches(self.parsed_rows_cache[i], query)
            self.row_visible.append(ok)
            if ok:
                shown.append(i)
            elif self._alive(cb):
                cb.grid_remove()
        for pos, i in enumerate(shown):
            if self._alive(self.row_checks[i]):
                self.row_checks[i].grid(row=pos // 2, column=pos % 2, sticky=tk.W, padx=(4, 18), pady=2)
        self.row_count_var.set(f"{len(shown)} of {len(self.row_checks)}" if query.strip() else "")
        self.rows_inner.update_idletasks()
        self.rows_canvas.configure(scrollregion=self.rows_canvas.bbox("all"))

    def preview_parsed_rows(self):
        raw = self.markdown_text.get("1.0", tk.END)
        fmt_choice = self.format_mode_var.get()
        headers = extract_table_headers(raw)
        lookup_col = self.lookup_column_var.get().strip() or "Japanese"
        dynamic_vals = list(dict.fromkeys(["Japanese", "Term", "Reading", "Meaning", "Notes"] + headers + [f"Column {i+1}" for i in range(len(headers))]))
        self.lookup_values = dynamic_vals
        self._set_values("lookup_column_combo", dynamic_vals)

        resolved_fmt, rows = self._parse_current_input()
        self._update_detected_format_label()
        self.refresh_detected_placeholders(rows)

        self._render_row_checks(rows, lookup_col)
        bad_patterns = self._post_process_rows(rows)
        self.log_text.delete("1.0", tk.END)
        for bad in bad_patterns:
            self.log_message(f"[INFO] Ignored invalid clean-up pattern: {bad}")
        self.log_message(
            f"Format: {resolved_fmt} (mode={fmt_choice}) | Parsed {len(rows)} item(s) | Action: {self.sync_mode_var.get()}"
        )
        for idx, r in enumerate(rows, start=1):
            if resolved_fmt != "table":
                front_val = r.get("term") or r.get("word") or ""
                back_preview = strip_html_and_spaces(r.get("body") or r.get("summary") or "")
                summary_part = f" — {r['summary']}" if r.get("summary") else ""
                self.log_message(f"  {idx:2d}. [Front: {front_val}{summary_part}] -> Back: {back_preview[:120]}")
            else:
                key_val = get_row_lookup_value(r, lookup_col)
                note_part = f" | Note: {r['notes']}" if r["notes"] else ""
                self.log_message(f"  {idx:2d}. [Lookup: {key_val}]  {r['word']}  [{r['reading']}] -> {r['meaning']}{note_part}")

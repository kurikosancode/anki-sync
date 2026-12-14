"""Settings window: note type, matching options, placeholders, field mapping."""

import threading
import tkinter as tk
from tkinter import ttk

from ..core.constants import NAME
from ..core.parsing import _slug_key, detect_input_format, extract_table_headers
from ..core.templating import extract_available_placeholders


class SettingsWindowMixin:
    def _insert_placeholder_token(self, token: str):
        target = self._active_field_entry
        if not self._alive(target):
            target = None
            if self._alive(self.mapping_container):
                for child in self.mapping_container.winfo_children():
                    if isinstance(child, ttk.Entry):
                        target = child
                        break
        if target is None:
            return
        try:
            pos = target.index(tk.INSERT)
        except Exception:
            pos = len(target.get())
        target.insert(pos, token)
        target.focus_set()

    def refresh_detected_placeholders(self, rows: list[dict[str, str]] | None = None):
        if not self._alive(self.detected_cols_label) or not self._alive(self.placeholder_chips_frame):
            return
        raw = self.markdown_text.get("1.0", tk.END)
        fmt_choice = self.format_mode_var.get()
        resolved_fmt = detect_input_format(raw) if fmt_choice == "auto" else fmt_choice
        headers = extract_table_headers(raw)
        tokens = extract_available_placeholders(raw, fmt_choice, parsed_rows=rows or self.parsed_rows_cache or None)

        if resolved_fmt == "table":
            col_summary = ", ".join(f"{{{_slug_key(h) or h}}}" for h in headers)
            sample_vals = ""
            active_rows = rows if rows else self.parsed_rows_cache
            if active_rows:
                first_cols = active_rows[0].get("_columns") or []
                if first_cols:
                    sample_pairs = []
                    for i, c in enumerate(first_cols):
                        h_name = headers[i] if i < len(headers) else f"col {i+1}"
                        sample_pairs.append(f"{h_name}: {c or '(empty)'}")
                    sample_vals = "  |  Row 1: " + " / ".join(sample_pairs)
            self.detected_cols_label.config(text=f"Columns ({len(headers)}): {col_summary}{sample_vals}")
        else:
            self.detected_cols_label.config(text=f"Block Fields ({len(tokens)} placeholders): {', '.join(tokens)}")

        for w in self.placeholder_chips_frame.winfo_children():
            w.destroy()
        max_cols = 6
        for idx, tok in enumerate(tokens):
            btn = ttk.Button(
                self.placeholder_chips_frame,
                text=tok,
                style="Chip.TButton",
                command=lambda t=tok: self._insert_placeholder_token(t),
            )
            btn.grid(row=idx // max_cols, column=idx % max_cols, sticky=tk.W, padx=(0, 4), pady=2)

    def open_settings(self):
        if self._alive(self.settings_win):
            self.settings_win.deiconify()
            self.settings_win.lift()
            self.settings_win.focus_set()
            return

        win = tk.Toplevel(self.root)
        self.settings_win = win
        win.title(f"{NAME} — Settings")
        win.configure(bg=self._colors["bg"])
        win.geometry("820x760")
        win.minsize(700, 520)
        win.transient(self.root)
        win.protocol("WM_DELETE_WINDOW", self.close_settings)
        win.bind("<Escape>", lambda _e: self.close_settings())

        # bottom bar first so it always stays visible
        bottom = ttk.Frame(win, padding=(20, 12))
        bottom.pack(side=tk.BOTTOM, fill=tk.X)
        ttk.Separator(win, orient=tk.HORIZONTAL).pack(side=tk.BOTTOM, fill=tk.X)
        self._icon_btn(bottom, "save", "Save & Close", style="Accent.TButton",
                       command=self.save_and_close_settings).pack(side=tk.RIGHT)
        self._icon_btn(bottom, "close", "Close", command=self.close_settings).pack(side=tk.RIGHT, padx=(0, 8))

        # scrollable content
        wrap = ttk.Frame(win)
        wrap.pack(fill=tk.BOTH, expand=True)
        canvas = tk.Canvas(wrap, bg=self._colors["bg"], highlightthickness=0, bd=0)
        scroll = ttk.Scrollbar(wrap, orient=tk.VERTICAL, command=canvas.yview)
        canvas.configure(yscrollcommand=scroll.set)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        content = ttk.Frame(canvas, padding=(20, 16, 20, 8))
        window_id = canvas.create_window((0, 0), window=content, anchor="nw")
        content.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(window_id, width=e.width))
        self._bind_mousewheel(canvas)

        self._build_settings_content(content)

        # populate from state
        self._refresh_profile_combos()
        self._set_values("note_type_combo", self.models)
        self._set_values("lookup_column_combo", self.lookup_values)
        self._set_values("search_field_combo", [""] + self.model_fields)
        self.render_field_mapping_inputs(list(self.field_entries.keys()),
                                         {k: v.get() for k, v in self.field_entries.items()})
        self.refresh_detected_placeholders()

    def close_settings(self):
        win = self.settings_win
        self.settings_win = None
        self.profile_combo = None
        self.profile_tree = None
        self.profile_name_entry = None
        self.note_type_combo = None
        self.lookup_column_combo = None
        self.search_field_combo = None
        self.mapping_container = None
        self.placeholder_chips_frame = None
        self.detected_cols_label = None
        self._active_field_entry = None
        self.action_buttons = [b for b in self.action_buttons if self._alive(b)]
        if win is not None:
            try:
                win.unbind_all("<MouseWheel>")
                win.destroy()
            except tk.TclError:
                pass

    def _refresh_profile_tree(self):
        """Rebuild the categorized profile treeview."""
        if not self._alive(getattr(self, "profile_tree", None)):
            return
        tree = self.profile_tree
        tree.delete(*tree.get_children())
        cats = self.get_profile_categories()
        # Sort categories: Japanese first, then others alphabetically
        cat_order = ["Japanese", "Cybersecurity", "General"]
        sorted_cats = sorted(cats.keys(), key=lambda c: cat_order.index(c) if c in cat_order else 999)
        for cat in sorted_cats:
            cat_id = tree.insert("", tk.END, text=cat, open=True, values=("",))
            for name in cats[cat]:
                meta = self.get_profile_meta(name)
                desc = meta.get("description", "")
                fmt = meta.get("format_hint", "")
                display_desc = f"[{fmt}] {desc}" if fmt else desc
                tree.insert(cat_id, tk.END, iid=name, text=name, values=(display_desc,))
        # Select current profile if any
        current = (self.profile_name_var.get() or "").strip()
        if current and tree.exists(current):
            tree.selection_set(current)
            tree.see(current)

    def _on_profile_tree_select(self, _event=None):
        """Update profile_name_var when tree selection changes."""
        if not self._alive(getattr(self, "profile_tree", None)):
            return
        sel = self.profile_tree.selection()
        if sel:
            self.profile_name_var.set(sel[0])

    def save_and_close_settings(self):
        self.save_config_to_disk(show_toast=True)
        self.close_settings()

    def _build_settings_content(self, parent):
        # --- Profiles
        card, body, _ = self._card(parent, "Profiles")
        card.pack(fill=tk.X, pady=(0, 12))

        # Toolbar with Save/Update/Rename/Delete
        toolbar = ttk.Frame(body, style="Card.TFrame")
        toolbar.pack(fill=tk.X, pady=(0, 8))
        self._icon_btn(toolbar, "save", "Save", style="Small.TButton", command=self.save_profile).pack(side=tk.LEFT, padx=(0, 4))
        self._icon_btn(toolbar, "apply", "Update", style="Small.TButton", command=self.edit_selected_profile).pack(side=tk.LEFT, padx=(0, 4))
        self._icon_btn(toolbar, "settings", "Rename", style="Small.TButton", command=self.rename_selected_profile).pack(side=tk.LEFT, padx=(0, 4))
        self._icon_btn(toolbar, "remove", "Delete", style="Small.TButton", command=self.delete_selected_profile).pack(side=tk.LEFT, padx=(0, 4))

        # Categorized profile treeview
        tree_frame = ttk.Frame(body, style="Card.TFrame")
        tree_frame.pack(fill=tk.BOTH, expand=True)
        self.profile_tree = ttk.Treeview(tree_frame, columns=("desc",), show="tree headings", height=6, selectmode="browse")
        self.profile_tree.heading("#0", text="Profile")
        self.profile_tree.heading("desc", text="Description")
        self.profile_tree.column("#0", width=250, anchor=tk.W, stretch=True)
        self.profile_tree.column("desc", width=400, anchor=tk.W, stretch=True)
        vsb = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.profile_tree.yview)
        self.profile_tree.configure(yscrollcommand=vsb.set)
        self.profile_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(4, 0), pady=4)
        vsb.pack(side=tk.RIGHT, fill=tk.Y, pady=4, padx=(0, 4))

        self.profile_tree.bind("<<TreeviewSelect>>", self._on_profile_tree_select)
        self.profile_tree.bind("<Double-1>", lambda _e: self.load_selected_profile())

        ttk.Label(body, text="Double-click or press Enter to load. Type a name and press Save as new to create.",
                  style="Muted.TLabel").pack(anchor=tk.W, pady=(4, 0))

        # Name entry for new profiles
        name_row = ttk.Frame(body, style="Card.TFrame")
        name_row.pack(fill=tk.X, pady=(6, 0))
        ttk.Label(name_row, text="New profile name:", style="Field.TLabel").pack(side=tk.LEFT)
        self.profile_name_entry = ttk.Entry(name_row, textvariable=self.profile_name_var, width=30)
        self.profile_name_entry.pack(side=tk.LEFT, padx=(8, 0))

        # Populate tree
        self._refresh_profile_tree()

        # --- Note type
        card, body, _ = self._card(parent, "New cards")
        card.pack(fill=tk.X, pady=(0, 12))
        ttk.Label(body, text="Note type", style="Field.TLabel").pack(anchor=tk.W, pady=(0, 2))
        row = ttk.Frame(body, style="Card.TFrame")
        row.pack(fill=tk.X)
        self.note_type_combo = ttk.Combobox(row, textvariable=self.note_type_var, width=32)
        self.note_type_combo.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.note_type_combo.bind("<<ComboboxSelected>>", lambda _e: self.reload_field_mapping_rows())
        load_btn = self._icon_btn(row, "load", "Load Fields", style="Small.TButton", command=self.reload_field_mapping_rows)
        load_btn.pack(side=tk.LEFT, padx=(8, 0))
        self.action_buttons.append(load_btn)

        self._build_note_types_card(parent)

        # --- Search behaviour
        card, body, _ = self._card(parent, "Search & matching")
        card.pack(fill=tk.X, pady=(0, 12))
        body.columnconfigure(0, weight=1, uniform="sm")
        body.columnconfigure(1, weight=1, uniform="sm")

        ttk.Label(body, text="Lookup column", style="Field.TLabel").grid(row=0, column=0, sticky=tk.W, pady=(0, 2))
        self.lookup_column_combo = ttk.Combobox(body, textvariable=self.lookup_column_var, width=22)
        self.lookup_column_combo.grid(row=1, column=0, sticky=tk.EW, padx=(0, 10))
        ttk.Label(body, text="Search field (blank = all)", style="Field.TLabel").grid(
            row=0, column=1, sticky=tk.W, pady=(0, 2))
        self.search_field_combo = ttk.Combobox(body, textvariable=self.search_field_var, width=22)
        self.search_field_combo.grid(row=1, column=1, sticky=tk.EW)

        ttk.Label(body, text="Match", style="Field.TLabel").grid(row=2, column=0, sticky=tk.W, pady=(14, 2))
        ops = ttk.Frame(body, style="Card.TFrame")
        ops.grid(row=3, column=0, sticky=tk.W)
        ttk.Radiobutton(ops, text="Exact (==)", variable=self.match_mode_var, value="exact",
                        style="Card.TRadiobutton").pack(side=tk.LEFT, padx=(0, 14))
        ttk.Radiobutton(ops, text="Contains", variable=self.match_mode_var, value="includes",
                        style="Card.TRadiobutton").pack(side=tk.LEFT)

        ttk.Label(body, text="Max moves (0 = no limit)", style="Field.TLabel").grid(
            row=2, column=1, sticky=tk.W, pady=(14, 2))
        ttk.Entry(body, textvariable=self.max_moves_var, width=8).grid(row=3, column=1, sticky=tk.W)

        ttk.Separator(body, orient=tk.HORIZONTAL).grid(row=4, column=0, columnspan=2, sticky=tk.EW, pady=14)

        ttk.Checkbutton(body, text="Fall back to kana if the kanji isn't found", variable=self.kana_fallback_var,
                        style="Card.TCheckbutton").grid(row=5, column=0, columnspan=2, sticky=tk.W, pady=2)
        ttk.Checkbutton(body, text="Skip if already in the target deck", variable=self.skip_target_dups_var,
                        style="Card.TCheckbutton").grid(row=6, column=0, columnspan=2, sticky=tk.W, pady=2)
        ttk.Checkbutton(body, text="Skip duplicate rows in the input", variable=self.skip_row_dups_var,
                        style="Card.TCheckbutton").grid(row=7, column=0, columnspan=2, sticky=tk.W, pady=2)

        ttk.Label(body, text="Furigana", style="Field.TLabel").grid(
            row=8, column=0, sticky=tk.W, pady=(14, 2))
        ttk.Combobox(body, textvariable=self.furigana_mode_var, values=["keep", "bracket", "plain"],
                     width=12, state="readonly").grid(row=9, column=0, sticky=tk.W)
        ttk.Label(body, text="Reading", style="Field.TLabel").grid(
            row=8, column=1, sticky=tk.W, pady=(14, 2))
        ttk.Combobox(body, textvariable=self.reading_mode_var, values=["keep", "kana_only"],
                     width=12, state="readonly").grid(row=9, column=1, sticky=tk.W)
        ttk.Label(body, text="kana_only converts readings like 'いけ (ike)' or 'yatsu' to pure kana.",
                  style="Muted.TLabel").grid(row=10, column=0, columnspan=2, sticky=tk.W, pady=(6, 0))

        # --- Existing notes
        card, body, _ = self._card(parent, "Existing notes")
        card.pack(fill=tk.X, pady=(0, 12))
        body.columnconfigure(0, weight=1, uniform="en")
        body.columnconfigure(1, weight=1, uniform="en")
        ttk.Label(body, text="If the word is in another deck", style="Field.TLabel").grid(
            row=0, column=0, sticky=tk.W, pady=(0, 2))
        ttk.Combobox(body, textvariable=self.elsewhere_action_var, values=["auto", "skip", "create"],
                     width=14, state="readonly").grid(row=1, column=0, sticky=tk.W)
        ttk.Label(body, text="auto = move it (Match & move) or skip it (Add only); skip; create = make a duplicate",
                  style="Muted.TLabel", wraplength=700, justify=tk.LEFT).grid(
            row=2, column=0, columnspan=2, sticky=tk.W, pady=(4, 0))
        ttk.Label(body, text="Update matched notes", style="Field.TLabel").grid(
            row=3, column=0, sticky=tk.W, pady=(14, 2))
        ttk.Combobox(body, textvariable=self.update_mode_var, values=["off", "fill_empty", "overwrite"],
                     width=14, state="readonly").grid(row=4, column=0, sticky=tk.W)
        ttk.Label(body, text="Fields to overwrite (comma-separated)", style="Field.TLabel").grid(
            row=3, column=1, sticky=tk.W, pady=(14, 2))
        ttk.Entry(body, textvariable=self.update_overwrite_var).grid(row=4, column=1, sticky=tk.EW)
        ttk.Label(body, text="fill_empty only fills blank fields. overwrite also replaces the fields listed here. "
                             "Every change can be undone from History.",
                  style="Muted.TLabel", wraplength=700, justify=tk.LEFT).grid(
            row=5, column=0, columnspan=2, sticky=tk.W, pady=(4, 0))

        # --- Clean-up & comparisons
        card, body, _ = self._card(parent, "Clean-up & comparisons")
        card.pack(fill=tk.X, pady=(0, 12))
        ttk.Checkbutton(body, text="Remove notes like (Corrected…) and (Clarified…)",
                        variable=self.cleanup_enabled_var, style="Card.TCheckbutton").pack(anchor=tk.W)
        ttk.Label(body, text="Patterns to remove (one regex per line, ignores case)",
                  style="Field.TLabel").pack(anchor=tk.W, pady=(10, 2))
        patterns_box = tk.Text(body, height=3, wrap=tk.NONE, font=("Consolas", 9), relief=tk.FLAT,
                               highlightthickness=1, highlightbackground=self._colors["border"],
                               highlightcolor="#999999")
        patterns_box.insert("1.0", self.cleanup_patterns_var.get())
        patterns_box.bind("<KeyRelease>",
                          lambda _e: self.cleanup_patterns_var.set(patterns_box.get("1.0", "end-1c")))
        patterns_box.pack(fill=tk.X)

        ttk.Label(body, text="Comparison entries (A vs. B)", style="Field.TLabel").pack(anchor=tk.W, pady=(14, 2))
        ttk.Combobox(body, textvariable=self.contrast_mode_var, values=["both", "words", "comparison"],
                     width=14, state="readonly").pack(anchor=tk.W)
        ttk.Label(body, text="both = a card for each word plus one A vs. B card",
                  style="Muted.TLabel").pack(anchor=tk.W, pady=(6, 0))

        self._build_grouping_card(parent)

        # --- Placeholders
        card, body, header = self._card(parent, "Placeholders")
        card.pack(fill=tk.X, pady=(0, 12))
        ttk.Button(header, text="Detect from input", style="Small.TButton",
                   command=self.refresh_detected_placeholders).pack(side=tk.RIGHT)
        self.detected_cols_label = ttk.Label(body, text="No columns detected yet",
                                             style="Muted.TLabel", wraplength=700, justify=tk.LEFT)
        self.detected_cols_label.pack(anchor=tk.W, fill=tk.X)
        ttk.Label(body, text="Click a chip to insert it into the field you're editing.",
                  style="Muted.TLabel").pack(anchor=tk.W, pady=(6, 6))
        self.placeholder_chips_frame = ttk.Frame(body, style="Card.TFrame")
        self.placeholder_chips_frame.pack(fill=tk.X)

        # --- Field mapping
        card, body, _ = self._card(parent, "Field mapping")
        card.pack(fill=tk.X, pady=(0, 12))
        self.mapping_container = ttk.Frame(body, style="Card.TFrame")
        self.mapping_container.pack(fill=tk.BOTH, expand=True)

    def render_field_mapping_inputs(self, field_names: list[str], existing_mapping: dict[str, str]):
        """Update the mapping variables, and redraw the entries if the Settings window is open."""
        if not field_names:
            field_names = ["Front", "Back"]

        old = self.field_entries
        new_entries: dict[str, tk.StringVar] = {}
        for fname in field_names:
            var = old.get(fname) or tk.StringVar()
            var.set(existing_mapping.get(fname, ""))
            new_entries[fname] = var
        self.field_entries = new_entries

        self._active_field_entry = None
        if not self._alive(self.mapping_container):
            return
        for widget in self.mapping_container.winfo_children():
            widget.destroy()
        for idx, fname in enumerate(field_names):
            ttk.Label(self.mapping_container, text=fname, style="Field.TLabel").grid(
                row=idx * 2, column=0, sticky=tk.W, pady=(0 if idx == 0 else 10, 2))
            entry = ttk.Entry(self.mapping_container, textvariable=self.field_entries[fname])
            entry.grid(row=idx * 2 + 1, column=0, sticky=tk.EW)
            entry.bind("<FocusIn>", lambda _e, ent=entry: setattr(self, "_active_field_entry", ent))
            if self._active_field_entry is None:
                self._active_field_entry = entry
        self.mapping_container.columnconfigure(0, weight=1)

    def reload_field_mapping_rows(self, quiet: bool = False):
        selected_model = self.note_type_var.get().strip()
        if not selected_model:
            return

        def worker():
            try:
                fields = self.client.call("modelFieldNames", modelName=selected_model) or []
                self.ui_queue.put(("fields_loaded", selected_model, fields, quiet))
            except Exception as exc:
                self.ui_queue.put(("fields_failed", str(exc), quiet))

        threading.Thread(target=worker, daemon=True).start()

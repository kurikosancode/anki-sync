"""Whole-page sync window: rules, the sections found in the editor, and running them."""

import threading
import tkinter as tk
from tkinter import messagebox, ttk

from ..core.constants import DEFAULT_CONFIG, HISTORY_FILE
from ..core.engine import SyncOptions
from ..core.history import append_record, make_record, record_has_changes, record_time
from ..core.page_engine import PagePlanItem, find_overlaps, run_page_sync
from ..core.pipeline import rows_from_text
from ..core.options import merge_profile_settings
from ..core.sections import match_rule_index, split_sections

IGNORE = "(ignore)"


class PageSyncMixin:
    # ------------------------------------------------------------------ window
    def open_page_sync(self):
        if self._alive(self.page_win):
            self.page_win.deiconify()
            self.page_win.lift()
            self._page_refresh_rules()
            self._page_scan()
            return
        c = self._colors
        win = tk.Toplevel(self.root)
        self.page_win = win
        win.title("Anki Sync — Sync whole page")
        win.configure(bg=c["bg"])
        win.geometry("940x760")
        win.minsize(760, 560)
        win.transient(self.root)
        win.protocol("WM_DELETE_WINDOW", self.close_page_sync)
        win.bind("<Escape>", lambda _e: self.close_page_sync())

        bottom = ttk.Frame(win, padding=(20, 12))
        bottom.pack(side=tk.BOTTOM, fill=tk.X)
        ttk.Separator(win, orient=tk.HORIZONTAL).pack(side=tk.BOTTOM, fill=tk.X)
        self._icon_btn(bottom, "close", "Close", command=self.close_page_sync).pack(side=tk.RIGHT)
        sync_btn = self._icon_btn(bottom, "sync", "Sync Page", style="Accent.TButton", command=lambda: self._page_run(False))
        sync_btn.pack(side=tk.RIGHT, padx=(0, 8))
        dry_btn = self._icon_btn(bottom, "dry_run", "Dry Run", command=lambda: self._page_run(True))
        dry_btn.pack(side=tk.RIGHT, padx=(0, 8))
        self.action_buttons.extend([sync_btn, dry_btn])
        self._page_summary = ttk.Label(bottom, text="", style="Status.TLabel", font=("Segoe UI", 9))
        self._page_summary.pack(side=tk.LEFT)

        body = ttk.Frame(win, padding=(20, 16, 20, 8))
        body.pack(fill=tk.BOTH, expand=True)

        # ---- rules
        card, rbody, _ = self._card(body, "Rules")
        card.pack(fill=tk.X, pady=(0, 12))
        ttk.Label(rbody, text="A section goes to the first rule whose text is in its heading. No rule, or "
                              f"{IGNORE}, means the section is skipped. The order of the rules is the priority: "
                              "a word that is in several sections is kept only in the highest one. "
                              "Rules are saved with the profile.",
                  style="Muted.TLabel", wraplength=820, justify=tk.LEFT).pack(anchor=tk.W, pady=(0, 6))

        # Kanji coexistence mode
        kanji_row = ttk.Frame(rbody, style="Card.TFrame")
        kanji_row.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(kanji_row, text="Kanji coexistence:", style="Field.TLabel").pack(side=tk.LEFT)
        self._page_kanji_mode_var = tk.StringVar(value="skip")
        ttk.Combobox(kanji_row, textvariable=self._page_kanji_mode_var,
                     values=["skip", "allow", "override"], width=12, state="readonly").pack(side=tk.LEFT, padx=(8, 0))
        ttk.Label(kanji_row,
                  text="skip=default (exact word), allow=same kanji OK, override=lower section wins",
                  style="Muted.TLabel").pack(side=tk.LEFT, padx=(8, 0))

        tree = ttk.Treeview(rbody, columns=("rank", "match", "profile"), show="headings", height=4,
                            selectmode="browse")
        tree.heading("rank", text="Priority")
        tree.heading("match", text="Heading contains")
        tree.heading("profile", text="Profile")
        tree.column("rank", width=60, anchor=tk.CENTER, stretch=False)
        tree.column("match", width=280, anchor=tk.W)
        tree.column("profile", width=420, anchor=tk.W)
        tree.pack(fill=tk.X)
        tree.bind("<<TreeviewSelect>>", self._page_rule_selected)
        self._page_rules_tree = tree
        self._bind_tree_dnd(tree, "page_rules", self._page_rule_dnd_move)
        edit = ttk.Frame(rbody, style="Card.TFrame")
        edit.pack(fill=tk.X, pady=(8, 0))
        self._page_match_var = tk.StringVar()
        self._page_rule_profile_var = tk.StringVar(value=IGNORE)
        ttk.Entry(edit, textvariable=self._page_match_var, width=30).pack(side=tk.LEFT)
        self._page_rule_combo = ttk.Combobox(edit, textvariable=self._page_rule_profile_var, state="readonly", width=40)
        self._page_rule_combo.pack(side=tk.LEFT, padx=(8, 0))
        self._icon_btn(edit, "add", "Add", style="Small.TButton", command=self._page_rule_add).pack(side=tk.LEFT, padx=(8, 0))
        self._icon_btn(edit, "apply", "Update", style="Small.TButton", command=self._page_rule_update).pack(side=tk.LEFT, padx=(8, 0))
        self._icon_btn(edit, "remove", "Remove", style="Small.TButton", command=self._page_rule_remove).pack(side=tk.LEFT, padx=(8, 0))
        self._icon_btn(edit, "up", "Up", style="Small.TButton",
                       command=lambda: self._page_rule_move(-1)).pack(side=tk.LEFT, padx=(16, 0))
        self._icon_btn(edit, "down", "Down", style="Small.TButton",
                       command=lambda: self._page_rule_move(1)).pack(side=tk.LEFT, padx=(8, 0))

        # ---- sections
        card, sbody, header = self._card(body, "Sections in the editor")
        card.pack(fill=tk.BOTH, expand=True)
        self._icon_btn(header, "scan", "Scan", style="Small.TButton", command=self._page_scan).pack(side=tk.RIGHT)
        ttk.Label(header, text="Double-click a row to switch it on or off", style="Muted.TLabel").pack(
            side=tk.LEFT, padx=(10, 0))
        stree = ttk.Treeview(sbody, columns=("use", "section", "profile", "rows", "overlap"), show="headings",
                             height=9, selectmode="browse")
        for col, title, width, anchor in (("use", "Use", 50, tk.CENTER), ("section", "Section", 290, tk.W),
                                          ("profile", "Profile", 270, tk.W), ("rows", "Rows", 55, tk.CENTER),
                                          ("overlap", "Also in a higher section", 150, tk.CENTER)):
            stree.heading(col, text=title)
            stree.column(col, width=width, anchor=anchor, stretch=col in ("section", "profile"))
        sscroll = ttk.Scrollbar(sbody, orient=tk.VERTICAL, command=stree.yview)
        stree.configure(yscrollcommand=sscroll.set)
        stree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sscroll.pack(side=tk.RIGHT, fill=tk.Y)
        stree.bind("<Double-Button-1>", self._page_toggle_use)
        stree.bind("<<TreeviewSelect>>", self._page_section_selected)
        self._page_tree = stree
        self._bind_tree_dnd(stree, "page_plan", self._page_section_dnd_move)
        pick = ttk.Frame(card, style="Card.TFrame")
        pick.pack(fill=tk.X, padx=16, pady=(0, 14))
        ttk.Label(pick, text="Send the selected section to", style="Muted.TLabel").pack(side=tk.LEFT)
        self._page_section_profile_var = tk.StringVar()
        self._page_section_combo = ttk.Combobox(pick, textvariable=self._page_section_profile_var,
                                                state="readonly", width=44)
        self._page_section_combo.pack(side=tk.LEFT, padx=(8, 0))
        self._page_section_combo.bind("<<ComboboxSelected>>", self._page_set_section_profile)

        self._page_refresh_rules()
        self._page_scan()

    def close_page_sync(self):
        win = self.page_win
        self.page_win = None
        self.action_buttons = [b for b in self.action_buttons if self._alive(b)]
        if win is not None:
            try:
                win.destroy()
            except tk.TclError:
                pass

    # ------------------------------------------------------------------ rules
    def _page_profile_choices(self) -> list[str]:
        return [IGNORE] + list(self.profiles.keys())

    def _page_refresh_rules(self):
        if not self._alive(self._page_rules_tree):
            return
        tree = self._page_rules_tree
        tree.delete(*tree.get_children())
        for i, rule in enumerate(self.page_rules):
            tree.insert("", tk.END, iid=str(i), values=(i + 1, rule.get("match", ""), rule.get("profile") or IGNORE))
        choices = self._page_profile_choices()
        self._page_rule_combo["values"] = choices
        self._page_section_combo["values"] = choices

    def _page_rule_selected(self, _event=None):
        sel = self._page_rules_tree.selection()
        if sel:
            rule = self.page_rules[int(sel[0])]
            self._page_match_var.set(rule.get("match", ""))
            self._page_rule_profile_var.set(rule.get("profile") or IGNORE)

    def _page_rule_values(self) -> dict | None:
        match = self._page_match_var.get().strip()
        if not match:
            messagebox.showinfo("Rule", "Type some heading text for the rule first.")
            return None
        profile = self._page_rule_profile_var.get()
        return {"match": match, "profile": "" if profile == IGNORE else profile}

    def _page_rule_add(self):
        rule = self._page_rule_values()
        if rule:
            self.page_rules.append(rule)
            self._page_after_rules_changed()

    def _page_rule_update(self):
        sel = self._page_rules_tree.selection()
        rule = self._page_rule_values() if sel else None
        if rule:
            self.page_rules[int(sel[0])] = rule
            self._page_after_rules_changed()

    def _page_rule_remove(self):
        sel = self._page_rules_tree.selection()
        if sel:
            del self.page_rules[int(sel[0])]
            self._page_after_rules_changed()

    def _page_rule_move(self, step: int):
        sel = self._page_rules_tree.selection()
        if not sel:
            return
        i, j = int(sel[0]), int(sel[0]) + step
        if 0 <= j < len(self.page_rules):
            self.page_rules[i], self.page_rules[j] = self.page_rules[j], self.page_rules[i]
            self._page_after_rules_changed()
            self._page_rules_tree.selection_set(str(j))

    def _page_after_rules_changed(self):
        self._page_refresh_rules()
        self._page_scan()

    # --- Drag-and-drop helpers for Treeviews ---
    def _bind_tree_dnd(self, tree: ttk.Treeview, items_attr: str, move_callback):
        """Bind drag-and-drop reordering to a Treeview."""
        self._dnd_source = None

        def on_press(e):
            row = tree.identify_row(e.y)
            if row:
                self._dnd_source = row
                tree.selection_set(row)

        def on_motion(e):
            if not self._dnd_source:
                return
            target = tree.identify_row(e.y)
            if target and target != self._dnd_source:
                # Visual feedback: move item in tree temporarily
                tree.move(self._dnd_source, "", tree.index(target))

        def on_release(e):
            if self._dnd_source:
                target = tree.identify_row(e.y)
                if target and target != self._dnd_source:
                    move_callback(self._dnd_source, target)
                self._dnd_source = None

        tree.bind("<ButtonPress-1>", on_press)
        tree.bind("<B1-Motion>", on_motion)
        tree.bind("<ButtonRelease-1>", on_release)

    def _page_rule_dnd_move(self, source_iid: str, target_iid: str):
        """Reorder page_rules via DnD."""
        src = int(source_iid)
        dst = int(target_iid)
        if 0 <= src < len(self.page_rules) and 0 <= dst < len(self.page_rules) and src != dst:
            item = self.page_rules.pop(src)
            self.page_rules.insert(dst, item)
            self._page_after_rules_changed()
            if self._alive(self._page_rules_tree):
                self._page_rules_tree.selection_set(str(dst))

    def _page_section_dnd_move(self, source_iid: str, target_iid: str):
        """Reorder page_plan via DnD (only for manual sections)."""
        src = int(source_iid)
        dst = int(target_iid)
        if 0 <= src < len(self.page_plan) and 0 <= dst < len(self.page_plan) and src != dst:
            item = self.page_plan.pop(src)
            self.page_plan.insert(dst, item)
            # Update priorities based on new order
            for i, p in enumerate(self.page_plan):
                if p.get("priority", 0) >= 1000:
                    p["priority"] = 1000 + i
            self._page_draw_sections()
            if self._alive(self._page_tree):
                self._page_tree.selection_set(str(dst))

    # ------------------------------------------------------------------ sections
    def _settings_for_profile(self, name: str) -> dict:
        """Merge current main settings with profile-specific settings.
        Main settings (global prefs like skip_target_duplicates) are the base,
        profile settings override for profile-specific things like note_type, field_mapping.
        The Action (Add only / Match & move) always follows the main window."""
        return merge_profile_settings(self._collect_current_settings_dict(), self.profiles.get(name, {}))

    def _page_scan(self):
        if not self._alive(self._page_tree):
            return
        text = self.markdown_text.get("1.0", tk.END)
        plan = []
        for sec in split_sections(text):
            if not sec.text.strip():
                continue
            profile, rank = match_rule_index(sec.title, self.page_rules)
            profile = profile or ""
            if profile and profile not in self.profiles:
                profile = ""
            rows = self._page_rows(sec.text, profile, sec.title)
            plan.append({"title": sec.title or "(top of page)", "text": sec.text, "profile": profile,
                         "use": bool(profile) and bool(rows), "rows": len(rows), "_rows": rows,
                         "priority": rank if rank is not None else 1000 + len(plan)})
        self.page_plan = plan
        self._page_draw_sections()

    def _page_rows(self, text: str, profile: str, title: str) -> list[dict]:
        if not profile:
            return []
        try:
            return rows_from_text(text, self._settings_for_profile(profile), title)[1]
        except Exception:
            return []

    def _page_overlap_counts(self) -> dict[int, int]:
        """For each ticked section, how many of its words a higher-priority ticked section already has."""
        used = sorted((i for i, p in enumerate(self.page_plan) if p["use"]),
                      key=lambda i: (self.page_plan[i]["priority"], i))
        found = find_overlaps([(self.page_plan[i]["title"], self.page_plan[i]["_rows"]) for i in used])
        return {i: len(d) for i, d in zip(used, found)}

    def _page_draw_sections(self):
        tree = self._page_tree
        tree.delete(*tree.get_children())
        overlaps = self._page_overlap_counts()
        for i, p in enumerate(self.page_plan):
            n = overlaps.get(i, 0)
            tree.insert("", tk.END, iid=str(i),
                        values=("☑" if p["use"] else "☐", p["title"], p["profile"] or IGNORE, p["rows"],
                                f"{n} skipped" if n else ""))
        chosen = [i for i, p in enumerate(self.page_plan) if p["use"]]
        rows = sum(self.page_plan[i]["rows"] - overlaps.get(i, 0) for i in chosen)
        self._page_summary.configure(
            text=f"{len(chosen)} of {len(self.page_plan)} sections will be synced · "
                 f"{rows} row(s) · profile: {self.sync_profile_var.get() or '(none)'}")

    def _page_toggle_use(self, _event=None):
        sel = self._page_tree.selection()
        if sel:
            p = self.page_plan[int(sel[0])]
            if p["profile"]:
                p["use"] = not p["use"]
                self._page_draw_sections()
                self._page_tree.selection_set(sel[0])

    def _page_section_selected(self, _event=None):
        sel = self._page_tree.selection()
        if sel:
            self._page_section_profile_var.set(self.page_plan[int(sel[0])]["profile"] or IGNORE)

    def _page_set_section_profile(self, _event=None):
        sel = self._page_tree.selection()
        if not sel:
            return
        p = self.page_plan[int(sel[0])]
        choice = self._page_section_profile_var.get()
        p["profile"] = "" if choice == IGNORE else choice
        p["_rows"] = self._page_rows(p["text"], p["profile"], p["title"])
        p["rows"] = len(p["_rows"])
        p["use"] = bool(p["profile"]) and p["rows"] > 0
        self._page_draw_sections()
        self._page_tree.selection_set(sel[0])

    # ------------------------------------------------------------------ run
    def _page_run(self, dry_run: bool):
        if self.is_busy:
            return
        items = [p for p in self.page_plan if p["use"] and p["profile"] in self.profiles]
        if not items:
            messagebox.showinfo("Sync page", "No sections are switched on. Add a rule for a section, or "
                                             "double-click a section to turn it on.")
            return
        # Include kanji coexistence mode in all plan items' settings
        kanji_mode = getattr(self, "_page_kanji_mode_var", None)
        kanji_mode = kanji_mode.get() if kanji_mode else "skip"
        plan = []
        for p in items:
            settings = self._settings_for_profile(p["profile"])
            settings["kanji_coexist_mode"] = kanji_mode
            plan.append(PagePlanItem(p["title"], p["text"], p["profile"], settings, p["priority"]))
        if not dry_run:
            missing = sorted({it.settings.get("note_type") for it in plan
                              if self.models and it.settings.get("note_type") not in self.models})
            if missing:
                messagebox.showwarning(
                    "Note type not found",
                    "These note types don't exist in Anki yet: " + ", ".join(missing) +
                    ".\n\nCreate them from Settings > Note types, then try again.")
                return
            ordered = sorted(items, key=lambda p: p["priority"])
            names = "\n".join(f"{n}. {p['title']} → {p['profile']} ({p['rows']} rows)"
                              for n, p in enumerate(ordered, 1))
            if not messagebox.askyesno("Sync page", f"Sync these sections to Anki, in this order?\n\n{names}"):
                return
        self.save_config_to_disk(show_toast=False)
        self.cancel_event.clear()
        label = "DRY RUN (No changes made)" if dry_run else "LIVE SYNC"
        self._set_busy(True, f"Anki: {'Dry running page…' if dry_run else 'Syncing page…'}")
        self.ui_queue.put(("clear_log",))
        self.ui_queue.put(("row_status_clear",))
        self.ui_queue.put(("log", f"=== {label} [whole page] | {len(plan)} section(s) ==="))
        ignored = [p["title"] for p in self.page_plan if p not in items]
        if ignored:
            self.ui_queue.put(("log", "[INFO] Skipped sections: " + ", ".join(ignored)))
        context = self._tag_context()
        total_rows = sum(p["rows"] for p in items)

        def worker():
            try:
                res = run_page_sync(self.client, plan, dry_run, context,
                                    lambda *event: self.ui_queue.put(event), self.cancel_event.is_set,
                                    set(self.group_off))
                pseudo = SyncOptions(dry_run=dry_run, sync_mode="page", source_deck="", target_deck="(several decks)")
                record = make_record(pseudo, res, self.sync_profile_var.get().strip())
                self.last_run = {
                    "title": f"Anki Sync — whole page {'dry run' if dry_run else 'sync'} — {record_time(record)}",
                    "record": record,
                }
                if not dry_run and record_has_changes(record):
                    append_record(HISTORY_FILE, record)
                updated = f", {res.updated} note(s) updated" if res.updated else ""
                self.ui_queue.put(("log", (f"=== Done ({label}): {res.moved} matched/moved, {res.created} created, "
                                           f"{res.skipped} skipped, {res.errors} error(s){updated} ===")))
                self.ui_queue.put(("sync_finished", dry_run, total_rows, res.moved, res.created, res.errors, None))
            except Exception as exc:
                self.ui_queue.put(("sync_fatal", str(exc)))

        threading.Thread(target=worker, daemon=True).start()

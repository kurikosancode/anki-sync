"""Related words: the Settings card and the window for reviewing groups."""

import copy
import tkinter as tk
from tkinter import ttk

from ..core.grouping import describe, find_groups


class GroupingMixin:
    def _grouping_values(self) -> tuple[bool, bool, int, str]:
        try:
            max_size = max(2, int((self.group_max_var.get() or "6").strip()))
        except ValueError:
            max_size = 6
        return (bool(self.group_same_kanji_var.get()), bool(self.group_same_sound_var.get()),
                max_size, self.group_skip_var.get())

    def _build_grouping_card(self, parent):
        card, body, _ = self._card(parent, "Related words")
        card.pack(fill=tk.X, pady=(0, 12))
        ttk.Checkbutton(body, text="Link related words (off by default)", variable=self.grouping_enabled_var,
                        style="Card.TCheckbutton").grid(row=0, column=0, columnspan=2, sticky=tk.W)
        ttk.Checkbutton(body, text="Words that share a kanji", variable=self.group_same_kanji_var,
                        style="Card.TCheckbutton").grid(row=1, column=0, sticky=tk.W, pady=(8, 2))
        ttk.Checkbutton(body, text="Words with exactly the same sound", variable=self.group_same_sound_var,
                        style="Card.TCheckbutton").grid(row=1, column=1, sticky=tk.W, pady=(8, 2))
        ttk.Checkbutton(body, text="Add tags like kanji::絶", variable=self.group_to_tags_var,
                        style="Card.TCheckbutton").grid(row=2, column=0, sticky=tk.W, pady=2)
        ttk.Checkbutton(body, text="Fill {related} (the Related field)", variable=self.group_to_field_var,
                        style="Card.TCheckbutton").grid(row=2, column=1, sticky=tk.W, pady=2)
        ttk.Label(body, text="Largest group", style="Field.TLabel").grid(row=3, column=0, sticky=tk.W, pady=(12, 2))
        ttk.Label(body, text="Kanji to ignore (very common ones)", style="Field.TLabel").grid(
            row=3, column=1, sticky=tk.W, pady=(12, 2))
        ttk.Entry(body, textvariable=self.group_max_var, width=8).grid(row=4, column=0, sticky=tk.W)
        ttk.Entry(body, textvariable=self.group_skip_var).grid(row=4, column=1, sticky=tk.EW)
        ttk.Button(body, text="Review groups…", style="Small.TButton",
                   command=self.open_groups_window).grid(row=5, column=0, sticky=tk.W, pady=(12, 0))
        ttk.Label(body, text="Only words in the same sync are linked. Review groups lists what your current "
                             "text would produce, and lets you leave some out.",
                  style="Muted.TLabel", wraplength=700, justify=tk.LEFT).grid(
            row=6, column=0, columnspan=2, sticky=tk.W, pady=(6, 0))
        body.columnconfigure(0, weight=1, uniform="grp")
        body.columnconfigure(1, weight=1, uniform="grp")

    # ------------------------------------------------------------------ review window
    def open_groups_window(self):
        rows = self._rows_without_groups()
        same_kanji, same_sound, max_size, skip = self._grouping_values()
        groups = find_groups(rows, same_kanji, same_sound, max_size, skip)
        if self._alive(self.groups_win):
            self.groups_win.destroy()
        win = tk.Toplevel(self.root)
        self.groups_win = win
        win.title("Related words — review")
        win.configure(bg=self._colors["bg"])
        win.geometry("760x520")
        win.transient(self.root)
        win.bind("<Escape>", lambda _e: win.destroy())

        bottom = ttk.Frame(win, padding=(20, 12))
        bottom.pack(side=tk.BOTTOM, fill=tk.X)
        ttk.Separator(win, orient=tk.HORIZONTAL).pack(side=tk.BOTTOM, fill=tk.X)
        body = ttk.Frame(win, padding=(20, 16, 20, 8))
        body.pack(fill=tk.BOTH, expand=True)
        if not groups:
            ttk.Label(body, text="No related words found in the current text with these settings.",
                      style="Status.TLabel").pack(anchor=tk.W)
            ttk.Button(bottom, text="Close", command=win.destroy).pack(side=tk.RIGHT)
            return
        ttk.Label(body, text="Double-click a group to switch it on or off for this session.",
                  style="Status.TLabel", font=("Segoe UI", 9)).pack(anchor=tk.W, pady=(0, 8))
        tree = ttk.Treeview(body, columns=("on", "group"), show="headings", selectmode="browse")
        tree.heading("on", text="Use")
        tree.heading("group", text="Group")
        tree.column("on", width=60, anchor=tk.CENTER, stretch=False)
        tree.column("group", width=600, anchor=tk.W)
        scroll = ttk.Scrollbar(body, orient=tk.VERTICAL, command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        state = {g.id: g.id not in self.group_off for g in groups}
        for g in groups:
            tree.insert("", tk.END, iid=g.id, values=("☑" if state[g.id] else "☐", describe(g, rows)))

        def toggle(_event=None):
            sel = tree.selection()
            if sel:
                state[sel[0]] = not state[sel[0]]
                tree.set(sel[0], "on", "☑" if state[sel[0]] else "☐")

        def set_all(value: bool):
            for gid in state:
                state[gid] = value
                tree.set(gid, "on", "☑" if value else "☐")

        def apply_and_close():
            ids = set(state)
            self.group_off = {x for x in self.group_off if x not in ids} | {gid for gid, on in state.items() if not on}
            win.destroy()

        tree.bind("<Double-Button-1>", toggle)
        ttk.Button(bottom, text="Apply", style="Accent.TButton", command=apply_and_close).pack(side=tk.RIGHT)
        ttk.Button(bottom, text="Cancel", command=win.destroy).pack(side=tk.RIGHT, padx=(0, 8))
        ttk.Button(bottom, text="Select none", style="Small.TButton",
                   command=lambda: set_all(False)).pack(side=tk.LEFT)
        ttk.Button(bottom, text="Select all", style="Small.TButton",
                   command=lambda: set_all(True)).pack(side=tk.LEFT, padx=(8, 0))

    def _rows_without_groups(self) -> list[dict]:
        _fmt, rows = self._parse_current_input()
        rows = copy.deepcopy(rows)
        self._post_process_rows(rows, with_groups=False)
        return rows

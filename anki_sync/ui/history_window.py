"""Sync history window, undo, and saving reports."""

import threading
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox, scrolledtext, ttk

from ..core.constants import HISTORY_FILE
from ..core.history import (UndoResult, describe_undo, load_history, record_has_changes, record_summary,
                     record_time, save_history, undo_record)
from ..core.report import build_report_csv, build_report_text


class HistoryMixin:
    # ------------------------------------------------------------------ undo
    def rollback_last_sync(self):
        """Top-bar button: undo the most recent sync that changed something."""
        if self.is_busy:
            return
        records = load_history(HISTORY_FILE)
        for index in range(len(records) - 1, -1, -1):
            if record_has_changes(records[index]) and not records[index].get("undone"):
                self._confirm_and_undo(index, records)
                return
        messagebox.showinfo("Nothing to undo", "There is no recent sync with changes left to undo.")

    def _confirm_and_undo(self, index: int, records: list[dict] | None = None):
        if self.is_busy:
            return
        records = records if records is not None else load_history(HISTORY_FILE)
        if not 0 <= index < len(records):
            return
        rec = records[index]
        if rec.get("undone"):
            messagebox.showinfo("Already undone", "That sync has already been undone.")
            return
        if not record_has_changes(rec):
            messagebox.showinfo("Nothing to undo", "That sync didn't change anything.")
            return
        message = (f"Undo the sync from {record_time(rec)} ({record_summary(rec)})?\n\n• "
                   + "\n• ".join(describe_undo(rec)))
        if any(record_has_changes(r) and not r.get("undone") for r in records[index + 1:]):
            message += ("\n\nNewer syncs exist. Undoing an older one can leave cards where a newer "
                        "sync put them, so check Anki afterwards.")
        if messagebox.askyesno("Undo sync", message):
            self._run_undo(index)

    def _run_undo(self, index: int):
        self._set_busy(True, "Anki: Undoing…")

        def worker():
            try:
                records = load_history(HISTORY_FILE)
                rec = records[index]
                out: UndoResult = undo_record(self.client, rec)
                rec["undone"] = True
                rec["undone_at"] = datetime.now().isoformat(timespec="seconds")
                save_history(HISTORY_FILE, records)
                self.ui_queue.put(("log", (
                    f"[UNDO] Moved {out.restored_cards} card(s) back, deleted {out.deleted_notes} created note(s), "
                    f"restored {out.restored_notes} note(s), removed tags from {out.untagged_notes} note(s).")))
                for err in out.errors:
                    self.ui_queue.put(("log", f"[UNDO] Could not complete: {err}"))
                self.ui_queue.put(("history_changed",))
            except Exception as exc:
                self.ui_queue.put(("sync_fatal", f"Undo failed: {exc}"))
            finally:
                self.ui_queue.put(("set_busy", False, "Anki: Ready"))

        threading.Thread(target=worker, daemon=True).start()

    # ------------------------------------------------------------------ history window
    def open_history(self):
        if self._alive(self.history_win):
            self.history_win.deiconify()
            self.history_win.lift()
            self._refresh_history_window()
            return
        win = tk.Toplevel(self.root)
        self.history_win = win
        win.title("Anki Sync — History")
        win.configure(bg=self._colors["bg"])
        win.geometry("900x580")
        win.minsize(700, 420)
        win.transient(self.root)
        win.protocol("WM_DELETE_WINDOW", self.close_history)
        win.bind("<Escape>", lambda _e: self.close_history())

        bottom = ttk.Frame(win, padding=(20, 12))
        bottom.pack(side=tk.BOTTOM, fill=tk.X)
        ttk.Separator(win, orient=tk.HORIZONTAL).pack(side=tk.BOTTOM, fill=tk.X)
        self._icon_btn(bottom, "close", "Close", command=self.close_history).pack(side=tk.RIGHT)
        self._icon_btn(bottom, "save", "Report", command=self._save_selected_report).pack(side=tk.RIGHT, padx=(0, 8))
        self._icon_btn(bottom, "undo", "Undo", style="Accent.TButton", command=self._undo_selected).pack(side=tk.RIGHT, padx=(0, 8))
        ttk.Label(bottom, text="Only live syncs that changed something are kept here.",
                  style="Status.TLabel", font=("Segoe UI", 9)).pack(side=tk.LEFT)

        body = ttk.Frame(win, padding=(20, 16, 20, 8))
        body.pack(fill=tk.BOTH, expand=True)
        body.rowconfigure(0, weight=2)
        body.rowconfigure(1, weight=3)
        body.columnconfigure(0, weight=1)

        list_frame = ttk.Frame(body)
        list_frame.grid(row=0, column=0, sticky=tk.NSEW, pady=(0, 10))
        tree = ttk.Treeview(list_frame, columns=("when", "profile", "result", "state"), show="headings",
                            height=8, selectmode="browse")
        for col, title, width in (("when", "When", 140), ("profile", "Profile", 220),
                                  ("result", "Result", 330), ("state", "State", 90)):
            tree.heading(col, text=title)
            tree.column(col, width=width, anchor=tk.W)
        scroll = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        tree.bind("<<TreeviewSelect>>", self._on_history_select)
        self._history_tree = tree

        c = self._colors
        detail = scrolledtext.ScrolledText(
            body, wrap=tk.WORD, font=("Consolas", 9), height=10, bg=c["surface"], fg=c["text"],
            relief=tk.FLAT, borderwidth=0, padx=8, pady=6, highlightthickness=1,
            highlightbackground=c["border"], highlightcolor="#999999")
        detail.grid(row=1, column=0, sticky=tk.NSEW)
        self._history_detail = detail
        self._refresh_history_window()

    def close_history(self):
        win = self.history_win
        self.history_win = None
        self._history_tree = None
        self._history_detail = None
        if win is not None:
            try:
                win.destroy()
            except tk.TclError:
                pass

    def _refresh_history_window(self):
        if not self._alive(self._history_tree):
            return
        tree = self._history_tree
        tree.delete(*tree.get_children())
        records = load_history(HISTORY_FILE)
        for index in range(len(records) - 1, -1, -1):
            rec = records[index]
            if rec.get("undone"):
                state = "Undone"
            elif record_has_changes(rec):
                state = ""
            else:
                state = "No changes"
            tree.insert("", tk.END, iid=str(index),
                        values=(record_time(rec), rec.get("profile") or "—", record_summary(rec), state))
        self._show_history_detail(None)

    def _selected_history_index(self) -> int | None:
        if not self._alive(self._history_tree):
            return None
        selection = self._history_tree.selection()
        return int(selection[0]) if selection else None

    def _show_history_detail(self, rec: dict | None):
        if not self._alive(self._history_detail):
            return
        box = self._history_detail
        box.configure(state=tk.NORMAL)
        box.delete("1.0", tk.END)
        if rec is None:
            box.insert(tk.END, "Select a sync to see what it did.")
        else:
            lines = rec.get("log") or []
            box.insert(tk.END, "\n".join(lines) if lines else "(No detailed log was saved for this older sync.)")
            undo = describe_undo(rec)
            if undo:
                box.insert(tk.END, "\n\nUndoing this sync would:\n• " + "\n• ".join(undo))
        box.configure(state=tk.DISABLED)

    def _on_history_select(self, _event=None):
        index = self._selected_history_index()
        records = load_history(HISTORY_FILE)
        self._show_history_detail(records[index] if index is not None and index < len(records) else None)

    def _undo_selected(self):
        index = self._selected_history_index()
        if index is None:
            messagebox.showinfo("Undo", "Select a sync in the list first.")
            return
        self._confirm_and_undo(index)

    def _save_selected_report(self):
        index = self._selected_history_index()
        records = load_history(HISTORY_FILE)
        if index is None or index >= len(records):
            messagebox.showinfo("Save report", "Select a sync in the list first.")
            return
        rec = records[index]
        self._write_report(f"Anki Sync — {record_time(rec)} — {rec.get('profile') or 'no profile'}", rec)

    # ------------------------------------------------------------------ reports
    def save_report(self):
        """Log-card button: save the report of the last dry run / sync."""
        if not self.last_run:
            messagebox.showinfo("Save report", "Run a dry run or a sync first, then save its report.")
            return
        self._write_report(self.last_run["title"], self.last_run["record"])

    def _write_report(self, title: str, rec: dict):
        path = filedialog.asksaveasfilename(
            title="Save report", defaultextension=".txt",
            filetypes=[("Text report", "*.txt"), ("CSV (opens in Excel)", "*.csv")])
        if not path:
            return
        try:
            if path.lower().endswith(".csv"):
                with open(path, "w", encoding="utf-8-sig", newline="") as f:
                    f.write(build_report_csv(rec.get("rows") or []))
            else:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(build_report_text(title, rec.get("log") or []))
        except OSError as exc:
            messagebox.showerror("Save report", f"Could not save the report:\n{exc}")
            return
        self.log_message(f"[INFO] Report saved to {path}")

"""The Help window."""

import tkinter as tk
from tkinter import messagebox, ttk

from .help_content import SAMPLES, TOPICS, parse_inline


class HelpMixin:
    def open_help(self, topic_id: str | None = None):
        if self._alive(self.help_win):
            self.help_win.deiconify()
            self.help_win.lift()
        else:
            self._build_help_window()
        ids = [t["id"] for t in TOPICS]
        index = ids.index(topic_id) if topic_id in ids else (self._help_index or 0)
        self._help_list.selection_clear(0, tk.END)
        self._help_list.selection_set(index)
        self._help_show(index)

    def _build_help_window(self):
        c = self._colors
        win = tk.Toplevel(self.root)
        self.help_win = win
        win.title("Anki Sync — Help")
        win.configure(bg=c["bg"])
        win.geometry("980x680")
        win.minsize(720, 460)
        win.protocol("WM_DELETE_WINDOW", self.close_help)
        win.bind("<Escape>", lambda _e: self.close_help())
        win.bind("<F1>", lambda _e: "break")

        bottom = ttk.Frame(win, padding=(20, 12))
        bottom.pack(side=tk.BOTTOM, fill=tk.X)
        ttk.Separator(win, orient=tk.HORIZONTAL).pack(side=tk.BOTTOM, fill=tk.X)
        ttk.Button(bottom, text="Close", command=self.close_help).pack(side=tk.RIGHT)
        self._help_load_btn = ttk.Button(bottom, text="Load sample into editor", command=self._help_load_sample)
        self._help_load_btn.pack(side=tk.RIGHT, padx=(0, 8))
        self._help_copy_btn = ttk.Button(bottom, text="Copy sample", command=self._help_copy_sample)
        self._help_copy_btn.pack(side=tk.RIGHT, padx=(0, 8))
        self._help_sample_var = tk.StringVar()
        self._help_sample_combo = ttk.Combobox(bottom, textvariable=self._help_sample_var, state="readonly", width=24)
        self._help_sample_combo.pack(side=tk.RIGHT, padx=(0, 8))

        body = ttk.Frame(win, padding=(20, 16, 20, 8))
        body.pack(fill=tk.BOTH, expand=True)
        listbox = tk.Listbox(body, width=26, exportselection=False, activestyle="none", relief=tk.FLAT,
                             highlightthickness=1, highlightbackground=c["border"], bg=c["surface"],
                             selectbackground="#111111", selectforeground="#ffffff", font=("Segoe UI", 10))
        for t in TOPICS:
            listbox.insert(tk.END, t["title"])
        listbox.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 16))
        listbox.bind("<<ListboxSelect>>", lambda _e: self._help_show(self._help_selected()))
        self._help_list = listbox

        text = tk.Text(body, wrap=tk.WORD, relief=tk.FLAT, bg=c["surface"], fg=c["text"], padx=18, pady=14,
                       highlightthickness=1, highlightbackground=c["border"], font=("Segoe UI", 10), cursor="arrow")
        scroll = ttk.Scrollbar(body, orient=tk.VERTICAL, command=text.yview)
        text.configure(yscrollcommand=scroll.set)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        text.tag_configure("h", font=("Segoe UI", 14, "bold"), spacing1=6, spacing3=8)
        text.tag_configure("h2", font=("Segoe UI", 11, "bold"), spacing1=14, spacing3=4)
        text.tag_configure("p", spacing3=8, lmargin1=0, lmargin2=0)
        text.tag_configure("li", lmargin1=16, lmargin2=34, spacing3=6)
        text.tag_configure("b", font=("Segoe UI", 10, "bold"))
        text.tag_configure("code", font=("Consolas", 10), background="#f0f0f0")
        text.tag_configure("note", foreground=c["muted"], font=("Segoe UI", 9, "italic"), spacing1=8)
        text.tag_configure("sample", font=("Consolas", 9), background="#f6f6f6", lmargin1=10, lmargin2=10,
                           spacing1=4, spacing3=10)
        self._help_text = text
        self._help_index = 0
        self._help_samples: list[str] = []

    def close_help(self):
        win = self.help_win
        self.help_win = None
        if win is not None:
            try:
                win.destroy()
            except tk.TclError:
                pass

    def _help_selected(self) -> int:
        sel = self._help_list.curselection()
        return int(sel[0]) if sel else 0

    def _help_insert(self, text: str, base: str):
        for segment, style in parse_inline(text):
            tags = (base, style) if style else (base,)
            self._help_text.insert(tk.END, segment, tags)

    def _help_show(self, index: int):
        topic = TOPICS[index]
        self._help_index = index
        box = self._help_text
        box.configure(state=tk.NORMAL)
        box.delete("1.0", tk.END)
        first_heading = True
        keys: list[str] = []
        for kind, value in topic["blocks"]:
            if kind == "h":
                self._help_insert(value, "h" if first_heading else "h2")
                first_heading = False
                box.insert(tk.END, "\n")
            elif kind == "p":
                self._help_insert(value, "p")
                box.insert(tk.END, "\n")
            elif kind == "note":
                self._help_insert(value, "note")
                box.insert(tk.END, "\n")
            elif kind == "list":
                for item in value:
                    self._help_insert("•  " + item, "li")
                    box.insert(tk.END, "\n")
            elif kind == "sample":
                label, sample_text = SAMPLES[value]
                box.insert(tk.END, sample_text.strip("\n") + "\n", "sample")
                keys.append(value)
        box.configure(state=tk.DISABLED)
        box.yview_moveto(0)
        self._help_samples = keys
        labels = [SAMPLES[k][0] for k in keys]
        self._help_sample_combo["values"] = labels
        self._help_sample_var.set(labels[0] if labels else "")
        state = tk.NORMAL if keys else tk.DISABLED
        self._help_copy_btn.configure(state=state)
        self._help_load_btn.configure(state=state)
        self._help_sample_combo.configure(state="readonly" if keys else tk.DISABLED)

    def _help_current_sample(self) -> str | None:
        label = self._help_sample_var.get()
        for key in self._help_samples:
            if SAMPLES[key][0] == label:
                return SAMPLES[key][1]
        return None

    def _help_copy_sample(self):
        sample = self._help_current_sample()
        if sample:
            self.root.clipboard_clear()
            self.root.clipboard_append(sample)
            self.log_message("[INFO] Sample copied to the clipboard.")

    def _help_load_sample(self):
        sample = self._help_current_sample()
        if not sample:
            return
        if self.markdown_text.get("1.0", tk.END).strip() and not messagebox.askyesno(
                "Load sample", "Replace the text in the editor with this sample?\n(Your current text will be lost.)"):
            return
        self.markdown_text.delete("1.0", tk.END)
        self.markdown_text.insert("1.0", sample)
        self._refresh_rows_now()
        self.log_message("[INFO] Sample loaded into the editor.")

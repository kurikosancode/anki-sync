"""Settings card for the ready-made note types."""

import threading
import tkinter as tk
from tkinter import messagebox, ttk

from note_types import NOTE_TYPES, create_note_type
from parsing import detect_input_format


class NoteTypesMixin:
    def _build_note_types_card(self, parent):
        card, body, _ = self._card(parent, "Note types")
        card.pack(fill=tk.X, pady=(0, 12))
        ttk.Label(body, text="Ready-made note type", style="Field.TLabel").grid(row=0, column=0, sticky=tk.W, pady=(0, 2))
        row = ttk.Frame(body, style="Card.TFrame")
        row.grid(row=1, column=0, sticky=tk.EW)
        ttk.Combobox(row, textvariable=self.preset_var, values=list(NOTE_TYPES), state="readonly",
                     width=22).pack(side=tk.LEFT)
        create_btn = self._icon_btn(row, "add", "Create", style="Small.TButton", command=self.create_selected_note_type)
        create_btn.pack(side=tk.LEFT, padx=(8, 0))
        self.action_buttons.append(create_btn)
        self._icon_btn(row, "apply", "Use", style="Small.TButton", command=self.use_preset_for_profile).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Label(body, text="Create adds the note type to Anki once. Use for this profile sets the note type "
                             "and field mapping below.", style="Muted.TLabel", wraplength=700,
                  justify=tk.LEFT).grid(row=2, column=0, sticky=tk.W, pady=(4, 0))
        ttk.Checkbutton(body, text="Include text-to-speech (Anki's built-in voices) when creating",
                        variable=self.include_tts_var, style="Card.TCheckbutton").grid(
            row=3, column=0, sticky=tk.W, pady=(12, 2))
        ttk.Separator(body, orient=tk.HORIZONTAL).grid(row=4, column=0, sticky=tk.EW, pady=10)
        ttk.Checkbutton(body, text="Add a reverse card (meaning → word)", variable=self.add_reverse_var,
                        style="Card.TCheckbutton").grid(row=5, column=0, sticky=tk.W, pady=2)
        ttk.Checkbutton(body, text="Add a reading card (listen → word, Japanese Vocab only)",
                        variable=self.add_reading_card_var, style="Card.TCheckbutton").grid(
            row=6, column=0, sticky=tk.W, pady=2)
        ttk.Label(body, text="These apply to new notes with the Japanese Vocab / Grammar types. "
                             "They triple (or double) the reviews per word, so they are off by default.",
                  style="Muted.TLabel", wraplength=700, justify=tk.LEFT).grid(
            row=7, column=0, sticky=tk.W, pady=(4, 0))
        body.columnconfigure(0, weight=1)

    def use_preset_for_profile(self):
        defn = NOTE_TYPES.get(self.preset_var.get())
        if defn is None:
            return
        fmt = self.format_mode_var.get()
        if fmt == "auto":
            fmt = detect_input_format(self.markdown_text.get("1.0", tk.END))
        self.note_type_var.set(defn.name)
        self.render_field_mapping_inputs(defn.mapping_fields(), defn.mapping_for(fmt))
        self.refresh_detected_placeholders()
        self.log_message(f"[INFO] Using the '{defn.name}' note type with the suggested field mapping for '{fmt}' input.")

    def create_selected_note_type(self):
        defn = NOTE_TYPES.get(self.preset_var.get())
        if defn is None or self.is_busy:
            return
        include_tts = bool(self.include_tts_var.get())
        self._set_busy(True, "Anki: Creating note type…")

        def worker():
            try:
                created = create_note_type(self.client, defn, include_tts)
                deck_names = sorted(self.client.call("deckNames") or [])
                model_names = sorted(self.client.call("modelNames") or [])
                self.ui_queue.put(("metadata_loaded", deck_names, model_names))
                if created:
                    self.ui_queue.put(("log", f"[INFO] Created the '{defn.name}' note type in Anki."))
                    message = f"Created the '{defn.name}' note type in Anki."
                else:
                    self.ui_queue.put(("log", f"[INFO] '{defn.name}' already exists in Anki. Nothing was changed."))
                    message = f"'{defn.name}' already exists in Anki, so nothing was changed."
                self.root.after(0, lambda: messagebox.showinfo("Note type", message))
            except Exception as exc:
                self.ui_queue.put(("sync_fatal", f"Could not create the note type: {exc}"))
            finally:
                self.root.after(0, lambda: self._set_busy(False, "Anki: Ready"))

        threading.Thread(target=worker, daemon=True).start()

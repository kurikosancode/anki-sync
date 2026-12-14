"""Saving, loading, renaming and deleting profiles."""

import tkinter as tk
from tkinter import messagebox
from tkinter import ttk

from ..core.profiles_registry import get_profile_meta, get_profile_categories, get_all_profile_names


class ProfilesMixin:
    def _refresh_profile_combos(self):
        names = get_all_profile_names(self.profiles)
        self._set_values("profile_combo", names)
        self._set_values("sync_profile_combo", names)
        # Also refresh the profile tree in Settings window if open
        if hasattr(self, "_refresh_profile_tree"):
            self._refresh_profile_tree()

    def get_profile_meta(self, name: str) -> dict:
        """Return metadata for a profile (description, category, format_hint)."""
        return get_profile_meta(name, self.profiles)

    def get_profile_categories(self) -> dict[str, list[str]]:
        """Return {category: [profile_names]} for display in Settings."""
        return get_profile_categories(self.profiles)

    def _on_sync_profile_selected(self, _event=None):
        chosen = (self.sync_profile_var.get() or "").strip()
        self.profile_name_var.set(chosen)
        self.load_selected_profile()
        # Update tooltip on the sync profile combo
        if hasattr(self, "_update_profile_combo_tooltip"):
            self._update_profile_combo_tooltip()

    def _save_topic_from_sync_tab(self):
        chosen = (self.sync_profile_var.get() or "").strip()
        if chosen:
            self.profile_name_var.set(chosen)
        self.save_profile()
        self._refresh_profile_combos()

    def _active_profile_name(self, from_sync_tab: bool = False) -> str:
        if from_sync_tab:
            chosen = (self.sync_profile_var.get() or "").strip()
            if chosen:
                return chosen
        typed = (self.profile_name_var.get() or "").strip()
        if typed:
            return typed
        return (self.sync_profile_var.get() or "").strip()

    def save_profile(self, from_sync_tab: bool = False):
        name = self._active_profile_name(from_sync_tab=from_sync_tab)
        if not name:
            messagebox.showwarning("Profile Name Required", "Enter or select a profile name first.")
            return
        self.profiles[name] = self._collect_current_settings_dict()
        self.profile_name_var.set(name)
        self.sync_profile_var.set(name)
        self._refresh_profile_combos()
        self.save_config_to_disk(show_toast=False)
        self.log_message(f"Saved topic profile '{name}'")

    def edit_selected_profile(self, from_sync_tab: bool = False):
        name = self._active_profile_name(from_sync_tab=from_sync_tab)
        if not name or name not in self.profiles:
            messagebox.showwarning("No Profile Selected", "Select an existing profile to update.")
            return
        self.profiles[name] = self._collect_current_settings_dict()
        self.profile_name_var.set(name)
        self.sync_profile_var.set(name)
        self._refresh_profile_combos()
        self.save_config_to_disk(show_toast=False)
        self.log_message(f"Updated topic profile '{name}' with current settings")

    def rename_selected_profile(self, from_sync_tab: bool = False):
        old_name = self._active_profile_name(from_sync_tab=from_sync_tab)
        if not old_name or old_name not in self.profiles:
            messagebox.showwarning("No Profile Selected", "Select an existing profile to rename.")
            return

        dlg = tk.Toplevel(self.root)
        dlg.title("Rename Topic Profile")
        dlg.transient(self.root)
        dlg.grab_set()
        dlg.resizable(False, False)

        ttk.Label(dlg, text=f"Rename '{old_name}' to:").grid(row=0, column=0, columnspan=2, sticky=tk.W, padx=12, pady=(12, 6))
        new_name_var = tk.StringVar(value=old_name)
        entry = ttk.Entry(dlg, textvariable=new_name_var, width=32)
        entry.grid(row=1, column=0, columnspan=2, padx=12, pady=(0, 12))
        entry.select_range(0, tk.END)
        entry.focus_set()

        result: dict[str, str | None] = {"value": None}

        def _confirm(_event=None):
            val = (new_name_var.get() or "").strip()
            if not val:
                messagebox.showwarning("Invalid Name", "Profile name cannot be empty.", parent=dlg)
                return
            if val != old_name and val in self.profiles:
                if not messagebox.askyesno("Overwrite Profile", f"A profile named '{val}' already exists. Overwrite it?", parent=dlg):
                    return
            result["value"] = val
            dlg.destroy()

        def _cancel(_event=None):
            dlg.destroy()

        entry.bind("<Return>", _confirm)
        dlg.bind("<Escape>", _cancel)

        ttk.Button(dlg, text="Rename", command=_confirm).grid(row=2, column=0, sticky=tk.E, padx=(12, 6), pady=(0, 12))
        ttk.Button(dlg, text="Cancel", command=_cancel).grid(row=2, column=1, sticky=tk.W, padx=(0, 12), pady=(0, 12))

        self.root.wait_window(dlg)

        new_name = result["value"]
        if not new_name or new_name == old_name:
            return

        self.profiles[new_name] = self.profiles.pop(old_name)
        self.profile_name_var.set(new_name)
        self.sync_profile_var.set(new_name)
        self._refresh_profile_combos()
        self.save_config_to_disk(show_toast=False)
        self.log_message(f"Renamed topic profile '{old_name}' -> '{new_name}'")

    def _select_initial_profile(self):
        """Select the last-used profile; if there is none, load the first one."""
        names = list(self.profiles.keys())
        if not names:
            return
        last = (self.config_data.get("last_profile") or "").strip()
        if last in self.profiles:
            self.sync_profile_var.set(last)
            self.profile_name_var.set(last)
        else:
            self.profile_name_var.set(names[0])
            self.load_selected_profile()
        # Update tooltip after initial selection
        if hasattr(self, "_update_profile_combo_tooltip"):
            self._update_profile_combo_tooltip()

    def load_selected_profile(self, _event=None):
        name = (self.profile_name_var.get() or "").strip()
        prof = self.profiles.get(name)
        if not prof:
            return
        self.config_data = {**self.config_data, "page_rules": [], **prof}
        self.sync_profile_var.set(name)
        self.apply_config_to_ui(keep_markdown=True)
        self.save_config_to_disk(show_toast=False)
        self.log_message(f"Loaded profile '{name}'")
        if hasattr(self, "_update_profile_combo_tooltip"):
            self._update_profile_combo_tooltip()

    def delete_selected_profile(self, from_sync_tab: bool = False):
        name = self._active_profile_name(from_sync_tab=from_sync_tab)
        if not name or name not in self.profiles:
            messagebox.showwarning("No Profile Selected", "Select a profile to delete.")
            return
        if not messagebox.askyesno("Delete Profile", f"Delete topic profile '{name}'?"):
            return
        del self.profiles[name]
        self._refresh_profile_combos()
        if self.profile_name_var.get().strip() == name:
            self.profile_name_var.set("")
        if self.sync_profile_var.get().strip() == name:
            self.sync_profile_var.set("")
        self.save_config_to_disk(show_toast=False)
        self.log_message(f"Deleted topic profile '{name}'")

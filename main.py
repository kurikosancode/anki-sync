"""Anki Sync - entry point. Run:  python main.py"""
import tkinter as tk

from anki_sync.app import AnkiNotionSyncApp


def main():
    root = tk.Tk()
    AnkiNotionSyncApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()

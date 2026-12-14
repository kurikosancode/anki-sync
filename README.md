# Anki Sync

Syncs Notion-style Markdown (tables, numbered blocks, bullet notes) into Anki through AnkiConnect.

Run: `python main.py` (needs Python 3.10+ with Tkinter, and Anki open with the AnkiConnect add-on).
Settings and history are saved next to where you run it (`Anki Sync.json`, `Anki Sync_history.json`).

## Files
| File | What's in it |
|---|---|
| `main.py` | Entry point |
| `anki_sync/app.py` | Main app class: setup, styles, config, UI-update queue |
| `anki_sync/ui/main_window.py` | Main window (sidebar, editor, row list, log, shortcuts) |
| `anki_sync/ui/settings_window.py` | Settings window (note type, matching, placeholders, field mapping) |
| `anki_sync/ui/preview_window.py` | Card preview window (front/back of each card, open in browser) |
| `anki_sync/ui/page_window.py` | Whole-page sync window: rules, sections found, running them |
| `anki_sync/ui/grouping_window.py` | Related-words settings card and the groups review window |
| `anki_sync/ui/help_window.py` | Help window |
| `anki_sync/ui/help_content.py` | The Help text and its samples (plain data, easy to edit) |
| `anki_sync/core/preview.py` | Renders Anki card templates and HTML for the preview |
| `anki_sync/core/sections.py` | Splits a page into sections; matches sections to profiles |
| `anki_sync/core/page_engine.py` | Runs each section of a page through its own profile |
| `anki_sync/core/pipeline.py` | Settings + text -> rows (parse, clean-up, readings, related words) |
| `anki_sync/core/options.py` | Builds the sync options from the window settings or a saved profile |
| `anki_sync/core/grouping.py` | Related words: same kanji / same sound |
| `anki_sync/core/rowfilter.py` | Row search |
| `anki_sync/ui/note_types_card.py` | Settings card: create the ready-made note types, use one for a profile |
| `anki_sync/ui/history_window.py` | History window, undo, saving reports |
| `anki_sync/ui/profiles.py` | Save / load / rename / delete profiles |
| `anki_sync/core/sync_engine.py` | Window side of syncing: gathers settings, runs the worker thread, rollback |
| `anki_sync/core/engine.py` | The sync logic itself (no Tkinter, so it can be tested with a fake Anki) |
| `anki_sync/core/parsing.py` | Markdown -> rows (table, numbered, bullets) |
| `anki_sync/core/contrast.py` | `A vs. B` entries -> a word row per side plus a comparison row |
| `anki_sync/core/history.py` | Sync history file: what each sync changed, and how to undo it |
| `anki_sync/core/report.py` | Text and CSV reports |
| `anki_sync/core/note_types.py` | The Japanese Vocab / Japanese Grammar note types: fields, card templates, suggested mappings |
| `anki_sync/core/speech.py` | Text handed to Anki's text-to-speech (the reading, and the Japanese example sentences) |
| `anki_sync/core/tags.py` | Tag templates: `{date}`, `{month}`, `{year}`, `{profile}`, `{section}` |
| `anki_sync/core/cleanup.py` | Removes `(Corrected…)`-style notes; picks which A-vs-B rows to keep |
| `anki_sync/core/textutil.py` | Small shared text helpers |
| `anki_sync/core/kana.py` | Romaji -> kana, kana-only readings, furigana |
| `anki_sync/core/templating.py` | Fills `{placeholders}` in field templates |
| `anki_sync/core/matching.py` | Tag parsing and note matching helpers |
| `anki_sync/core/anki_client.py` | AnkiConnect JSON-RPC client |
| `anki_sync/core/constants.py` | Names, default settings, built-in profiles |
| `tests/` | Parser, clean-up, comparison and sync-engine tests (with a fake Anki): `python -m unittest discover tests` |

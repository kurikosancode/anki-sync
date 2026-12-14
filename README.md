# Anki Sync

Syncs Notion-style Markdown (tables, numbered blocks, bullet notes) into Anki through AnkiConnect.

Run: `python main.py` (needs Python 3.10+ with Tkinter, and Anki open with the AnkiConnect add-on).
Settings and history are saved next to where you run it (`Anki Sync.json`, `Anki Sync_history.json`).

## Files
| File | What's in it |
|---|---|
| `main.py` | Entry point |
| `app.py` | Main app class: setup, styles, config, UI-update queue |
| `ui_main.py` | Main window (sidebar, editor, row list, log, shortcuts) |
| `ui_settings.py` | Settings window (note type, matching, placeholders, field mapping) |
| `ui_preview.py` | Card preview window (front/back of each card, open in browser) |
| `ui_page.py` | Whole-page sync window: rules, sections found, running them |
| `ui_grouping.py` | Related-words settings card and the groups review window |
| `ui_help.py` | Help window |
| `help_content.py` | The Help text and its samples (plain data, easy to edit) |
| `preview.py` | Renders Anki card templates and HTML for the preview |
| `sections.py` | Splits a page into sections; matches sections to profiles |
| `page_engine.py` | Runs each section of a page through its own profile |
| `pipeline.py` | Settings + text -> rows (parse, clean-up, readings, related words) |
| `options.py` | Builds the sync options from the window settings or a saved profile |
| `grouping.py` | Related words: same kanji / same sound |
| `rowfilter.py` | Row search |
| `ui_note_types.py` | Settings card: create the ready-made note types, use one for a profile |
| `ui_history.py` | History window, undo, saving reports |
| `profiles.py` | Save / load / rename / delete profiles |
| `sync_engine.py` | Window side of syncing: gathers settings, runs the worker thread, rollback |
| `engine.py` | The sync logic itself (no Tkinter, so it can be tested with a fake Anki) |
| `parsing.py` | Markdown -> rows (table, numbered, bullets) |
| `contrast.py` | `A vs. B` entries -> a word row per side plus a comparison row |
| `history.py` | Sync history file: what each sync changed, and how to undo it |
| `report.py` | Text and CSV reports |
| `note_types.py` | The Japanese Vocab / Japanese Grammar note types: fields, card templates, suggested mappings |
| `speech.py` | Text handed to Anki's text-to-speech (the reading, and the Japanese example sentences) |
| `tags.py` | Tag templates: `{date}`, `{month}`, `{year}`, `{profile}`, `{section}` |
| `cleanup.py` | Removes `(Corrected…)`-style notes; picks which A-vs-B rows to keep |
| `textutil.py` | Small shared text helpers |
| `kana.py` | Romaji -> kana, kana-only readings, furigana |
| `templating.py` | Fills `{placeholders}` in field templates |
| `matching.py` | Tag parsing and note matching helpers |
| `anki_client.py` | AnkiConnect JSON-RPC client |
| `constants.py` | Names, default settings, built-in profiles |
| `tests/` | Parser, clean-up, comparison and sync-engine tests (with a fake Anki): `python -m unittest discover tests` |

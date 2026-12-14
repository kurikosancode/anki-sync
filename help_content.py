"""Text of the Help window, kept as plain data so it is easy to edit.

Block types: ("h", heading) · ("p", paragraph) · ("list", [items]) · ("note", text) · ("sample", key)
Inline marks: **bold** and `code`.
"""

import re

TABLE_SAMPLE = """| **Japanese** | **Reading** | **Meaning** | **Notes** |
| --- | --- | --- | --- |
| 池 | いけ (ike) | pond |  |
| やつ | yatsu | person / thing / guy | Casual/informal |
"""

NUMBERED_SAMPLE = """#### 1. 畳 (*tatami*) — tatami mat

- **Part of speech:** Noun
- **Nuance:** Traditional woven rush-grass floor mat.
- **Examples:**
    - 畳の部屋 (*tatami no heya*) — a tatami room
    - 畳に座る (*tatami ni suwaru*) — to sit on the tatami
"""

VS_SAMPLE = """1. 本気 (ほんき / honki) vs. 正直 (しょうじき / shoujiki)

* 本気 (honki — serious / earnest): About taking something seriously.
* 正直 (shoujiki — honest / truthful): Contrasts with lying.

Examples:

* 本気で日本語を勉強している。 (Honki de nihongo o benkyou shite iru.) — I'm studying Japanese seriously.
* 正直に言うと、よくわからない。 (Shoujiki ni iu to, yoku wakaranai.) — To be honest, I don't understand.
"""

BULLETS_SAMPLE = """- **Honeypots:** Decoy systems designed to lure attackers.
- **Penetration Testing:** Authorized testing across five phases:
    1. Planning
    2. Scanning
    3. Gaining Access
"""

PAGE_SAMPLE = """# 🇯🇵 Japanese Study Session

## 📝 Vocabulary & Kanji

| **Japanese** | **Reading** | **Meaning** | **Notes** |
| --- | --- | --- | --- |
| 池 | いけ (ike) | pond |  |
| 犯人 | はんにん (hannin) | culprit |  |

### Directly Studied Words (In-Depth)

#### 1. 畳 (*tatami*) — tatami mat

- **Part of speech:** Noun
- **Examples:**
    - 畳の部屋 (*tatami no heya*) — a tatami room

## 📖 Grammar & Sentence Patterns

### 1. 〜ら (*-ra*)

- **Meaning:** Casual plural marker
- **Structure:** **Pronoun + ら**

## 🔄 Review & Retention

- **What should I review tomorrow?**
"""

SAMPLES = {
    "table": ("Vocabulary table", TABLE_SAMPLE),
    "numbered": ("Numbered word", NUMBERED_SAMPLE),
    "vs": ("A vs. B comparison", VS_SAMPLE),
    "bullets": ("Bullet notes", BULLETS_SAMPLE),
    "page": ("Whole page", PAGE_SAMPLE),
}

TOPICS = [
    {"id": "quick", "title": "Quick start", "blocks": [
        ("h", "Quick start"),
        ("list", [
            "Open Anki (with the AnkiConnect add-on) and press **Refresh Anki**. The status line at the top should say Connected.",
            "Pick a **profile** at the top left. A profile is a saved set of decks, tags, note type and matching rules.",
            "Paste your notes into **Notes**, or press **Open file…**. The **Rows** list fills in by itself.",
            "Press **Preview** to see what was parsed, or double-click a row to see how its card will look.",
            "Press **Dry run** (Ctrl+Enter). Nothing changes in Anki, and each row shows what would happen.",
            "If it looks right, press **Sync to Anki** (Ctrl+Shift+Enter).",
            "If something is wrong, use **Undo Last Sync**, or open **History** to undo an older sync.",
        ]),
        ("note", "Unchecking a row in the Rows list skips it. The search box above the list filters rows by word, reading or meaning."),
    ]},
    {"id": "formats", "title": "Input formats", "blocks": [
        ("h", "Input formats"),
        ("p", "The app detects the format by itself (see **Detected:** under Format). You can also force one with the Format box."),
        ("h", "Table"),
        ("p", "A Markdown table with a header row. Each column becomes a placeholder named after its header, for example `{japanese}` or `{meaning}`."),
        ("sample", "table"),
        ("h", "Numbered words and grammar"),
        ("p", "A numbered heading `1. Word (reading) — meaning`, then bullets such as **Part of speech**, **Nuance** and **Examples**. Headings may start with `#` marks. Placeholders: `{term}`, `{reading}`, `{summary}`, `{body}`, `{nuance}`, `{examples}`, `{structure}` and any other bullet label."),
        ("sample", "numbered"),
        ("h", "A vs. B comparisons"),
        ("p", "A numbered heading with `vs.` gives each word its own row **and** one comparison row `A vs. B` tagged `contrast`. Examples are attached to the word they contain. The Settings option **Comparison entries** chooses both, words only, or the comparison only."),
        ("sample", "vs"),
        ("h", "Bullet notes"),
        ("p", "`- **Term:** definition` lines. Numbered lines under a bullet become its steps. A bullet with no definition, such as a group heading, becomes the `{section}` of the bullets that follow."),
        ("sample", "bullets"),
        ("note", "Notes like *(Corrected from …)* and *(Clarified: …)* are removed automatically. You can edit or turn off that rule in Settings under Clean-up & comparisons."),
    ]},
    {"id": "placeholders", "title": "Placeholders", "blocks": [
        ("h", "Placeholders"),
        ("p", "A placeholder in curly braces is replaced by that row's text when a note is made. The field-mapping boxes in Settings use them, for example `{reading}<br>{meaning}`."),
        ("list", [
            "`{term}` / `{japanese}` — the word. `{word_formatted}` applies the Furigana setting.",
            "`{reading}` — the reading. `{reading_clean}` — the first reading in kana only.",
            "`{meaning}` / `{summary}` — the meaning. `{notes}` — the notes. `{body}` — everything under the heading.",
            "`{nuance}`, `{examples}`, `{structure}`, `{part_of_speech}` — from the matching bullets.",
            "`{speech}` — the kana reading for text-to-speech. `{example_speech}` — the Japanese example sentences only.",
            "`{related}` — related words (only filled when Related words is switched on).",
            "`{section}` — the section a row came from (used in tags too).",
        ]),
        ("p", "In **Settings > Detected Columns & Placeholders**, press **Detect from input** to list what your current text offers, and click a chip to insert it into the field you are editing."),
        ("p", "In tags you can also use `{date}`, `{month}`, `{year}` and `{profile}`. A tag whose value is empty is dropped."),
    ]},
    {"id": "settings", "title": "Settings in plain words", "blocks": [
        ("h", "Settings in plain words"),
        ("list", [
            "**Source deck** — where to look for existing cards. Blank means all decks. **Target deck** — where cards are moved or created.",
            "**Format & action** — Match & move finds existing cards and moves them; Add only just makes new ones.",
            "**Lookup column** — which column or field identifies a word. **Search field** — which Anki field to search (blank = all).",
            "**Match** — Exact (==) or Contains. **Max moves** — limit how many matching notes are moved per word (0 = no limit).",
            "**Fall back to kana** — if the kanji isn't found, try the reading.",
            "**Skip if already in the target deck** / **Skip duplicate rows** — avoid duplicates.",
            "**Furigana** — keep, bracket (`word[kana]`) or plain. **Reading** — `kana_only` turns `いけ (ike)` and `yatsu` into pure kana.",
            "**If the word is in another deck** — auto (move it, or skip it in Add only), skip, or create anyway.",
            "**Update matched notes** — off, fill_empty (only blank fields) or overwrite (the fields you list).",
            "**Clean-up & comparisons** — remove notes such as *(Corrected …)*, and choose how `vs.` entries are kept.",
            "**Note types** — create the ready-made note types in Anki and apply one to a profile (see Note types & cards).",
            "**Related words** — group words that share a kanji or sound (see Related words).",
        ]),
    ]},
    {"id": "profiles", "title": "Profiles", "blocks": [
        ("h", "Profiles"),
        ("p", "A profile stores every setting except the text in the editor. Use **Save** to store the current settings as a new profile, **Update** to overwrite the selected one, and **Rename** or **Delete** to manage them."),
        ("p", "The profile you used last is selected the next time you start the app. The built-in profiles come first in the list: Japanese vocab table, numbered words and grammar (with the original Basic note type, and with the Japanese Vocab / Grammar note types), Cybersec bullet notes, and Japanese - Whole Page."),
    ]},
    {"id": "page", "title": "Whole-page sync", "blocks": [
        ("h", "Whole-page sync"),
        ("p", "Use **Sync Page…** when one Notion page holds several kinds of notes. The page is split at its headings (numbered entries like `#### 1. 畳` stay inside their section), and each section is sent to the profile chosen by a rule."),
        ("list", [
            "**Rules** are saved with the profile. Each rule has a piece of heading text (matched ignoring emoji and capitals, or a regex if it starts with `re:`) and a profile. The first matching rule wins.",
            "A section with **no rule**, or the profile **(ignore)**, is never synced. Review, Questions and Next Session sections are skipped this way.",
            "**Scan** lists the sections with their profile and row count. Double-click a row to switch it on or off, and change a section's profile with the box below.",
            "**Priority:** the order of the rules is the priority (use **Move up** / **Move down**). If the same word is in two sections, only the higher one keeps it, and the other is skipped with a log line. Put your deliberately studied words (Directly Studied) above the plain vocabulary table so the in-depth entry wins.",
            "**Dry run page** and **Sync page** run every ticked section with its own deck, tags, note type and matching rules. One history entry covers the whole page, so it can be undone in one step.",
        ]),
        ("sample", "page"),
        ("note", "Load **Japanese - Whole Page (focused first)** to get rules with the directly studied words first. Its Focused Words profile also replaces the Meaning, Notes and Examples of a word that is already in Anki from an earlier table sync (Undo restores them)."),
    ]},
    {"id": "related", "title": "Related words", "blocks": [
        ("h", "Related words"),
        ("p", "Off by default. In **Settings > Related words**, switch it on to link words in the same sync that share a **kanji** or have exactly the **same sound**."),
        ("list", [
            "The links go into the `{related}` placeholder (the Related field of the Japanese Vocab note type), into tags like `kanji::絶` and `sound::におい`, or both.",
            "Very common kanji (the **skip** list, by default 人日大小中上下) are ignored, and groups larger than the **max size** are ignored.",
            "**Review groups…** lists what was found for your current text. Untick a group to leave it out for this session.",
        ]),
    ]},
    {"id": "notetypes", "title": "Note types & cards", "blocks": [
        ("h", "Note types & cards"),
        ("list", [
            "**Japanese Vocab** — Recognition (word → meaning), an optional Reverse (meaning → word) and an optional Reading card (listen → word).",
            "**Japanese Grammar** — Recognition (pattern → meaning) and an optional Reverse.",
            "In Settings > Note types, press **Create in Anki** once, then **Use for this profile** (or pick one of the Japanese Vocab / Grammar profiles).",
            "Tick **Add a reverse card** or **Add a reading card** to make those cards for new notes. They add reviews, so they are off by default.",
            "Sound uses Anki's own text-to-speech with your system's Japanese voice. If no Japanese voice is installed, nothing plays.",
        ]),
        ("p", "**Card preview:** double-click a row (or press **Preview card**) to see the front and back of each card exactly as the field mapping will fill them. It updates as you edit the mapping, and **Open in browser** shows it with the note type's real styling."),
        ("note", "Cards you already have keep their note type. Only new notes get the new card types."),
    ]},
    {"id": "history", "title": "History, undo & reports", "blocks": [
        ("h", "History, undo & reports"),
        ("list", [
            "Every live sync that changed something is saved in **History**. Select one to read its log.",
            "**Undo selected** (or **Undo Last Sync**) moves cards back, deletes notes the sync created, restores field text it filled in, and removes the tags it added.",
            "Undoing an older sync while newer ones exist can leave cards where a newer sync put them, so the app warns you first.",
            "**Save report…** (in the Log card, or in History) saves a dry run or sync as a text file or a CSV that opens in Excel.",
        ]),
    ]},
    {"id": "shortcuts", "title": "Shortcuts", "blocks": [
        ("h", "Shortcuts"),
        ("list", [
            "**Ctrl+Enter** — dry run.",
            "**Ctrl+Shift+Enter** — sync to Anki (asks for confirmation).",
            "**F1** — open this Help.",
            "**Esc** — close the Settings, History, Preview and Help windows.",
        ]),
    ]},
    {"id": "trouble", "title": "Troubleshooting", "blocks": [
        ("h", "Troubleshooting"),
        ("list", [
            "**Anki: Not connected** — Anki must be open, with the AnkiConnect add-on (code 2055492159) installed. Press **Refresh Anki** after starting Anki.",
            "**No rows appear** — check the **Detected:** label and try choosing the Format by hand. A table needs a header row and a `| --- |` line.",
            "**Nothing matched** — check the Lookup column and Search field, try Match = Contains, and leave Source deck blank to search every deck.",
            "**Blank fields on cards** — a placeholder name in the field mapping doesn't exist for your format. Use **Detect from input** in Settings.",
            "**Note type not found** — create it in Settings > Note types, or choose another note type.",
            "**No sound** — Anki's text-to-speech needs a Japanese voice installed on your system.",
            "**Undo says there is nothing to undo** — only live syncs that changed something are kept, and each can be undone once.",
        ]),
    ]},
]

_INLINE = re.compile(r"(\*\*.+?\*\*|`[^`]+`)")


def parse_inline(text: str) -> list[tuple[str, str]]:
    """Split 'a **b** `c`' into [('a ', ''), ('b', 'b'), (' ', ''), ('c', 'code')]."""
    out: list[tuple[str, str]] = []
    for part in _INLINE.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            out.append((part[2:-2], "b"))
        elif part.startswith("`") and part.endswith("`") and len(part) > 2:
            out.append((part[1:-1], "code"))
        else:
            out.append((part, ""))
    return out

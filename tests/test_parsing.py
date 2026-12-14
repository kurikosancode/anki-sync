"""Run from the project folder:  python -m unittest discover tests
These only cover parsing/kana logic, so they don't need Tkinter or Anki."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from anki_sync.core.kana import reading_to_kana  # noqa: E402
from anki_sync.core.parsing import detect_input_format, parse_input_rows  # noqa: E402
from anki_sync.core.templating import format_field_value  # noqa: E402

TABLE = """| **Japanese** | **Reading** | **Meaning** | **Notes** |
| --- | --- | --- | --- |
| 池 | いけ (ike) | pond |  |
| やつ | yatsu | person / thing / guy | Casual |
"""

NUMBERED_MD = """#### 1. 畳 (*tatami*) — tatami mat

- **Part of speech:** Noun
- **Examples:**
    - 畳の部屋 (*tatami no heya*) — a tatami room

#### 2. 匂い / 臭い (*nioi*) — smell / scent / odor

- **Part of speech:** Noun
"""

BULLETS = """- **Honeypots:** Decoy systems to lure attackers.
- **Penetration Testing:** Authorized testing:
    1. Planning
    2. Scanning
"""


class ParsingTests(unittest.TestCase):
    def test_detects_formats(self):
        self.assertEqual(detect_input_format(TABLE), "table")
        self.assertEqual(detect_input_format(NUMBERED_MD), "numbered")
        self.assertEqual(detect_input_format(BULLETS), "bullets")

    def test_table_rows(self):
        _, rows = parse_input_rows(TABLE, "auto")
        self.assertEqual([r["word"] for r in rows], ["池", "やつ"])

    def test_numbered_markdown(self):
        _, rows = parse_input_rows(NUMBERED_MD, "auto")
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["term"], "畳")
        self.assertEqual(rows[0]["summary"], "tatami mat")
        self.assertEqual(rows[1]["term"], "匂い / 臭い")
        self.assertIn("tatami no heya", rows[0]["examples"])

    def test_bullets(self):
        _, rows = parse_input_rows(BULLETS, "auto")
        self.assertEqual([r["term"] for r in rows], ["Honeypots", "Penetration Testing"])
        self.assertIn("1. Planning", rows[1]["body"])

    def test_field_template(self):
        _, rows = parse_input_rows(TABLE, "table")
        self.assertEqual(format_field_value("{japanese}", rows[0]), "池")


class KanaTests(unittest.TestCase):
    def test_reading_to_kana(self):
        self.assertEqual(reading_to_kana("いけ (ike)", "池"), "いけ")
        self.assertEqual(reading_to_kana("yatsu", "やつ"), "やつ")
        self.assertEqual(reading_to_kana("beranda", "ベランダ"), "ベランダ")
        self.assertEqual(reading_to_kana("tamuro suru", "たむろする"), "たむろする")
        self.assertEqual(reading_to_kana("zen'in", "全員"), "ぜんいん")


if __name__ == "__main__":
    unittest.main()

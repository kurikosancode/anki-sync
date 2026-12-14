import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from anki_sync.core.cleanup import apply_cleanup, apply_contrast_mode  # noqa: E402
from anki_sync.core.constants import DEFAULT_CLEANUP_PATTERNS  # noqa: E402
from anki_sync.core.kana import apply_reading_mode  # noqa: E402
from anki_sync.core.parsing import detect_input_format, parse_input_rows  # noqa: E402

TABLE = """| **Japanese** | **Reading** | **Meaning** | **Notes** |
| --- | --- | --- | --- |
| 溜まる | たまる (tamaru) | to build up | Intransitive *(Corrected spelling from tamaru/kaipe)* |
| くつろぐ | kutsurogu | to relax | *(Corrected from kaipetkutsuroi)* |
| 本気 | ほんき (honki) | serious | *(Clarified: "honest" is usually 正直 shoujiki)* |
| 洋室 | ようしつ (youshitsu) | Western-style room | Contrast with 和室 (*washitsu* = tatami/Japanese room) |
"""

VS = """1. 本気 (ほんき / honki) vs. 正直 (しょうじき / shoujiki)

* 本気 (honki — serious / earnest / for real): About taking something seriously rather than joking around.
* 正直 (shoujiki — honest / truthful): Contrasts with lying or hiding the truth.

Examples:

* 本気で日本語を勉強している。 (Honki de nihongo o benkyou shite iru.) — I’m studying Japanese seriously / for real.
* 正直に言うと、よくわからない。 (Shoujiki ni iu to, yoku wakaranai.) — To be honest, I don’t really understand.

2. 匂い vs. 臭い (both can be read nioi)

* 匂い (nioi): Generally leans toward a pleasant, neutral, or appetizing scent.
* 臭い (nioi / kusai): Often leans toward a bad, unpleasant, or strong odor.

Examples:

* いい匂いがする！ (Ii nioi ga suru!) — That smells good!
* 変な臭い（nioi / kusai）がする。 (Hen na nioi / kusai ga suru.) — There’s a weird/bad smell.
"""


class CleanupTests(unittest.TestCase):
    def rows(self):
        _, rows = parse_input_rows(TABLE, "table")
        apply_cleanup(rows, DEFAULT_CLEANUP_PATTERNS)
        return {r["word"]: r for r in rows}

    def test_removes_corrected_and_clarified(self):
        rows = self.rows()
        self.assertEqual(rows["溜まる"]["notes"], "Intransitive")
        self.assertEqual(rows["くつろぐ"]["notes"], "")
        self.assertEqual(rows["本気"]["notes"], "")
        self.assertEqual(rows["くつろぐ"]["_columns"][3], "")
        self.assertEqual(rows["くつろぐ"]["_by_header"]["Notes"], "")

    def test_keeps_useful_notes(self):
        self.assertIn("Contrast with 和室", self.rows()["洋室"]["notes"])

    def test_invalid_pattern_is_reported_not_fatal(self):
        _, rows = parse_input_rows(TABLE, "table")
        bad = apply_cleanup(rows, ["(unclosed", DEFAULT_CLEANUP_PATTERNS[0]])
        self.assertEqual(bad, ["(unclosed"])
        self.assertEqual(rows[0]["notes"], "Intransitive")


class ContrastTests(unittest.TestCase):
    def setUp(self):
        self.fmt, self.rows = parse_input_rows(VS, "auto")
        self.by_term = {r["term"]: r for r in self.rows}

    def test_detected_as_numbered(self):
        self.assertEqual(detect_input_format(VS), "numbered")
        self.assertEqual(self.fmt, "numbered")

    def test_word_and_comparison_rows(self):
        self.assertEqual(
            [r["term"] for r in self.rows],
            ["本気", "正直", "本気 vs. 正直", "匂い", "臭い", "匂い vs. 臭い"],
        )
        kinds = [r["_kind"] for r in self.rows]
        self.assertEqual(kinds, ["word", "word", "comparison"] * 2)

    def test_reading_and_meaning(self):
        honki = self.by_term["本気"]
        self.assertEqual(honki["reading"], "ほんき")
        self.assertEqual(honki["meaning"], "serious / earnest / for real")
        self.assertIn("About taking something seriously", honki["body"])

    def test_examples_go_to_the_right_word(self):
        self.assertIn("本気で日本語", self.by_term["本気"]["examples"])
        self.assertNotIn("正直に言うと", self.by_term["本気"]["examples"])
        self.assertIn("正直に言うと", self.by_term["正直"]["examples"])
        self.assertIn("いい匂い", self.by_term["匂い"]["examples"])
        self.assertIn("変な臭い", self.by_term["臭い"]["examples"])
        self.assertNotIn("いい匂い", self.by_term["臭い"]["examples"])

    def test_comparison_row_has_everything_and_a_tag(self):
        cmp_row = self.by_term["本気 vs. 正直"]
        self.assertEqual(cmp_row["_tags"], ["contrast"])
        for text in ("honest / truthful", "本気で日本語", "正直に言うと"):
            self.assertIn(text, cmp_row["body"])
        self.assertIn("both can be read nioi", self.by_term["匂い vs. 臭い"]["body"])

    def test_kana_only_readings(self):
        apply_reading_mode(self.rows, "kana_only")
        self.assertEqual(self.by_term["匂い"]["reading"], "におい")
        self.assertEqual(self.by_term["臭い"]["reading"], "におい / くさい")

    def test_modes(self):
        self.assertEqual(len(apply_contrast_mode(self.rows, "both")), 6)
        self.assertEqual([r["term"] for r in apply_contrast_mode(self.rows, "words")], ["本気", "正直", "匂い", "臭い"])
        self.assertEqual([r["term"] for r in apply_contrast_mode(self.rows, "comparison")],
                         ["本気 vs. 正直", "匂い vs. 臭い"])

    def test_plain_entries_unaffected_by_mode(self):
        _, rows = parse_input_rows(TABLE, "table")
        self.assertEqual(len(apply_contrast_mode(rows, "comparison")), len(rows))
        self.assertEqual(len(apply_contrast_mode(rows, "words")), len(rows))


if __name__ == "__main__":
    unittest.main()

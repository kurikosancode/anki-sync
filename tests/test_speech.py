import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from anki_sync.core.speech import example_speech_text, speech_text  # noqa: E402


class SpeechTests(unittest.TestCase):
    def test_kana_reading_is_spoken(self):
        self.assertEqual(speech_text({"word": "池", "reading": "いけ (ike)"}), "いけ")

    def test_romaji_reading_is_converted(self):
        self.assertEqual(speech_text({"word": "やつ", "reading": "yatsu"}), "やつ")

    def test_first_reading_only(self):
        self.assertEqual(speech_text({"word": "臭い", "reading": "におい / くさい"}), "におい")

    def test_word_used_when_there_is_no_reading(self):
        self.assertEqual(speech_text({"word": "匂い / 臭い", "reading": ""}), "匂い")

    def test_tilde_removed(self):
        self.assertEqual(speech_text({"word": "〜ら", "reading": "ra"}), "ら")

    def test_nothing_for_english_terms_or_comparisons(self):
        self.assertEqual(speech_text({"word": "Honeypots", "reading": ""}), "")
        self.assertEqual(speech_text({"word": "本気 vs. 正直", "reading": "", "_kind": "comparison"}), "")

    def test_example_speech_keeps_only_the_japanese(self):
        row = {"examples": "畳の部屋 (<i>tatami no heya</i>) — a tatami room<br>"
                           "変な臭い（nioi / kusai）がする。 (<i>Hen na nioi</i>) — a weird smell"}
        self.assertEqual(example_speech_text(row), "畳の部屋 変な臭いがする。")

    def test_example_speech_limit_and_empty(self):
        row = {"examples": "<br>".join(f"文{i} (x) — y" for i in range(5))}
        self.assertEqual(len(example_speech_text(row, limit=2).split()), 2)
        self.assertEqual(example_speech_text({}), "")


if __name__ == "__main__":
    unittest.main()

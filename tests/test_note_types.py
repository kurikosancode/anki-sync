import os
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

from anki_sync.core.constants import BUILTIN_PROFILES  # noqa: E402
from anki_sync.core.engine import SyncEngine, SyncOptions  # noqa: E402
from fake_anki import FakeAnki  # noqa: E402
from anki_sync.core.kana import apply_reading_mode  # noqa: E402
from anki_sync.core.note_types import (JAPANESE_GRAMMAR, JAPANESE_VOCAB, NOTE_TYPES, build_model_payload,  # noqa: E402
                        create_note_type, flag_templates)
from anki_sync.core.parsing import parse_input_rows  # noqa: E402

TAG = re.compile(r"\{\{([#^/]?)(?:tts [^:}]+:)?([^}:]+)\}\}")

NUMBERED = """#### 1. 畳 (*tatami*) — tatami mat

- **Part of speech:** Noun
- **Nuance:** Traditional woven rush-grass floor mat.
- **Examples:**
    - 畳の部屋 (*tatami no heya*) — a tatami room
    - 畳に座る (*tatami ni suwaru*) — to sit on the tatami

### 1. 〜ら (*-ra*)

- **Meaning:** Casual plural marker / group suffix
- **Structure:** **Pronoun / Person noun + ら** (e.g., 彼ら *karera* = they)
- **Nuance:** Casual/colloquial.
- **Examples:**
    - 彼らは来た。 (*Karera wa kita.*) — They came.
"""


class TemplateTests(unittest.TestCase):
    def test_templates_only_use_real_fields(self):
        for defn in NOTE_TYPES.values():
            for tts in (True, False):
                for card in defn.templates(tts):
                    for side in ("Front", "Back"):
                        for _kind, name in TAG.findall(card[side]):
                            if name != "FrontSide":
                                self.assertIn(name, defn.fields, f"{defn.name}/{card['Name']}/{side}: {name}")

    def test_every_front_uses_a_field(self):
        for defn in NOTE_TYPES.values():
            for card in defn.templates(True):
                names = [n for _k, n in TAG.findall(card["Front"])]
                self.assertTrue(names, f"{defn.name}/{card['Name']} front has no field")

    def test_optional_cards_depend_on_their_flag(self):
        cards = {c["Name"]: c for c in JAPANESE_VOCAB.templates(True)}
        self.assertIn("{{#AddReverse}}", cards["Reverse"]["Front"])
        self.assertIn("{{#AddReadingCard}}", cards["Reading"]["Front"])
        self.assertNotIn("{{#Add", cards["Recognition"]["Front"])

    def test_tts_can_be_left_out(self):
        for defn in NOTE_TYPES.values():
            self.assertTrue(any("tts" in c["Back"] or "tts" in c["Front"] for c in defn.templates(True)))
            self.assertFalse(any("tts" in c["Back"] or "tts" in c["Front"] for c in defn.templates(False)))
        self.assertEqual([c["Name"] for c in JAPANESE_VOCAB.templates(False)], ["Recognition", "Reverse"])


class CreateTests(unittest.TestCase):
    def test_payload_shape(self):
        p = build_model_payload(JAPANESE_VOCAB)
        self.assertEqual(p["modelName"], "Japanese Vocab")
        self.assertEqual(p["inOrderFields"][0], "Expression")
        self.assertFalse(p["isCloze"])
        self.assertEqual({"Name", "Front", "Back"}, set(p["cardTemplates"][0]))

    def test_create_once(self):
        anki = FakeAnki()
        self.assertTrue(create_note_type(anki, JAPANESE_VOCAB))
        self.assertIn("Japanese Vocab", anki.models)
        self.assertFalse(create_note_type(anki, JAPANESE_VOCAB))  # already there: unchanged
        self.assertEqual(len(anki.created_models["Japanese Vocab"]["cardTemplates"]), 3)


class MappingTests(unittest.TestCase):
    def test_suggested_mappings_use_real_fields(self):
        for defn in NOTE_TYPES.values():
            for mapping in defn.suggested.values():
                self.assertTrue(set(mapping) <= set(defn.fields))
            self.assertFalse(set(defn.mapping_fields()) & set(defn.flag_fields.values()))

    def test_builtin_profiles_match_the_suggestions(self):
        table = BUILTIN_PROFILES["Japanese Vocab - Table"]
        words = BUILTIN_PROFILES["Japanese Vocab - Words & Contrasts"]
        grammar = BUILTIN_PROFILES["Japanese Grammar - Patterns"]
        self.assertEqual(table["field_mapping"], JAPANESE_VOCAB.mapping_for("table"))
        self.assertEqual(words["field_mapping"], JAPANESE_VOCAB.mapping_for("numbered"))
        self.assertEqual(grammar["field_mapping"], JAPANESE_GRAMMAR.mapping_for("numbered"))
        for prof in (table, words, grammar):
            self.assertIn(prof["note_type"], NOTE_TYPES)

    def test_flag_templates(self):
        self.assertEqual(flag_templates("Japanese Vocab", {"add_reverse": True}), {"AddReverse": "y"})
        self.assertEqual(flag_templates("Japanese Vocab", {"add_reverse": True, "add_reading_card": True}),
                         {"AddReverse": "y", "AddReadingCard": "y"})
        self.assertEqual(flag_templates("Japanese Grammar", {"add_reading_card": True}), {})
        self.assertEqual(flag_templates("Basic", {"add_reverse": True}), {})


class EndToEndTests(unittest.TestCase):
    def sync(self, profile_name, flags=None):
        prof = BUILTIN_PROFILES[profile_name]
        anki = FakeAnki()
        create_note_type(anki, NOTE_TYPES[prof["note_type"]])
        _, rows = parse_input_rows(NUMBERED, "numbered")
        apply_reading_mode(rows, prof["reading_mode"])
        for i, r in enumerate(rows):
            r["_ridx"] = i
        templates = dict(prof["field_mapping"])
        templates.update(flag_templates(prof["note_type"], flags or {}))
        opts = SyncOptions(sync_mode="add_only", target_deck=prof["target_deck"], note_type=prof["note_type"],
                           lookup_column=prof["lookup_column"], field_templates=templates, elsewhere_action="create")
        res = SyncEngine(anki, opts, lambda *e: None, lambda: False).run(rows)
        return anki, res

    def test_words_profile_fills_the_fields(self):
        anki, res = self.sync("Japanese Vocab - Words & Contrasts")
        self.assertEqual(res.errors, 0)
        note = next(n for n in anki.notes.values() if n["fields"]["Expression"]["value"] == "畳")
        f = {k: v["value"] for k, v in note["fields"].items()}
        self.assertEqual(f["Reading"], "たたみ")
        self.assertEqual(f["Meaning"], "tatami mat")
        self.assertEqual(f["Notes"], "Noun<br>Traditional woven rush-grass floor mat.")
        self.assertEqual(f["Speech"], "たたみ")
        self.assertEqual(f["ExampleSpeech"], "畳の部屋 畳に座る")
        self.assertEqual(f["AddReverse"], "")  # optional cards are off by default

    def test_flags_switch_on_the_optional_cards(self):
        anki, _ = self.sync("Japanese Vocab - Words & Contrasts", {"add_reverse": True, "add_reading_card": True})
        note = next(n for n in anki.notes.values() if n["fields"]["Expression"]["value"] == "畳")
        self.assertEqual(note["fields"]["AddReverse"]["value"], "y")
        self.assertEqual(note["fields"]["AddReadingCard"]["value"], "y")

    def test_grammar_profile(self):
        anki, res = self.sync("Japanese Grammar - Patterns")
        self.assertEqual(res.errors, 0)
        note = next(n for n in anki.notes.values() if n["fields"]["Pattern"]["value"] == "〜ら")
        f = {k: v["value"] for k, v in note["fields"].items()}
        self.assertEqual(f["Meaning"], "Casual plural marker / group suffix")
        self.assertIn("<b>Pronoun / Person noun + ら</b>", f["Structure"])
        self.assertEqual(f["ExampleSpeech"], "彼らは来た。")

    def test_missing_note_type_gives_a_clear_error(self):
        anki = FakeAnki()  # Japanese Vocab was never created
        opts = SyncOptions(sync_mode="add_only", note_type="Japanese Vocab", field_templates={"Expression": "{term}"},
                           elsewhere_action="create")
        row = {"word": "x", "term": "x", "reading": "", "meaning": "", "notes": "", "body": "", "summary": "",
               "_columns": [], "_by_header": {}, "_ridx": 0}
        res = SyncEngine(anki, opts, lambda *e: None, lambda: False).run([row])
        self.assertEqual((res.created, res.errors), (0, 1))


if __name__ == "__main__":
    unittest.main()

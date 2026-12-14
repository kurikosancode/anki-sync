import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

from anki_sync.core.constants import BUILTIN_PROFILES, DEFAULT_CONFIG  # noqa: E402
from fake_anki import FakeAnki  # noqa: E402
from anki_sync.core.grouping import apply_groups, describe, find_groups  # noqa: E402
from anki_sync.core.note_types import JAPANESE_GRAMMAR, JAPANESE_VOCAB, create_note_type  # noqa: E402
from anki_sync.core.options import build_options  # noqa: E402
from anki_sync.core.page_engine import PagePlanItem, run_page_sync  # noqa: E402
from page_fixture import PAGE  # noqa: E402
from anki_sync.core.pipeline import rows_from_text  # noqa: E402
from anki_sync.core.preview import build_browser_page, cards_for_note, html_to_segments, render_template  # noqa: E402
from anki_sync.core.rowfilter import row_matches  # noqa: E402
from anki_sync.core.sections import match_rule, normalize_title, split_sections  # noqa: E402
from anki_sync.core.templating import format_field_value  # noqa: E402


class RowFilterTests(unittest.TestCase):
    row = {"term": "池", "reading": "いけ (ike)", "meaning": "pond", "notes": "<i>small</i> water"}

    def test_matching(self):
        for q in ("", "池", "ike", "POND", "pond small", "water いけ"):
            self.assertTrue(row_matches(self.row, q), q)
        for q in ("river", "池 river"):
            self.assertFalse(row_matches(self.row, q), q)


class SectionTests(unittest.TestCase):
    def setUp(self):
        self.sections = split_sections(PAGE)
        self.by_title = {s.title: s for s in self.sections}

    def test_titles_in_order(self):
        titles = [s.title for s in self.sections]
        self.assertEqual(titles[1:5], ["📚 What I Learned", "📝 Vocabulary & Kanji",
                                       "Directly Studied Words (In-Depth)", "📖 Grammar & Sentence Patterns"])

    def test_numbered_entries_stay_inside_their_section(self):
        words = self.by_title["Directly Studied Words (In-Depth)"].text
        self.assertIn("#### 1. 畳", words)
        self.assertIn("#### 2. 絶対", words)
        grammar = self.by_title["📖 Grammar & Sentence Patterns"].text
        self.assertIn("### 1. 〜ら", grammar)
        self.assertIn("### 2. 〜ていく", grammar)
        self.assertNotIn("My Understanding", grammar)

    def test_vocab_section_has_only_the_table(self):
        text = self.by_title["📝 Vocabulary & Kanji"].text
        self.assertIn("| 池 |", text)
        self.assertNotIn("畳", text)

    def test_rules(self):
        rules = BUILTIN_PROFILES["Japanese - Whole Page"]["page_rules"]
        self.assertEqual(normalize_title("📝 Vocabulary & Kanji"), "vocabulary & kanji")
        self.assertEqual(match_rule("📝 Vocabulary & Kanji", rules), "Japanese Vocab - Table")
        self.assertEqual(match_rule("Directly Studied Words (In-Depth)", rules), "Japanese Vocab - Words & Contrasts")
        self.assertEqual(match_rule("📖 Grammar & Sentence Patterns", rules), "Japanese Grammar - Patterns")
        self.assertIsNone(match_rule("🧠 My Understanding", rules))
        self.assertEqual(match_rule("Anything", [{"match": "re:^any", "profile": "X"}]), "X")
        self.assertEqual(match_rule("Skip me", [{"match": "skip", "profile": ""}]), "")


class GroupingTests(unittest.TestCase):
    def rows(self, **settings):
        s = {**BUILTIN_PROFILES["Japanese Vocab - Table"], **settings}
        _, rows, _ = rows_from_text(self.text, s)
        return rows

    text = ("| **Japanese** | **Reading** | **Meaning** | **Notes** |\n| --- | --- | --- | --- |\n"
            "| 犯人 | はんにん | culprit |  |\n| 貴人 | きじん | noble |  |\n| 主人公 | しゅじんこう | hero |  |\n"
            "| 絶交 | ぜっこう | break up |  |\n| 絶対 | ぜったい | absolutely |  |\n"
            "| 匂い | におい | smell |  |\n| 臭い | におい / くさい | stinky |  |\n| 池 | いけ | pond |  |\n")

    def test_same_kanji_and_same_sound(self):
        rows = self.rows()
        groups = find_groups(rows, skip_kanji="")
        found = {g.id: [rows[i]["term"] for i in g.members] for g in groups}
        self.assertEqual(found["kanji:人"], ["犯人", "貴人", "主人公"])
        self.assertEqual(found["kanji:絶"], ["絶交", "絶対"])
        self.assertEqual(found["sound:におい"], ["匂い", "臭い"])
        self.assertNotIn("kanji:池", found)

    def test_common_kanji_are_skipped_by_default_list(self):
        rows = self.rows()
        ids = {g.id for g in find_groups(rows, skip_kanji=DEFAULT_CONFIG["group_skip_kanji"])}
        self.assertNotIn("kanji:人", ids)
        self.assertIn("kanji:絶", ids)

    def test_group_size_cap(self):
        rows = self.rows()
        ids = {g.id for g in find_groups(rows, skip_kanji="", max_size=2)}
        self.assertNotIn("kanji:人", ids)  # 3 words > cap

    def test_switches(self):
        rows = self.rows()
        self.assertEqual({g.kind for g in find_groups(rows, same_sound=False, skip_kanji="")}, {"kanji"})
        self.assertEqual({g.kind for g in find_groups(rows, same_kanji=False)}, {"sound"})

    def test_apply_writes_related_and_tags(self):
        rows = self.rows()
        groups = find_groups(rows, skip_kanji="")
        apply_groups(rows, groups)
        zekkou = next(r for r in rows if r["term"] == "絶交")
        self.assertIn("<b>Same kanji 絶:</b> 絶対 (ぜったい)", zekkou["related"])
        self.assertIn("kanji::絶", zekkou["_tags"])
        ike = next(r for r in rows if r["term"] == "池")
        self.assertNotIn("related", ike)

    def test_turned_off_groups_and_options(self):
        rows = self.rows()
        groups = find_groups(rows, skip_kanji="")
        apply_groups(rows, groups, off={"kanji:絶"}, to_tags=False)
        zekkou = next(r for r in rows if r["term"] == "絶交")
        self.assertNotIn("related", zekkou)
        hannin = next(r for r in rows if r["term"] == "犯人")
        self.assertIn("related", hannin)
        self.assertNotIn("_tags", hannin)
        self.assertEqual(describe(groups[0], rows).split(":")[0].split()[0], "Same")

    def test_off_by_default_in_the_pipeline(self):
        rows = self.rows()
        self.assertFalse(any("related" in r for r in rows))
        rows_on = self.rows(grouping_enabled=True, group_skip_kanji="")
        self.assertTrue(any("related" in r for r in rows_on))
        self.assertEqual(format_field_value("{related}", next(r for r in rows_on if r["term"] == "絶交")),
                         next(r for r in rows_on if r["term"] == "絶交")["related"])


class PreviewTests(unittest.TestCase):
    fields = {"Expression": "畳", "Reading": "たたみ", "Meaning": "tatami mat", "Notes": "", "Examples": "",
              "Related": "", "Speech": "たたみ", "ExampleSpeech": "", "AddReverse": "", "AddReadingCard": ""}

    def test_conditionals_and_filters(self):
        html, used = render_template("{{#Notes}}N:{{Notes}}{{/Notes}}{{^Notes}}none{{/Notes}} {{tts ja_JP:Speech}} {{text:Meaning}}",
                                     self.fields)
        self.assertEqual(html, "none 🔊 tatami mat")
        self.assertTrue(used)

    def test_front_side_and_unknown_field(self):
        html, _ = render_template("{{FrontSide}}|{{Nope}}", self.fields, front_side="F")
        self.assertEqual(html, "F|[unknown field: Nope]")

    def test_cards_generated_follow_the_flags(self):
        templates = JAPANESE_VOCAB.templates(True)
        self.assertEqual([c["name"] for c in cards_for_note(templates, self.fields)], ["Recognition"])
        both = {**self.fields, "AddReverse": "y", "AddReadingCard": "y"}
        self.assertEqual([c["name"] for c in cards_for_note(templates, both)], ["Recognition", "Reverse", "Reading"])
        no_meaning = {**both, "Meaning": ""}
        self.assertNotIn("Reverse", [c["name"] for c in cards_for_note(templates, no_meaning)])
        no_speech = {**both, "Speech": ""}
        self.assertNotIn("Reading", [c["name"] for c in cards_for_note(templates, no_speech)])

    def test_back_contains_front_and_fields(self):
        card = cards_for_note(JAPANESE_VOCAB.templates(True), self.fields)[0]
        self.assertIn("畳", card["front"])
        self.assertIn("畳", card["back"])
        self.assertIn("tatami mat", card["back"])
        self.assertIn("🔊", card["back"])

    def test_segments_for_the_text_view(self):
        segs = html_to_segments('<div class="expr">畳</div><hr id="answer"><b>Bold</b> and <i>it</i><br>next &amp; last')
        text = "".join(s for s, _ in segs)
        self.assertIn("畳", text)
        self.assertIn("next & last", text)
        styles = {s: tags for s, tags in segs}
        self.assertIn("expr", styles["畳"])
        self.assertIn("bold", styles["Bold"])
        self.assertIn("italic", styles["it"])

    def test_browser_page(self):
        cards = cards_for_note(JAPANESE_GRAMMAR.templates(True), {"Pattern": "〜ら", "Meaning": "plural", "Structure": "",
                                                                  "Nuance": "", "Examples": "", "ExampleSpeech": "",
                                                                  "Notes": "", "AddReverse": ""})
        page = build_browser_page(cards, ".card{color:red}", "t")
        self.assertIn("〜ら", page)
        self.assertIn(".card{color:red}", page)
        self.assertTrue(page.startswith("<!DOCTYPE html>"))


class OptionsTests(unittest.TestCase):
    def test_builtin_profile_options(self):
        o = build_options(BUILTIN_PROFILES["Japanese Grammar - Patterns"], dry_run=True, tag_context={"month": "2026-12"})
        self.assertEqual((o.sync_mode, o.target_deck, o.note_type), ("add_only", "Japanese::Grammar", "Japanese Grammar"))
        self.assertTrue(o.dry_run)
        self.assertEqual(o.new_tags, ["from_notion", "japanese", "grammar"])
        self.assertEqual(o.field_templates["Pattern"], "{term}")
        self.assertEqual(o.tag_context, {"month": "2026-12"})

    def test_flags_and_defaults(self):
        o = build_options({"note_type": "Japanese Vocab", "add_reverse": True, "max_moves": "x"})
        self.assertEqual(o.field_templates["AddReverse"], "y")
        self.assertEqual(o.max_moves, 0)
        self.assertEqual(o.elsewhere_action, "auto")


class PageSyncTests(unittest.TestCase):
    def plan(self, rules=None):
        rules = rules if rules is not None else BUILTIN_PROFILES["Japanese - Whole Page"]["page_rules"]
        plan = []
        for sec in split_sections(PAGE):
            profile = match_rule(sec.title, rules)
            if profile:
                plan.append(PagePlanItem(sec.title, sec.text, profile, BUILTIN_PROFILES[profile]))
        return plan

    def anki(self):
        a = FakeAnki()
        create_note_type(a, JAPANESE_VOCAB)
        create_note_type(a, JAPANESE_GRAMMAR)
        return a

    def test_only_sections_with_rules_are_planned(self):
        titles = [p.title for p in self.plan()]
        self.assertEqual(titles, ["📝 Vocabulary & Kanji", "Directly Studied Words (In-Depth)",
                                  "📖 Grammar & Sentence Patterns"])

    def test_page_sync_routes_each_section(self):
        anki = self.anki()
        events = []
        res = run_page_sync(anki, self.plan(), False, {"month": "2026-12"}, lambda *e: events.append(e), lambda: False)
        self.assertEqual(res.errors, 0)
        by_deck = {}
        for n in anki.notes.values():
            deck = anki.cards[n["cards"][0]]["deckName"]
            by_deck.setdefault((deck, n["modelName"]), []).append(
                next(iter(n["fields"].values()))["value"])
        self.assertEqual(sorted(by_deck[("Learned", "Japanese Vocab")]),
                         sorted(["池", "やつ", "溜まる", "犯人", "貴人", "主人公", "ベランダ", "畳", "絶対"]))
        self.assertEqual(sorted(by_deck[("Japanese::Grammar", "Japanese Grammar")]), ["〜ていく", "〜ら"])
        self.assertEqual(res.created, 11)
        self.assertTrue(any("--- Section" in e[1] for e in events if e[0] == "log"))
        self.assertTrue(any(e[0] == "row_status" for e in events))

    def test_corrected_notes_are_removed_in_page_sync(self):
        anki = self.anki()
        run_page_sync(anki, self.plan(), False, {}, lambda *e: None, lambda: False)
        note = next(n for n in anki.notes.values()
                    if n["modelName"] == "Japanese Vocab" and n["fields"]["Expression"]["value"] == "溜まる")
        self.assertEqual(note["fields"]["Notes"]["value"], "Intransitive")

    def test_history_aggregates_and_undo_works(self):
        from anki_sync.core.history import make_record, undo_record
        from anki_sync.core.options import build_options as bo
        anki = self.anki()
        before = anki.snapshot()
        res = run_page_sync(anki, self.plan(), False, {}, lambda *e: None, lambda: False)
        self.assertEqual({r["section"] for r in res.rows},
                         {"📝 Vocabulary & Kanji", "Directly Studied Words (In-Depth)", "📖 Grammar & Sentence Patterns"})
        rec = make_record(bo({}, False), res, "Japanese - Whole Page")
        undo_record(anki, rec)
        self.assertEqual(anki.snapshot(), before)

    def test_dry_run_and_stop(self):
        anki = self.anki()
        before = anki.snapshot()
        res = run_page_sync(anki, self.plan(), True, {}, lambda *e: None, lambda: False)
        self.assertEqual(anki.snapshot(), before)
        self.assertEqual(res.created, 11)
        stopped = run_page_sync(self.anki(), self.plan(), False, {}, lambda *e: None, lambda: True)
        self.assertTrue(stopped.stopped)
        self.assertEqual(stopped.created, 0)

    def test_ignored_rule_and_bad_profile_settings(self):
        rules = [{"match": "vocabulary", "profile": ""}] + BUILTIN_PROFILES["Japanese - Whole Page"]["page_rules"]
        self.assertEqual([p.title for p in self.plan(rules)][0], "Directly Studied Words (In-Depth)")


if __name__ == "__main__":
    unittest.main()

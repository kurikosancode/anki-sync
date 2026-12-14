import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

from anki_sync.core.constants import BUILTIN_PROFILES  # noqa: E402
from fake_anki import FakeAnki  # noqa: E402
from anki_sync.core.history import make_record, undo_record  # noqa: E402
from anki_sync.core.note_types import JAPANESE_GRAMMAR, JAPANESE_VOCAB, create_note_type  # noqa: E402
from anki_sync.core.options import build_options  # noqa: E402
from anki_sync.core.page_engine import PagePlanItem, find_overlaps, run_page_sync  # noqa: E402
from page_fixture import PAGE  # noqa: E402
from anki_sync.core.sections import match_rule_index, split_sections  # noqa: E402

# the table now also lists 畳, which is one of the deliberately studied words
PAGE_OVERLAP = PAGE.replace("| ベランダ | beranda | balcony |  |",
                            "| ベランダ | beranda | balcony |  |\n| 畳 | たたみ (tatami) | mat |  |")

FOCUSED = BUILTIN_PROFILES["Japanese - Whole Page (focused first)"]["page_rules"]
TABLE_FIRST = BUILTIN_PROFILES["Japanese - Whole Page"]["page_rules"]


def make_plan(rules, page=PAGE_OVERLAP, only=None):
    plan = []
    for sec in split_sections(page):
        profile, rank = match_rule_index(sec.title, rules)
        if profile and (only is None or only in sec.title.lower()):
            plan.append(PagePlanItem(sec.title, sec.text, profile, BUILTIN_PROFILES[profile], rank))
    return plan


def make_anki():
    a = FakeAnki()
    create_note_type(a, JAPANESE_VOCAB)
    create_note_type(a, JAPANESE_GRAMMAR)
    return a


def run(anki, plan, dry=False):
    events = []
    res = run_page_sync(anki, plan, dry, {}, lambda *e: events.append(e), lambda: False)
    return res, [e[1] for e in events if e[0] == "log"]


def tatami_notes(anki):
    return [{k: v["value"] for k, v in n["fields"].items()} for n in anki.notes.values()
            if n["modelName"] == "Japanese Vocab" and n["fields"]["Expression"]["value"] == "畳"]


class PriorityTests(unittest.TestCase):
    def test_focused_word_wins_when_its_rule_is_first(self):
        anki = make_anki()
        res, log = run(anki, make_plan(FOCUSED))
        notes = tatami_notes(anki)
        self.assertEqual(len(notes), 1)
        self.assertEqual(notes[0]["Meaning"], "tatami mat")
        self.assertIn("Noun", notes[0]["Notes"])
        self.assertIn("畳の部屋", notes[0]["Examples"])
        self.assertTrue(any("[SKIP]   畳 in '📝 Vocabulary & Kanji' (also in 'Directly Studied Words (In-Depth)', "
                            "which has priority)" == line for line in log))
        self.assertEqual(res.errors, 0)

    def test_table_wins_with_the_old_order(self):
        anki = make_anki()
        run(anki, make_plan(TABLE_FIRST))
        notes = tatami_notes(anki)
        self.assertEqual(len(notes), 1)
        self.assertEqual(notes[0]["Meaning"], "mat")

    def test_ties_keep_the_order_on_the_page(self):
        anki = make_anki()
        plan = make_plan(FOCUSED)
        for item in plan:
            item.priority = 0
        run(anki, plan)
        self.assertEqual(tatami_notes(anki)[0]["Meaning"], "mat")  # the table comes first on the page

    def test_dry_run_matches_live_run(self):
        res_dry, log_dry = run(make_anki(), make_plan(FOCUSED), dry=True)
        res_live, log_live = run(make_anki(), make_plan(FOCUSED), dry=False)
        self.assertEqual((res_dry.created, res_dry.skipped), (res_live.created, res_live.skipped))
        self.assertEqual([l for l in log_dry if l.startswith("[SKIP]")], [l for l in log_live if l.startswith("[SKIP]")])

    def test_counts_and_report_rows(self):
        res, _ = run(make_anki(), make_plan(FOCUSED))
        self.assertEqual(res.created, 11)  # 8 table rows + 2 words + 2 patterns = 12, minus the repeated 畳
        self.assertEqual(res.skipped, 1)
        skipped = [r for r in res.rows if r["kind"] == "skip"]
        self.assertEqual(len(skipped), 1)
        self.assertEqual(skipped[0]["section"], "📝 Vocabulary & Kanji")
        self.assertEqual([r["idx"] for r in res.rows], list(range(1, len(res.rows) + 1)))


class ExistingNoteTests(unittest.TestCase):
    def test_focused_entry_replaces_an_older_table_note(self):
        anki = make_anki()
        run(anki, make_plan(TABLE_FIRST, only="vocabulary"))          # an earlier table-only sync made 畳 as "mat"
        self.assertEqual(tatami_notes(anki)[0]["Meaning"], "mat")
        before = anki.snapshot()
        res, _ = run(anki, make_plan(FOCUSED))
        notes = tatami_notes(anki)
        self.assertEqual(len(notes), 1)
        self.assertEqual(notes[0]["Meaning"], "tatami mat")
        self.assertIn("畳の部屋", notes[0]["Examples"])
        self.assertEqual(notes[0]["Expression"], "畳")
        self.assertGreaterEqual(res.updated, 1)
        rec = make_record(build_options({}, False), res, "focused")
        undo_record(anki, rec)
        self.assertEqual(tatami_notes(anki)[0]["Meaning"], "mat")   # undo restores the old text
        self.assertEqual(anki.snapshot(), before)

    def test_table_entry_never_overwrites_a_focused_note(self):
        anki = make_anki()
        run(anki, make_plan(FOCUSED))                                  # focused note exists
        run(anki, make_plan(TABLE_FIRST, only="vocabulary"))          # then a table-only sync with 畳 = "mat"
        self.assertEqual(tatami_notes(anki)[0]["Meaning"], "tatami mat")   # the table profile only fills blanks


class OverlapTests(unittest.TestCase):
    def row(self, term, **extra):
        return {"term": term, "word": term, **extra}

    def test_higher_section_keeps_the_word(self):
        found = find_overlaps([("A", [self.row("畳"), self.row("池")]), ("B", [self.row("畳"), self.row("犬")])])
        self.assertEqual(found[0], [])
        self.assertEqual([(r["term"], owner) for r, owner in found[1]], [("畳", "A")])

    def test_comparison_rows_and_repeats_are_left_alone(self):
        found = find_overlaps([
            ("A", [self.row("本気 vs. 正直", _kind="comparison")]),
            ("B", [self.row("本気 vs. 正直", _kind="comparison"), self.row("池"), self.row("池")]),
        ])
        self.assertEqual(found, [[], []])

    def test_slash_variants_use_the_first_word(self):
        found = find_overlaps([("A", [self.row("匂い / 臭い")]), ("B", [self.row("匂い")])])
        self.assertEqual(len(found[1]), 1)

    def test_empty_words_ignored(self):
        self.assertEqual(find_overlaps([("A", [self.row("")]), ("B", [self.row("")])]), [[], []])


class RuleTests(unittest.TestCase):
    def test_rule_index_is_the_priority(self):
        self.assertEqual(match_rule_index("Directly Studied Words", FOCUSED), ("Japanese Vocab - Focused Words", 0))
        self.assertEqual(match_rule_index("📝 Vocabulary & Kanji", FOCUSED)[1], 2)
        self.assertEqual(match_rule_index("📝 Vocabulary & Kanji", TABLE_FIRST)[1], 0)
        self.assertEqual(match_rule_index("Unmatched", FOCUSED), (None, None))

    def test_profile_copies(self):
        focused = BUILTIN_PROFILES["Japanese Vocab - Focused Words"]
        words = BUILTIN_PROFILES["Japanese Vocab - Words & Contrasts"]
        self.assertEqual(focused["update_mode"], "overwrite")
        self.assertEqual(focused["field_mapping"], words["field_mapping"])
        self.assertIn("Meaning", focused["update_overwrite_fields"])
        self.assertNotIn("Expression", focused["update_overwrite_fields"])
        self.assertNotIn("update_mode", words)                 # the original profile is unchanged
        self.assertEqual([r["match"] for r in TABLE_FIRST], ["vocabulary", "directly studied", "grammar"])
        for rule in FOCUSED:
            self.assertIn(rule["profile"], BUILTIN_PROFILES)


if __name__ == "__main__":
    unittest.main()

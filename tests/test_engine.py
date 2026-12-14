import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

from anki_sync.core.engine import SyncEngine, SyncOptions  # noqa: E402
from fake_anki import FakeAnki  # noqa: E402
from anki_sync.core.parsing import parse_input_rows  # noqa: E402

TEXT = """| **Japanese** | **Reading** | **Meaning** | **Notes** |
| --- | --- | --- | --- |
| 池 | いけ (ike) | pond |  |
| やつ | yatsu | guy | casual |
| 逃げる | にげる (nigeru) | to escape |  |
| 池 | いけ (ike) | pond |  |
| 全員 | ぜんいん (zen'in) | everyone |  |
| 飛ぶ | とぶ (tobu) | to fly |  |
"""


def make_anki():
    return FakeAnki([
        ("N4", {"Front": "池", "Back": "pond"}, []),
        ("N4", {"Front": "にげる", "Back": "escape"}, []),
        ("Learned", {"Front": "全員", "Back": "all"}, []),
        ("N4", {"Front": "飛ぶ", "Back": "fly"}, []),
        ("N4", {"Front": "飛ぶ", "Back": "fly 2"}, []),
    ])


def run(opts, rows=None, anki=None):
    anki = anki or make_anki()
    events = []
    if rows is None:
        _, rows = parse_input_rows(TEXT, "table")
        for i, r in enumerate(rows):
            r["_ridx"] = i
    res = SyncEngine(anki, opts, lambda *e: events.append(e), lambda: False).run(rows)
    return anki, res, events


def options(**kw):
    base = dict(source_deck="N4", target_deck="Learned", new_tags=["nt"], moved_tags=["mt"], max_moves=1,
                field_templates={"Front": "{japanese}", "Back": "{reading}<br>{meaning}"})
    base.update(kw)
    return SyncOptions(**base)


class EngineTests(unittest.TestCase):
    def test_live_sync_counts_and_state(self):
        anki, res, _ = run(options())
        self.assertEqual((res.moved, res.created, res.skipped, res.errors), (3, 1, 2, 0))
        decks = {fields[0]: deck for deck, fields, _t, _m in anki.snapshot()}
        self.assertEqual(decks["池"], "Learned")
        self.assertEqual(decks["やつ"], "Learned")
        self.assertEqual(len(res.created_hist), 1)
        self.assertEqual(len(res.moved_hist), 3)

    def test_kana_fallback_moves_by_reading(self):
        anki, res, events = run(options())
        self.assertTrue(any("[kana fallback]" in e[1] for e in events if e[0] == "log"))

    def test_dry_run_changes_nothing(self):
        anki = make_anki()
        before = anki.snapshot()
        _, res, _ = run(options(dry_run=True), anki=anki)
        self.assertEqual(anki.snapshot(), before)
        self.assertEqual((res.moved, res.created), (3, 1))

    def test_add_only_never_moves(self):
        anki, res, _ = run(options(sync_mode="add_only", skip_row_dups=True, elsewhere_action="create"))
        self.assertEqual(res.moved, 0)
        # Now skips target deck duplicates too (全員 already in Learned)
        self.assertEqual(res.created, 4)

    def test_stop_button(self):
        _, rows = parse_input_rows(TEXT, "table")
        res = SyncEngine(make_anki(), options(), lambda *e: None, lambda: True).run(rows)
        self.assertTrue(res.stopped)
        self.assertEqual(res.moved + res.created, 0)

    def test_row_tags_are_added_to_new_notes(self):
        rows = [{"word": "A vs. B", "term": "A vs. B", "reading": "", "meaning": "", "notes": "", "body": "x",
                 "summary": "", "_columns": [], "_by_header": {}, "_tags": ["contrast"], "_ridx": 0}]
        anki, res, _ = run(options(sync_mode="add_only", field_templates={"Front": "{term}", "Back": "{body}"}), rows=rows)
        self.assertEqual(res.created, 1)
        tags = [t for _d, _f, t, _m in anki.snapshot() if _f[0] == "A vs. B"][0]
        self.assertEqual(set(tags), {"nt", "contrast"})


def row_for(word, reading="", meaning="x", **extra):
    r = {"word": word, "term": word, "japanese": word, "reading": reading, "meaning": meaning, "notes": "",
         "body": "", "summary": "", "_columns": [word, reading, meaning, ""],
         "_by_header": {"Japanese": word, "Reading": reading, "Meaning": meaning, "Notes": ""}, "_ridx": 0}
    r.update(extra)
    return r


class ElsewhereTests(unittest.TestCase):
    def anki(self):
        return FakeAnki([("Other", {"Front": "犬", "Back": "dog"}, [])])

    def test_auto_moves_from_another_deck(self):
        anki = self.anki()
        _, res, events = run(options(), rows=[row_for("犬")], anki=anki)
        self.assertEqual((res.moved, res.created), (1, 0))
        self.assertEqual(anki.snapshot()[0][0], "Learned")
        self.assertTrue(any("[found in another deck]" in e[1] for e in events if e[0] == "log"))

    def test_skip_when_it_exists_elsewhere(self):
        anki = self.anki()
        _, res, events = run(options(elsewhere_action="skip"), rows=[row_for("犬")], anki=anki)
        self.assertEqual((res.moved, res.created, res.skipped), (0, 0, 1))
        self.assertTrue(any("already exists in 'Other'" in e[1] for e in events if e[0] == "log"))
        self.assertEqual(anki.snapshot()[0][0], "Other")

    def test_create_makes_a_duplicate(self):
        anki = self.anki()
        _, res, _ = run(options(elsewhere_action="create"), rows=[row_for("犬")], anki=anki)
        self.assertEqual((res.moved, res.created), (0, 1))
        self.assertEqual(len(anki.snapshot()), 2)

    def test_add_only_skips_existing_in_any_deck(self):
        anki = self.anki()
        _, res, _ = run(options(sync_mode="add_only"), rows=[row_for("犬"), row_for("猫")], anki=anki)
        self.assertEqual((res.created, res.skipped, res.moved), (1, 1, 0))

    def test_blank_source_deck_needs_no_second_search(self):
        anki = self.anki()
        _, res, _ = run(options(source_deck=""), rows=[row_for("犬")], anki=anki)
        self.assertEqual(res.moved, 1)


class UpdateTests(unittest.TestCase):
    def anki(self):
        return FakeAnki([("N4", {"Front": "池", "Back": ""}, []), ("N4", {"Front": "犬", "Back": "dog"}, [])])

    def test_fill_empty_only(self):
        anki = self.anki()
        rows = [row_for("池", "いけ", "pond"), row_for("犬", "いぬ", "dog!")]
        rows[1]["_ridx"] = 1
        _, res, _ = run(options(), rows=rows, anki=anki)
        values = {f[0]: f[1] for _d, f, _t, _m in anki.snapshot()}
        self.assertEqual(values["池"], "いけ<br>pond")
        self.assertEqual(values["犬"], "dog")  # not blank, so untouched
        self.assertEqual(res.updated, 1)
        self.assertEqual(res.updated_hist[0]["oldFields"], {"Back": ""})

    def test_off_changes_nothing(self):
        anki = self.anki()
        _, res, _ = run(options(update_mode="off"), rows=[row_for("池", "いけ", "pond")], anki=anki)
        self.assertEqual(res.updated, 0)

    def test_overwrite_only_listed_fields(self):
        anki = self.anki()
        rows = [row_for("犬", "いぬ", "dog!")]
        _, res, _ = run(options(update_mode="overwrite", update_overwrite_fields=["Back"]), rows=rows, anki=anki)
        values = {f[0]: f[1] for _d, f, _t, _m in anki.snapshot()}
        self.assertEqual(values["犬"], "いぬ<br>dog!")
        _, res2, _ = run(options(update_mode="overwrite", update_overwrite_fields=["Front"]), rows=rows, anki=self.anki())
        self.assertEqual(res2.updated, 0)

    def test_dry_run_reports_but_does_not_write(self):
        anki = self.anki()
        before = anki.snapshot()
        _, res, events = run(options(dry_run=True), rows=[row_for("池", "いけ", "pond")], anki=anki)
        self.assertEqual(res.updated, 1)
        self.assertEqual(anki.snapshot(), before)
        self.assertTrue(any("would update Back" in e[3] for e in events if e[0] == "row_status"))


class TagTests(unittest.TestCase):
    def test_tokens_expand_per_row(self):
        rows = [row_for("猫", section="Net work"), row_for("鳥")]
        rows[1]["_ridx"] = 1
        anki, res, _ = run(options(sync_mode="add_only", new_tags=["jp::{month}", "{section}"], moved_tags=[],
                                   tag_context={"month": "2026-12"}), rows=rows, anki=FakeAnki())
        tags = {f[0]: set(t) for _d, f, t, _m in anki.snapshot()}
        self.assertEqual(tags["猫"], {"jp::2026-12", "Net_work"})
        self.assertEqual(tags["鳥"], {"jp::2026-12"})  # no section -> that tag is dropped

    def test_only_newly_added_tags_are_recorded(self):
        anki = FakeAnki([("N4", {"Front": "池", "Back": "pond"}, ["mt"])])
        _, res, _ = run(options(moved_tags=["mt", "extra"]), rows=[row_for("池")], anki=anki)
        self.assertEqual(res.tagged_hist, [{"noteId": res.tagged_hist[0]["noteId"], "tags": ["extra"]}])


class ResultTests(unittest.TestCase):
    def test_rows_and_log_are_captured(self):
        _, res, _ = run(options())
        self.assertEqual(len(res.rows), 6)
        self.assertEqual({r["kind"] for r in res.rows}, {"move", "create", "skip"})
        self.assertTrue(any("[MOVE]" in line for line in res.log))


if __name__ == "__main__":
    unittest.main()

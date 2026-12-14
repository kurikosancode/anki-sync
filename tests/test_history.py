import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

from anki_sync.core.engine import SyncEngine, SyncOptions  # noqa: E402
from fake_anki import FakeAnki  # noqa: E402
from anki_sync.core.history import (append_record, describe_undo, load_history, make_record, record_has_changes,  # noqa: E402
                     record_summary, undo_record)
from anki_sync.core.report import build_report_csv, build_report_text  # noqa: E402
from test_engine import row_for  # noqa: E402


def live_sync():
    anki = FakeAnki([("N4", {"Front": "池", "Back": ""}, ["old"]), ("N4", {"Front": "犬", "Back": "dog"}, [])])
    before = anki.snapshot()
    opts = SyncOptions(source_deck="N4", target_deck="Learned", new_tags=["nt"], moved_tags=["mt"],
                       field_templates={"Front": "{japanese}", "Back": "{reading}<br>{meaning}"})
    rows = [row_for("池", "いけ", "pond"), row_for("犬", "いぬ", "dog"), row_for("猫", "ねこ", "cat")]
    for i, r in enumerate(rows):
        r["_ridx"] = i
    res = SyncEngine(anki, opts, lambda *e: None, lambda: False).run(rows)
    return anki, before, opts, res


class HistoryTests(unittest.TestCase):
    def test_record_captures_everything(self):
        _, _, opts, res = live_sync()
        rec = make_record(opts, res, "My profile")
        self.assertTrue(record_has_changes(rec))
        self.assertEqual(len(rec["moved_cards"]), 2)
        self.assertEqual(len(rec["created_notes"]), 1)
        self.assertEqual(len(rec["updated_notes"]), 1)
        self.assertEqual(len(rec["tagged_notes"]), 2)
        self.assertIn("2 moved, 1 created, 1 updated", record_summary(rec))
        self.assertEqual(len(describe_undo(rec)), 4)

    def test_undo_restores_the_collection(self):
        anki, before, opts, res = live_sync()
        self.assertNotEqual(anki.snapshot(), before)
        out = undo_record(anki, make_record(opts, res))
        self.assertEqual(out.errors, [])
        self.assertEqual(anki.snapshot(), before)
        self.assertEqual((out.restored_cards, out.deleted_notes, out.restored_notes), (2, 1, 1))

    def test_undo_keeps_going_when_a_note_was_deleted_by_hand(self):
        anki, before, opts, res = live_sync()
        rec = make_record(opts, res)
        anki._deleteNotes(rec["created_notes"])
        out = undo_record(anki, rec)
        self.assertEqual(anki.snapshot(), before)

    def test_file_round_trip_and_trim(self):
        _, _, opts, res = live_sync()
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "history.json")
            for _ in range(55):
                append_record(path, make_record(opts, res))
            self.assertEqual(len(load_history(path)), 50)
            self.assertEqual(load_history(os.path.join(d, "missing.json")), [])

    def test_old_format_records_still_work(self):
        anki = FakeAnki([("Old", {"Front": "x", "Back": "y"}, [])])
        cid = next(iter(anki.cards))
        anki._changeDeck([cid], "Learned")
        rec = {"moved_cards": [{"cardId": cid, "previousDeck": "Old"}], "created_notes": []}
        self.assertTrue(record_has_changes(rec))
        undo_record(anki, rec)
        self.assertEqual(anki.snapshot()[0][0], "Old")


class ReportTests(unittest.TestCase):
    def test_reports(self):
        _, _, opts, res = live_sync()
        csv_text = build_report_csv(res.rows)
        self.assertTrue(csv_text.startswith("#,Word,Result,Detail"))
        self.assertIn("池", csv_text)
        text = build_report_text("Sync report", res.log)
        self.assertIn("[MOVE]", text)


if __name__ == "__main__":
    unittest.main()

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

from anki_sync.core.engine import SyncEngine, SyncOptions  # noqa: E402
from fake_anki import FakeAnki  # noqa: E402


def run(elsewhere_action):
    anki = FakeAnki()
    row = {"word": "具合", "term": "具合", "reading": "ぐあい", "meaning": "condition", "_ridx": 0}
    opts = SyncOptions(dry_run=False, target_deck="Learned", note_type="Basic",
                       elsewhere_action=elsewhere_action,
                       field_templates={"Front": "{japanese}", "Back": "{meaning}"})
    res = SyncEngine(anki, opts, lambda *e: None, lambda: False).run([row])
    note = next(p["note"] for action, p in anki.calls if action == "addNote")
    return res, note


class DuplicateOverrideTests(unittest.TestCase):
    def test_create_action_lets_anki_accept_a_duplicate(self):
        res, note = run("create")
        self.assertEqual(res.created, 1)
        self.assertEqual(note.get("options"), {"allowDuplicate": True})

    def test_normal_run_keeps_duplicate_protection(self):
        res, note = run("auto")
        self.assertEqual(res.created, 1)
        self.assertNotIn("options", note)


if __name__ == "__main__":
    unittest.main()

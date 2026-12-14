import unittest

from anki_sync.core.options import merge_profile_settings


class MergeProfileSettingsTests(unittest.TestCase):
    def test_profile_wins_for_its_own_values(self):
        merged = merge_profile_settings(
            {"note_type": "Basic", "target_deck": "Learned"},
            {"note_type": "Japanese Vocab", "target_deck": "Japanese::Vocab"},
        )
        self.assertEqual(merged["note_type"], "Japanese Vocab")
        self.assertEqual(merged["target_deck"], "Japanese::Vocab")

    def test_main_window_action_wins(self):
        merged = merge_profile_settings({"sync_mode": "add_only"}, {"sync_mode": "match_and_move"})
        self.assertEqual(merged["sync_mode"], "add_only")

    def test_profile_action_is_kept_when_main_has_none(self):
        merged = merge_profile_settings({}, {"sync_mode": "add_only"})
        self.assertEqual(merged["sync_mode"], "add_only")

    def test_main_settings_still_fill_the_gaps(self):
        merged = merge_profile_settings({"skip_target_duplicates": True}, {"note_type": "Basic"})
        self.assertTrue(merged["skip_target_duplicates"])


if __name__ == "__main__":
    unittest.main()

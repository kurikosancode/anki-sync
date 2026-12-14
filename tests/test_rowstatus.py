import unittest

from anki_sync.core.rowstatus import resolve_status_index


class RowStatusTests(unittest.TestCase):
    def test_index_is_used_when_it_points_at_the_row(self):
        self.assertEqual(resolve_status_index(1, "b", ["a", "b", "c"]), 1)

    def test_label_finds_the_row_when_the_index_is_section_local(self):
        # page sync numbers every section from 0, so index 0 can mean any row
        self.assertEqual(resolve_status_index(0, "c", ["a", "b", "c"]), 2)

    def test_unknown_row_is_not_painted_on_a_wrong_one(self):
        self.assertIsNone(resolve_status_index(0, "zzz", ["a", "b"]))

    def test_duplicate_labels_each_get_their_own_row(self):
        self.assertEqual(resolve_status_index(0, "a", ["a", "a"]), 0)
        self.assertEqual(resolve_status_index(0, "a", ["a", "a"], taken={0}), 1)

    def test_empty_label_falls_back_to_a_valid_index(self):
        self.assertEqual(resolve_status_index(2, "", ["a", "b", "c"]), 2)
        self.assertIsNone(resolve_status_index(5, "", ["a", "b"]))


if __name__ == "__main__":
    unittest.main()

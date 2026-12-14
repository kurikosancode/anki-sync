import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from anki_sync.core.tags import expand_tags  # noqa: E402


class TagTests(unittest.TestCase):
    ctx = {"date": "2026-12-08", "month": "2026-12", "year": "2026", "profile": "Japanese - Vocab Table"}

    def test_plain_tags_untouched(self):
        self.assertEqual(expand_tags(["a", "b::c"], {}, self.ctx), ["a", "b::c"])

    def test_tokens(self):
        self.assertEqual(expand_tags(["from_notion", "{month}", "jp::{date}"], {}, self.ctx),
                         ["from_notion", "2026-12", "jp::2026-12-08"])

    def test_spaces_become_underscores(self):
        self.assertEqual(expand_tags(["{profile}", "{section}"], {"section": "Net work"}, self.ctx),
                         ["Japanese_-_Vocab_Table", "Net_work"])

    def test_missing_or_unknown_tokens_drop_the_tag(self):
        self.assertEqual(expand_tags(["{section}", "x::{nope}", "ok"], {}, self.ctx), ["ok"])

    def test_dedupes(self):
        self.assertEqual(expand_tags(["a", "a"], {}, self.ctx), ["a"])


if __name__ == "__main__":
    unittest.main()

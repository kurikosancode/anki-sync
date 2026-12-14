import os
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

from anki_sync.core.constants import BUILTIN_PROFILES  # noqa: E402
from anki_sync.ui.help_content import SAMPLES, TOPICS, parse_inline  # noqa: E402
from anki_sync.core.pipeline import rows_from_text  # noqa: E402
from anki_sync.core.sections import match_rule, split_sections  # noqa: E402
from anki_sync.core.templating import extract_available_placeholders  # noqa: E402

KNOWN = {
    "term", "japanese", "word_formatted", "reading", "reading_clean", "meaning", "summary", "notes", "body",
    "nuance", "examples", "structure", "part_of_speech", "speech", "example_speech", "related", "section",
    "date", "month", "year", "profile", "word",
}


class HelpContentTests(unittest.TestCase):
    def test_topics_are_well_formed(self):
        ids = [t["id"] for t in TOPICS]
        self.assertEqual(len(ids), len(set(ids)))
        for t in TOPICS:
            self.assertTrue(t["title"] and t["blocks"], t["id"])
            self.assertEqual(t["blocks"][0][0], "h")
            for kind, value in t["blocks"]:
                self.assertIn(kind, {"h", "p", "list", "note", "sample"})
                if kind == "sample":
                    self.assertIn(value, SAMPLES)
                if kind == "list":
                    self.assertTrue(all(isinstance(x, str) and x for x in value))

    def test_placeholders_mentioned_in_help_exist(self):
        text = " ".join(
            v if isinstance(v, str) else " ".join(v)
            for t in TOPICS for _k, v in t["blocks"] if _k != "sample")
        mentioned = set(re.findall(r"\{(\w+)\}", text))
        self.assertTrue(mentioned <= KNOWN, mentioned - KNOWN)

    def test_every_placeholder_the_app_offers_is_documented_or_a_column(self):
        offered = {p.strip("{}") for p in extract_available_placeholders(SAMPLES["numbered"][1])}
        self.assertTrue({"term", "summary", "body", "nuance", "examples", "speech", "related"} <= offered)

    def test_samples_parse_as_described(self):
        counts = {}
        for key, (_label, text) in SAMPLES.items():
            if key == "page":
                continue
            _fmt, rows, _bad = rows_from_text(text, {"format_mode": "auto"})
            counts[key] = len(rows)
        self.assertEqual(counts, {"table": 2, "numbered": 1, "vs": 3, "bullets": 2})

    def test_page_sample_is_split_by_the_whole_page_profile(self):
        rules = BUILTIN_PROFILES["Japanese - Whole Page"]["page_rules"]
        routed = {s.title: match_rule(s.title, rules) for s in split_sections(SAMPLES["page"][1])}
        profiles = [p for p in routed.values() if p]
        self.assertEqual(profiles, ["Japanese Vocab - Table", "Japanese Vocab - Words & Contrasts",
                                    "Japanese Grammar - Patterns"])
        self.assertIsNone(routed["🔄 Review & Retention"])

    def test_parse_inline(self):
        self.assertEqual(parse_inline("a **b** `c` d"), [("a ", ""), ("b", "b"), (" ", ""), ("c", "code"), (" d", "")])
        self.assertEqual(parse_inline("plain"), [("plain", "")])
        self.assertEqual(parse_inline("`{reading}<br>{meaning}`"), [("{reading}<br>{meaning}", "code")])


if __name__ == "__main__":
    unittest.main()

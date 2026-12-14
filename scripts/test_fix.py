from anki_sync.core.parsing import parse_numbered_blocks
import sys

text = """1. 〜なくて (1) — Not ~, and...

- Meaning: Connecting negative clauses
- Examples:
    - 寝なくて、朝まで勉強した

2. 〜なくて (2) — Not ~, so...

- Meaning: Giving a reason
- Examples:
    - 時間がなくて、行けなかった"""

rows = parse_numbered_blocks(text)
out_lines = []
for i, r in enumerate(rows, 1):
    out_lines.append(f"Row {i}: term={repr(r['term'])}, reading={repr(r['reading'])}, summary={repr(r['summary'][:40])}")

with open("test_result.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(out_lines))
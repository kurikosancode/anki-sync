#!/usr/bin/env python3
from anki_sync.core.parsing import parse_bullet_terms

text = """🧪 Practical Exercises
1. Event Viewing

* Filtered a large Windows log file by target Event IDs (installation, registry modification, and shutdown) to isolate relevant events, decoded Base64 data found in the logs, and combined the three decoded pieces at the end.

2. Credential Stuffing

* Tested username/password pairs from a leaked list against the challenge (sheri-lynn:roger1), though it didn't pass despite looking like a match.

3. Weird Snake

* Inspected Python bytecode and converted/read the logic to see that it takes input and a key and XORs them together."""

rows = parse_bullet_terms(text)
print(f"Rows parsed: {len(rows)}")
for i, r in enumerate(rows, 1):
    print(f"  {i}. term={r.get('term', '')!r}")
    print(f"     section={r.get('section', '')!r}")
    print(f"     steps={r.get('steps', '')!r}")
    print()
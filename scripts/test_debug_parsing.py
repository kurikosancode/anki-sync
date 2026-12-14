#!/usr/bin/env python3
"""Debug the parsing step by step."""

import re
from anki_sync.core.parsing import parse_bullet_terms

text = """🧪 Practical Exercises
1. Event Viewing

* Filtered a large Windows log file by target Event IDs (installation, registry modification, and shutdown) to isolate relevant events, decoded Base64 data found in the logs, and combined the three decoded pieces at the end.

2. Credential Stuffing

* Tested username/password pairs from a leaked list against the challenge (`sheri-lynn:roger1`), though it didn't pass despite looking like a match—worth checking formatting/trimming (like trailing newlines/spaces), case sensitivity, encoding, or whether multiple accounts/endpoints or a slightly different logic check was involved.

3. Weird Snake

* Inspected Python bytecode and converted/read the logic to see that it takes input and a key and XORs them together (a repeating-key XOR cipher). (Tip: along with AI or decompilers like `uncompyle6` / `decompyle3`, Python's built-in `dis` module or `python-xdis` is great for inspecting raw bytecode instructions directly.)"""

# Test just the bullet parsing
rows = parse_bullet_terms(text)
print(f"Rows parsed: {len(rows)}")
for i, r in enumerate(rows, 1):
    print(f"  {i}. term={r.get('term', '')!r}")
    print(f"     section={r.get('section', '')!r}")
    print(f"     steps={r.get('steps', '')!r}")
    print()
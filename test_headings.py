#!/usr/bin/env python3
"""Debug heading detection."""

import re

text = """Study Session
📚 What I Learned

* Credential Stuffing: Reusing email/username and password pairs from a data breach to log into other accounts, relying on human password reuse across services.
* Malware & Windows Registry Activity: Malware commonly modifies the Windows Registry (for persistence, configuration, or evasion), making registry-related log events valuable when investigating suspicious host activity.
* Event Log Filtering by Event ID: Windows event logs can be huge, so filtering by specific Event IDs helps narrow down relevant actions (such as installations, registry modifications, or shutdowns) and piece together a timeline or hidden artifacts.
* Repeating-Key / XOR Cipher: XORing input bytes with a key (repeating when the key is shorter than the input) is a symmetric bitwise operation—XORing with the same key again reverses it, and the cipher family you were thinking of is a repeating-key XOR cipher (a stream/Vigenère-like XOR cipher).

💻 Commands / Code / Syntax

* `base64 -d` — decode Base64-encoded input (e.g., `echo "<b64>" | base64 -d` or `base64 -d <file>`).
* `wc -l < file.txt` — count the number of lines in `file.txt`.
* `grep -n <pattern> <file>` — search for `<pattern>` and print matching line numbers (`-n`).
* `sed -n '<x>,<y>p' <file>` — print only lines `x` through `y` (`-n` suppresses default printing; `p` prints the range)."""

heading_re = re.compile(r"^(#{1,6})\s+(.+)$")

out_lines = []
for i, raw in enumerate(text.splitlines()):
    line = raw.strip()
    m = heading_re.match(line)
    if m:
        out_lines.append(f"Line {i}: level={len(m.group(1))}, heading={m.group(2)!r}")
    else:
        # Check if it's a heading without # (like emoji headings)
        if line and (line.startswith("📚") or line.startswith("💻") or line.startswith("🧠") or line.startswith("🧪") or line.startswith("❓") or line.startswith("➡️")):
            out_lines.append(f"Line {i}: emoji heading={repr(line)}")

with open("heading_debug.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(out_lines))
print("Done - see heading_debug.txt")
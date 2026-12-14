#!/usr/bin/env python3
"""Test cybersec bullet parsing with user's example inputs."""

from anki_sync.core.parsing import parse_bullet_terms, parse_input_rows

# User's first example
EXAMPLE_1 = """Study Session
📚 What I Learned

* Credential Stuffing: Reusing email/username and password pairs from a data breach to log into other accounts, relying on human password reuse across services.
* Malware & Windows Registry Activity: Malware commonly modifies the Windows Registry (for persistence, configuration, or evasion), making registry-related log events valuable when investigating suspicious host activity.
* Event Log Filtering by Event ID: Windows event logs can be huge, so filtering by specific Event IDs helps narrow down relevant actions (such as installations, registry modifications, or shutdowns) and piece together a timeline or hidden artifacts.
* Repeating-Key / XOR Cipher: XORing input bytes with a key (repeating when the key is shorter than the input) is a symmetric bitwise operation—XORing with the same key again reverses it, and the cipher family you were thinking of is a repeating-key XOR cipher (a stream/Vigenère-like XOR cipher).

💻 Commands / Code / Syntax

* `base64 -d` — decode Base64-encoded input (e.g., `echo "<b64>" | base64 -d` or `base64 -d <file>`).
* `wc -l < file.txt` — count the number of lines in `file.txt`.
* `grep -n <pattern> <file>` — search for `<pattern>` and print matching line numbers (`-n`).
* `sed -n '<x>,<y>p' <file>` — print only lines `x` through `y` (`-n` suppresses default printing; `p` prints the range).

🧠 My Understanding

* (Explain in your own words from memory without looking at your notes: why does XORing ciphertext with the exact same key recover the original bytes, and why is filtering Windows logs by Event ID essential when a log file is massive?)

🧪 Practical Exercises
1. Event Viewing

* Filtered a large Windows log file by target Event IDs (installation, registry modification, and shutdown) to isolate relevant events, decoded Base64 data found in the logs, and combined the three decoded pieces at the end.

2. Credential Stuffing

* Tested username/password pairs from a leaked list against the challenge (`sheri-lynn:roger1`), though it didn't pass despite looking like a match—worth checking formatting/trimming (like trailing newlines/spaces), case sensitivity, encoding, or whether multiple accounts/endpoints or a slightly different logic check was involved.

3. Weird Snake

* Inspected Python bytecode and converted/read the logic to see that it takes input and a key and XORs them together (a repeating-key XOR cipher). (Tip: along with AI or decompilers like `uncompyle6` / `decompyle3`, Python's built-in `dis` module or `python-xdis` is great for inspecting raw bytecode instructions directly.)

❓ Questions / Things I Don't Understand

* What confused me?
   * Why `sheri-lynn:roger1` didn't succeed in Credential Stuffing even though it appeared to match what the code expected—often caused by hidden whitespace/`\r\n`, wrong delimiter/field order, or a subtle condition in the verification logic.
   * Forgetting the name of the XOR cipher pattern (`repeating-key XOR cipher`) and relying purely on AI translation rather than reading a couple of bytecode instructions yourself.
* What should I research further?
   * Key Windows Event IDs for software installation, registry changes, and system shutdowns, and how to parse/filter Windows logs cleanly.
   * How `dis` (Python's bytecode disassembler) shows XOR/loop instructions so you can verify decompiled code quickly.

➡️ Next Session

* What should I learn or practice next?
   * Revisit Credential Stuffing with fresh eyes—inspect the exact verification code/input format and print `repr()` of the credentials to rule out hidden characters or formatting mismatches.
   * Run `python3 -m dis <script_or_pyc>` on a small XOR script so you can recognize how bytecode maps to loops and `^` (XOR) operations."""

# User's second example
EXAMPLE_2 = """Study Session
📚 What I Learned

* Rockstar Programming Language: An esoteric programming language whose programs are written to read like song lyrics.
* CRLF: A line-ending / delimiter sequence consisting of Carriage Return + Line Feed (`\r\n`, often written as `\n\r` in quick notes).
* HTTP `User-Agent` Header: A request header identifying the client/browser or tool making the HTTP request; servers sometimes check or filter based on it.
* JSON Web Tokens (JWT): A compact token format often used for auth/session state, structured into three parts separated by dots (Header, Payload, Signature). The signature is computed over the encoded header and payload using a signing algorithm/key—so you can't validly forge a signature without the signing key (though weak/short HMAC secrets can sometimes be cracked with tools like John the Ripper).

💻 Commands / Code / Syntax

* `xdg-open <file_or_url>` — open a file or URL using the user's preferred desktop application (Linux).
* `strings <file>` — extract printable character sequences from a binary or file (can be piped to `grep`, e.g., `strings <file> | grep -i pico`).
* `exiftool <file>` — read and inspect file metadata (EXIF/IPTC/XMP/etc.).
* `jwt.io` — web tool for inspecting/decoding (and testing signing of) JWTs.

🧠 My Understanding

* (Explain in your own words from memory without looking at your references: why does a JWT signature prevent tampering even when the payload is readable, and why is checking `User-Agent` alone weak access control?)

🧪 Practical Exercises
1. Mus1c

* Input is written as song lyrics in the Rockstar esoteric programming language.
* Run the program using a Rockstar interpreter/compiler to output ASCII values, then decode them (e.g., in CyberChef) to get the flag.
* Line endings (`CRLF`) matter when parsing newline-separated values.

2. Picobrowser

* The site restricts flag access unless the request's `User-Agent` contains `"picobrowser"`.
* Modify the `User-Agent` header (e.g., via Burp Suite or a custom request) to include `picobrowser` and retrieve the flag.

3. So Meta

* Inspect the file's metadata using `exiftool` (or extract strings via `strings <file> | grep ...`) to locate the flag.

4. JaWT Scratchpad

* Inspect the JWT in the session/cookies and decode the header and payload to see how the username/role is stored.
* Crack the weak signing secret (`ilovepico`) using John the Ripper.
* Update the payload claim (e.g., changing the user to `admin`), re-sign the JWT with the cracked secret, and send the forged token in the cookie to access the flag.

❓ Questions / Things I Don't Understand

* What confused me?
   * How to reliably recognize Rockstar code at a glance versus plain text/lyrics or another esoteric language.
   * When `User-Agent` checks or JWTs are paired with server-side checks vs. where client-controllable inputs or weak secrets create bypasses.
* What should I research further?
   * JWT structure (`header.payload.signature`), HMAC vs. RSA/ECDSA signing, and common JWT pitfalls (weak secrets, algorithm confusion, missing signature verification).
   * Basic file/metadata inspection (`exiftool`, `strings`) and HTTP request manipulation (`User-Agent` headers, cookies).

➡️ Next Session

* What should I learn or practice next?
   * Practice decoding and verifying/forging a test JWT locally in a script or tool, and check how `exiftool` vs. `strings` behaves on different file types.
   * Add any new commands or patterns you want to retain into your active-recall/flashcard deck."""


def test_parsing(text, label):
    out_lines = []
    out_lines.append(f"\n{'='*60}")
    out_lines.append(f"Testing: {label}")
    out_lines.append(f"{'='*60}")
    fmt, rows = parse_input_rows(text, "auto")
    out_lines.append(f"Detected format: {fmt}")
    out_lines.append(f"Rows parsed: {len(rows)}")
    for i, r in enumerate(rows, 1):
        term = r.get('term', '')
        body = r.get('body', '')[:100]
        section = r.get('section', '')
        out_lines.append(f"  {i}. term={repr(term)}")
        out_lines.append(f"     body={repr(body)}...")
        out_lines.append(f"     section={repr(section)}")

    with open("parse_output.txt", "a", encoding="utf-8") as f:
        f.write("\n".join(out_lines) + "\n")
    # Also print to console (ASCII only)
    for line in out_lines:
        try:
            print(line)
        except UnicodeEncodeError:
            print(line.encode('ascii', 'replace').decode('ascii'))


if __name__ == "__main__":
    # Clear output file
    open("parse_output.txt", "w", encoding="utf-8").close()
    test_parsing(EXAMPLE_1, "Example 1 (Credential Stuffing, etc.)")
    test_parsing(EXAMPLE_2, "Example 2 (Rockstar, CRLF, JWT, etc.)")
    print("\nFull output written to parse_output.txt")
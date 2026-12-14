"""Reading helpers: romaji -> kana, kana-only readings, furigana formatting."""

import re


_KANA_RE = re.compile(r"[\u3040-\u30ff]")


_KATAKANA_WORD_RE = re.compile(r"^[\u30a0-\u30ffー・\s]+$")


def _build_romaji_table() -> dict[str, str]:
    t: dict[str, str] = {"a": "あ", "i": "い", "u": "う", "e": "え", "o": "お", "n": "ん"}
    rows = {
        "k": "かきくけこ", "g": "がぎぐげご", "s": "さしすせそ", "z": "ざじずぜぞ", "t": "たちつてと",
        "d": "だぢづでど", "n": "なにぬねの", "h": "はひふへほ", "b": "ばびぶべぼ", "p": "ぱぴぷぺぽ",
        "m": "まみむめも", "r": "らりるれろ",
    }
    for c, chars in rows.items():
        for v, ch in zip("aiueo", chars):
            t[c + v] = ch
        for y, small in (("ya", "ゃ"), ("yu", "ゅ"), ("yo", "ょ")):
            t[c + y] = chars[1] + small
    t.update({"ya": "や", "yu": "ゆ", "yo": "よ", "wa": "わ", "wo": "を", "wi": "うぃ", "we": "うぇ",
              "shi": "し", "chi": "ち", "tsu": "つ", "fu": "ふ", "ji": "じ",
              "sha": "しゃ", "shu": "しゅ", "sho": "しょ", "she": "しぇ",
              "cha": "ちゃ", "chu": "ちゅ", "cho": "ちょ", "che": "ちぇ",
              "ja": "じゃ", "ju": "じゅ", "jo": "じょ", "je": "じぇ",
              "fa": "ふぁ", "fi": "ふぃ", "fe": "ふぇ", "fo": "ふぉ",
              "va": "ゔぁ", "vi": "ゔぃ", "vu": "ゔ", "ve": "ゔぇ", "vo": "ゔぉ",
              "tsa": "つぁ", "di": "でぃ", "ti": "てぃ", "du": "どぅ", "tu": "とぅ"})
    return t


_ROMAJI_TABLE = _build_romaji_table()


_MACRONS = {"ā": "aa", "ī": "ii", "ū": "uu", "ē": "ee", "ō": "ou"}


def _to_katakana(text: str) -> str:
    return "".join(chr(ord(ch) + 0x60) if "\u3041" <= ch <= "\u3096" else ch for ch in text)


def romaji_to_kana(text: str, katakana: bool = False) -> str:
    s = (text or "").lower()
    for k, v in _MACRONS.items():
        s = s.replace(k, v)
    out: list[str] = []
    i = 0
    while i < len(s):
        ch = s[i]
        if ch in " -_.・":
            i += 1
            continue
        if ch == "'":
            i += 1
            continue
        if i + 1 < len(s) and ch == s[i + 1] and ch.isalpha() and ch not in "aiueon":
            out.append("っ")
            i += 1
            continue
        for size in (3, 2, 1):
            chunk = s[i:i + size]
            if chunk in _ROMAJI_TABLE:
                out.append(_ROMAJI_TABLE[chunk])
                i += size
                break
        else:
            out.append(ch)
            i += 1
    kana = "".join(out)
    return _to_katakana(kana) if katakana else kana


def reading_to_kana(reading: str, word: str = "") -> str:
    """'いけ (ike)' -> 'いけ';  'yatsu' -> 'やつ';  'ベランダ' word + 'beranda' -> 'ベランダ'."""
    original = (reading or "").strip()
    if not original:
        return original
    katakana = bool(word) and bool(_KATAKANA_WORD_RE.match(word.strip()))
    results: list[str] = []
    for seg in original.split("/"):
        seg = seg.strip()
        if not seg:
            continue
        m = re.match(r"^(.*?)\s*[\(（](.*?)[\)）]\s*$", seg)
        outside, inside = (m.group(1).strip(), m.group(2).strip()) if m else (seg, "")
        if _KANA_RE.search(outside):
            results.append(outside)
        elif _KANA_RE.search(inside):
            results.append(inside)
        else:
            results.append(romaji_to_kana(outside or inside, katakana))
    return " / ".join(r for r in results if r) or original


def apply_reading_mode(rows: list[dict], mode: str) -> None:
    """In-place: make every row's reading pure kana when mode == 'kana_only'."""
    if mode != "kana_only":
        return
    for r in rows:
        old = r.get("reading", "")
        if not old:
            continue
        new = reading_to_kana(old, r.get("word", ""))
        if new == old:
            continue
        for k, v in list(r.items()):
            if isinstance(v, str) and v == old:
                r[k] = new
        cols = r.get("_columns")
        if isinstance(cols, list):
            r["_columns"] = [new if c == old else c for c in cols]
        by_h = r.get("_by_header")
        if isinstance(by_h, dict):
            r["_by_header"] = {k: (new if v == old else v) for k, v in by_h.items()}


def clean_reading_kana(reading_text: str) -> str:
    no_paren = re.sub(r"\([^)]*\)", "", reading_text or "")
    no_bracket = re.sub(r"\[[^\]]*\]", "", no_paren)
    first_part = no_bracket.split("/")[0].strip()
    return re.sub(r"\s+", " ", first_part).strip()


def format_furigana_word(word: str, reading: str, mode: str) -> str:
    w = (word or "").strip()
    kana = clean_reading_kana(reading)
    if mode == "bracket":
        if kana and kana != w:
            return f"{w}[{kana}]"
        return w
    if mode == "plain":
        return re.sub(r"\[[^\]]*\]", "", w).strip()
    return w

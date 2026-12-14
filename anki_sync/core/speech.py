"""Text for Anki's built-in text-to-speech: the reading of a word, and its Japanese example sentences."""

import html
import re

from .kana import reading_to_kana

_JAPANESE = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")


def speech_text(row: dict) -> str:
    """What to speak for the word itself: its kana reading (first one), or the word if it has no reading.
    Nothing for non-Japanese terms (so English words are never read out with a Japanese voice)."""
    if row.get("_kind") == "comparison":
        return ""
    word = (row.get("word") or row.get("term") or "").split("/")[0].strip()
    first_reading = (row.get("reading") or "").split("/")[0].strip()
    text = reading_to_kana(first_reading, word) if first_reading else ""
    if not _JAPANESE.search(text):
        text = word if _JAPANESE.search(word) else ""
    return text.replace("〜", "").replace("~", "").strip()


def example_speech_text(row: dict, limit: int = 3) -> str:
    """The Japanese part of the first few example sentences (no romaji, no translation)."""
    sentences: list[str] = []
    for line in re.split(r"<br\s*/?>", row.get("examples") or ""):
        text = html.unescape(re.sub(r"<[^>]+>", "", line)).replace("\xa0", " ").strip()
        text = re.sub(r"^[•\-*]\s*", "", text)
        text = re.split(r"\s+[\(（]", text, maxsplit=1)[0]
        text = re.sub(r"[（(][A-Za-z][^)）]*[)）]", "", text).strip()  # romaji written inside the sentence
        if _JAPANESE.search(text):
            sentences.append(text)
        if len(sentences) >= limit:
            break
    return " ".join(sentences)

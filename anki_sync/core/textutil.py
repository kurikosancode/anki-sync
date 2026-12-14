"""Small text helpers shared by the parsers."""

import html
import re


def clean_md(text: str) -> str:
    """Strip Markdown emphasis markers and collapse whitespace."""
    cleaned = re.sub(r"\*\*|\*|__", "", text).strip()
    return re.sub(r"\s+", " ", cleaned)


def inline_html(text: str) -> str:
    """Escape text and turn **bold**, *italic* and `code` into Anki-friendly HTML."""
    out = html.escape(text.strip(), quote=False)
    out = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", out)
    out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
    out = re.sub(r"(?<![*\w])\*(?!\s)([^*]+?)(?<!\s)\*(?!\*)", r"<i>\1</i>", out)
    return out

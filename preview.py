"""Renders an Anki card template for the card preview (no Tkinter, so it can be tested).

Supports the parts of Anki's template language the app's note types use: {{Field}}, {{#Field}}...{{/Field}},
{{^Field}}...{{/Field}}, {{FrontSide}}, and filters such as {{tts ja_JP:Field}}, {{text:Field}}, {{hint:Field}}.
"""

import html as html_lib
import re
from html.parser import HTMLParser

_TAG = re.compile(r"\{\{(.*?)\}\}", re.S)
_SPECIAL = {"Tags", "Type", "Deck", "Subdeck", "Card", "CardFlag"}


def _tokens(template: str):
    pos = 0
    for m in _TAG.finditer(template):
        if m.start() > pos:
            yield ("text", template[pos:m.start()])
        yield ("tag", m.group(1).strip())
        pos = m.end()
    if pos < len(template):
        yield ("text", template[pos:])


def _parse(tokens: list, i: int = 0, closing: str | None = None):
    nodes = []
    while i < len(tokens):
        kind, value = tokens[i]
        if kind == "text":
            nodes.append(("text", value))
        elif value[:1] in "#^":
            children, i = _parse(tokens, i + 1, value[1:].strip())
            nodes.append(("section", value[1:].strip(), value[0] == "^", children))
            continue
        elif value[:1] == "/":
            if closing is not None and value[1:].strip() == closing:
                return nodes, i + 1
            nodes.append(("text", ""))  # stray closing tag
        else:
            nodes.append(("field", value))
        i += 1
    return nodes, i


def _strip_html(text: str) -> str:
    return html_lib.unescape(re.sub(r"<[^>]+>", "", text)).strip()


def _render(nodes, fields: dict, front_side: str, used: list) -> str:
    out = []
    for node in nodes:
        if node[0] == "text":
            out.append(node[1])
        elif node[0] == "section":
            _, name, inverted, children = node
            has_value = bool(_strip_html(fields.get(name, "")))
            if has_value != inverted:
                out.append(_render(children, fields, front_side, used))
        else:
            tag = node[1]
            if tag == "FrontSide":
                out.append(front_side)
                continue
            *filters, name = [p.strip() for p in tag.split(":")]
            if name in _SPECIAL:
                continue
            if name not in fields:
                out.append(f"[unknown field: {name}]")
                continue
            value = fields[name]
            nonempty = bool(_strip_html(value))
            if nonempty:
                used.append(name)
            if any(f.startswith("tts") for f in filters):
                out.append("🔊" if nonempty else "")
            elif any(f.startswith("hint") for f in filters):
                out.append("")
            elif "text" in filters:
                out.append(html_lib.escape(_strip_html(value)))
            elif any(f.startswith("type") for f in filters):
                out.append('<span class="typebox">[type the answer]</span>')
            else:
                out.append(value)
    return "".join(out)


def render_template(template: str, fields: dict, front_side: str = "") -> tuple[str, bool]:
    """-> (html, any_nonempty_field_used). A card is generated only if the front used a non-empty field."""
    nodes, _ = _parse(list(_tokens(template)))
    used: list[str] = []
    rendered = _render(nodes, fields, front_side, used)
    return rendered, bool(used)


def cards_for_note(templates: list[dict], fields: dict) -> list[dict]:
    """Cards Anki would generate for these field values: [{"name", "front", "back"}]."""
    cards = []
    for t in templates:
        front, has_content = render_template(t["Front"], fields)
        if not has_content:
            continue
        back, _ = render_template(t["Back"], fields, front_side=front)
        cards.append({"name": t["Name"], "front": front, "back": back})
    return cards


# ---------------------------------------------------------------- HTML -> styled text segments (for Tk)
_BLOCK_TAGS = {"div", "p", "li", "ul", "ol", "tr"}
_CLASS_STYLES = {"expr": "expr", "reading": "reading", "meaning": "meaning", "listen": "expr",
                 "notes": "small", "examples": "small", "related": "small", "structure": "small"}
# Classes that should render centered (in addition to their semantic style)
_CENTER_CLASSES = {"expr", "reading", "meaning", "listen", "notes", "examples", "related", "structure", "small"}


class _Segments(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out: list[tuple[str, tuple[str, ...]]] = []
        self.stack: list[str | None] = []

    def _styles(self) -> tuple[str, ...]:
        out = []
        for s in self.stack:
            if not s:
                continue
            if isinstance(s, tuple):
                out.extend(s)
            else:
                out.append(s)
        return tuple(out)

    def _newline(self):
        if self.out and not self.out[-1][0].endswith("\n"):
            self.out.append(("\n", ()))

    def handle_starttag(self, tag, attrs):
        if tag == "br":
            self.out.append(("\n", ()))
            return
        if tag == "hr":
            self._newline()
            self.out.append(("──────────────\n", ("rule",)))
            return
        style = {"b": "bold", "strong": "bold", "i": "italic", "em": "italic", "code": "mono"}.get(tag)
        if tag in _BLOCK_TAGS:
            self._newline()
            cls = dict(attrs).get("class", "") or ""
            semantic = next((_CLASS_STYLES[c] for c in cls.split() if c in _CLASS_STYLES), None)
            # Push semantic style + center for centered classes
            styles = []
            if semantic:
                styles.append(semantic)
                if semantic in _CENTER_CLASSES:
                    styles.append("center")
            elif cls and any(c in _CENTER_CLASSES for c in cls.split()):
                styles.append("center")
            self.stack.append(tuple(styles) if styles else None)
            return
        self.stack.append(style)

    def handle_endtag(self, tag):
        if tag in ("br", "hr"):
            return
        if self.stack:
            self.stack.pop()
        if tag in _BLOCK_TAGS:
            self._newline()

    def handle_data(self, data):
        if data:
            self.out.append((data, self._styles()))


def html_to_segments(markup: str) -> list[tuple[str, tuple[str, ...]]]:
    parser = _Segments()
    parser.feed(markup or "")
    parser.close()
    segments = parser.out
    while segments and segments[-1][0].strip() == "":
        segments.pop()
    return segments


def build_browser_page(cards: list[dict], css: str, title: str = "Card preview") -> str:
    """A standalone HTML page with every card (front, then back) using the note type's own CSS."""
    blocks = []
    for c in cards:
        blocks.append(
            f'<h2>{html_lib.escape(c["name"])}</h2>'
            f'<div class="side"><div class="label">Front</div><div class="card">{c["front"]}</div></div>'
            f'<div class="side"><div class="label">Back</div><div class="card">{c["back"]}</div></div>'
        )
    return (
        '<!DOCTYPE html><html><head><meta charset="utf-8">'
        f"<title>{html_lib.escape(title)}</title><style>"
        "body{font-family:Segoe UI,Arial,sans-serif;background:#f3f3f3;margin:0;padding:24px;}"
        "h2{margin:28px 0 8px;font-size:16px;color:#555;}"
        ".side{margin-bottom:12px}.label{font-size:12px;color:#888;margin-bottom:4px}"
        ".side .card{border:1px solid #ddd;border-radius:8px;padding:16px;max-width:640px;}"
        f"{css}</style></head><body>" + "".join(blocks) + "</body></html>"
    )

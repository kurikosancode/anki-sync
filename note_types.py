"""Ready-made Anki note types (fields + card templates) that the app can create through AnkiConnect.

Optional cards (reverse, reading-only) are only generated for a note when its flag field is not empty;
the app fills the flag with "y" when you tick the matching box in Settings.
"""

from dataclasses import dataclass, field

CSS = """\
.card { font-family: "Yu Gothic", "Hiragino Kaku Gothic ProN", "Noto Sans JP", Arial, sans-serif;
  font-size: 20px; text-align: center; color: #111; background: #fff; }
.expr { font-size: 48px; margin: 12px 0; }
.reading { font-size: 26px; color: #444; }
.meaning { font-size: 22px; margin: 10px 0; }
.listen { font-size: 40px; margin: 24px 0; }
.notes, .examples, .related, .structure { font-size: 17px; color: #555; text-align: left; margin-top: 12px; }
.card.nightMode { background: #1e1e1e; color: #eee; }
.nightMode .reading, .nightMode .notes, .nightMode .examples,
.nightMode .related, .nightMode .structure { color: #bbb; }
hr#answer { margin: 14px 0; }
"""


def _speak(field_name: str, enabled: bool) -> str:
    return f"{{{{#{field_name}}}}}{{{{tts ja_JP:{field_name}}}}}{{{{/{field_name}}}}}" if enabled else ""


@dataclass
class NoteTypeDef:
    name: str
    fields: list[str]
    flag_fields: dict[str, str]                   # settings key -> flag field name
    suggested: dict[str, dict[str, str]]          # input format ("table", "numbered", "default") -> field mapping
    description: str = ""

    def mapping_for(self, input_format: str) -> dict[str, str]:
        return dict(self.suggested.get(input_format) or self.suggested["default"])

    def mapping_fields(self) -> list[str]:
        """Fields shown in the field-mapping editor (flag fields are driven by checkboxes instead)."""
        return [f for f in self.fields if f not in self.flag_fields.values()]

    def templates(self, include_tts: bool = True) -> list[dict]:
        return _TEMPLATE_BUILDERS[self.name](include_tts)


def _vocab_templates(tts: bool) -> list[dict]:
    reading_line = f'<div class="reading">{{{{Reading}}}} {_speak("Speech", tts)}</div>'
    cards = [
        {
            "Name": "Recognition",
            "Front": '<div class="expr">{{Expression}}</div>',
            "Back": (
                '{{FrontSide}}<hr id="answer">' + reading_line +
                '<div class="meaning">{{Meaning}}</div>'
                '{{#Notes}}<div class="notes">{{Notes}}</div>{{/Notes}}'
                '{{#Examples}}<div class="examples">{{Examples}}</div>' + _speak("ExampleSpeech", tts) + '{{/Examples}}'
                '{{#Related}}<div class="related">Related: {{Related}}</div>{{/Related}}'
            ),
        },
        {
            "Name": "Reverse",
            "Front": '{{#AddReverse}}<div class="meaning">{{Meaning}}</div>{{/AddReverse}}',
            "Back": '{{FrontSide}}<hr id="answer"><div class="expr">{{Expression}}</div>' + reading_line,
        },
    ]
    if tts:  # a listening card needs a voice
        cards.append({
            "Name": "Reading",
            "Front": '{{#AddReadingCard}}<div class="listen">🔊 {{tts ja_JP:Speech}}</div>{{/AddReadingCard}}',
            "Back": (
                '{{FrontSide}}<hr id="answer"><div class="expr">{{Expression}}</div>'
                '<div class="reading">{{Reading}}</div><div class="meaning">{{Meaning}}</div>'
            ),
        })
    return cards


def _grammar_templates(tts: bool) -> list[dict]:
    return [
        {
            "Name": "Recognition",
            "Front": '<div class="expr">{{Pattern}}</div>',
            "Back": (
                '{{FrontSide}}<hr id="answer"><div class="meaning">{{Meaning}}</div>'
                '{{#Structure}}<div class="structure">{{Structure}}</div>{{/Structure}}'
                '{{#Nuance}}<div class="notes">{{Nuance}}</div>{{/Nuance}}'
                '{{#Examples}}<div class="examples">{{Examples}}</div>' + _speak("ExampleSpeech", tts) + '{{/Examples}}'
                '{{#Notes}}<div class="notes">{{Notes}}</div>{{/Notes}}'
            ),
        },
        {
            "Name": "Reverse",
            "Front": '{{#AddReverse}}<div class="meaning">{{Meaning}}</div>{{/AddReverse}}',
            "Back": (
                '{{FrontSide}}<hr id="answer"><div class="expr">{{Pattern}}</div>'
                '{{#Structure}}<div class="structure">{{Structure}}</div>{{/Structure}}'
            ),
        },
    ]


_TEMPLATE_BUILDERS = {"Japanese Vocab": _vocab_templates, "Japanese Grammar": _grammar_templates}

JAPANESE_VOCAB = NoteTypeDef(
    name="Japanese Vocab",
    fields=["Expression", "Reading", "Meaning", "Notes", "Examples", "Related",
            "Speech", "ExampleSpeech", "AddReverse", "AddReadingCard"],
    flag_fields={"add_reverse": "AddReverse", "add_reading_card": "AddReadingCard"},
    suggested={
        "table": {"Expression": "{japanese}", "Reading": "{reading}", "Meaning": "{meaning}",
                  "Notes": "{notes}", "Related": "{related}", "Speech": "{speech}"},
        "default": {"Expression": "{term}", "Reading": "{reading}", "Meaning": "{summary}",
                    "Notes": "{part_of_speech}<br>{nuance}", "Examples": "{examples}", "Related": "{related}",
                    "Speech": "{speech}", "ExampleSpeech": "{example_speech}"},
    },
    description="Word -> meaning card, plus optional reverse and listening cards.",
)

JAPANESE_GRAMMAR = NoteTypeDef(
    name="Japanese Grammar",
    fields=["Pattern", "Meaning", "Structure", "Nuance", "Examples", "ExampleSpeech", "Notes", "AddReverse"],
    flag_fields={"add_reverse": "AddReverse"},
    suggested={
        "default": {"Pattern": "{term}", "Meaning": "{summary}", "Structure": "{structure}",
                    "Nuance": "{nuance}", "Examples": "{examples}", "ExampleSpeech": "{example_speech}"},
    },
    description="Pattern -> meaning card, plus an optional reverse card.",
)

NOTE_TYPES: dict[str, NoteTypeDef] = {d.name: d for d in (JAPANESE_VOCAB, JAPANESE_GRAMMAR)}


def build_model_payload(defn: NoteTypeDef, include_tts: bool = True) -> dict:
    """Parameters for AnkiConnect's createModel."""
    return {
        "modelName": defn.name,
        "inOrderFields": list(defn.fields),
        "css": CSS,
        "isCloze": False,
        "cardTemplates": defn.templates(include_tts),
    }


def create_note_type(client, defn: NoteTypeDef, include_tts: bool = True) -> bool:
    """Create the note type in Anki. Returns False (and changes nothing) if one with that name exists."""
    if defn.name in (client.call("modelNames") or []):
        return False
    client.call("createModel", **build_model_payload(defn, include_tts))
    return True


def flag_templates(note_type: str, settings: dict[str, bool]) -> dict[str, str]:
    """Field templates that switch on the optional cards, e.g. {"AddReverse": "y"}."""
    defn = NOTE_TYPES.get(note_type)
    if not defn:
        return {}
    return {field_name: "y" for key, field_name in defn.flag_fields.items() if settings.get(key)}

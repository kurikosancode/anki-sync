"""A tiny in-memory stand-in for AnkiConnect, used by the tests."""
import re


class FakeAnki:
    def __init__(self, notes=None):
        # notes: list of (deck, {"Field": "value"}, [tags])
        self.notes: dict[int, dict] = {}
        self.cards: dict[int, dict] = {}
        self.decks = {"Default"}
        self.models: dict[str, list[str]] = {"Basic": ["Front", "Back"]}
        self.calls: list[tuple] = []
        self._next = 1000
        for deck, fields, tags in (notes or []):
            self._add(deck, fields, tags, "Basic")

    def _new_id(self):
        self._next += 1
        return self._next

    def _add(self, deck, fields, tags, model):
        nid = self._new_id()
        cid = self._new_id()
        self.notes[nid] = {
            "noteId": nid, "modelName": model, "tags": list(tags), "cards": [cid],
            "fields": {k: {"value": v, "order": i} for i, (k, v) in enumerate(fields.items())},
        }
        self.cards[cid] = {"cardId": cid, "deckName": deck, "noteId": nid}
        self.decks.add(deck)
        return nid

    def snapshot(self):
        """Comparable view of the collection."""
        return sorted(
            (self.cards[c]["deckName"], tuple(v["value"] for v in n["fields"].values()), tuple(sorted(n["tags"])), n["modelName"])
            for n in self.notes.values() for c in n["cards"]
        )

    def call(self, action, **p):
        self.calls.append((action, p))
        fn = getattr(self, "_" + action, None)
        if fn is None:
            raise RuntimeError(f"FakeAnki: unsupported action {action}")
        return fn(**p)

    # ---- actions
    def _deckNames(self):
        return sorted(self.decks)

    def _modelNames(self):
        return sorted(self.models)

    def _modelFieldNames(self, modelName):
        return list(self.models[modelName])

    def _createModel(self, modelName, inOrderFields, css, cardTemplates, isCloze=False):
        if modelName in self.models:
            raise RuntimeError("Model name already exists")
        self.models[modelName] = list(inOrderFields)
        self.created_models = getattr(self, "created_models", {})
        self.created_models[modelName] = {"css": css, "cardTemplates": cardTemplates}
        return {"name": modelName}

    def _createDeck(self, deck):
        self.decks.add(deck)
        return 1

    def _findNotes(self, query):
        deck = re.search(r'deck:"([^"]+)"', query)
        rest = re.sub(r'deck:"[^"]+"', "", query).strip()
        m = re.match(r'(?:(\w+):)?"(.*)"$', rest)
        field, term = (m.group(1), m.group(2)) if m else (None, rest)
        out = []
        for nid, n in self.notes.items():
            if deck and not any(self.cards[c]["deckName"] == deck.group(1) for c in n["cards"]):
                continue
            vals = [n["fields"][field]["value"]] if field and field in n["fields"] else (
                [] if field else [f["value"] for f in n["fields"].values()])
            if any(term.lower() in v.lower() for v in vals):
                out.append(nid)
        return out

    def _notesInfo(self, notes):
        return [dict(self.notes[n]) for n in notes if n in self.notes]

    def _findCards(self, query):
        ids = [int(x) for x in query.replace("nid:", "").split(",") if x]
        return [c for n in ids if n in self.notes for c in self.notes[n]["cards"]]

    def _cardsInfo(self, cards):
        return [dict(self.cards[c]) for c in cards]

    def _changeDeck(self, cards, deck):
        for c in cards:
            self.cards[c]["deckName"] = deck
        self.decks.add(deck)

    def _addTags(self, notes, tags):
        for n in notes:
            for t in tags.split():
                if t not in self.notes[n]["tags"]:
                    self.notes[n]["tags"].append(t)

    def _addNote(self, note):
        model = note["modelName"]
        if model not in self.models:
            raise RuntimeError(f"model was not found: {model}")
        unknown = [f for f in note["fields"] if f not in self.models[model]]
        if unknown:
            raise RuntimeError(f"cannot create note because it contains unknown field(s): {unknown}")
        fields = {name: note["fields"].get(name, "") for name in self.models[model]}
        return self._add(note["deckName"], fields, note.get("tags", []), model)

    def _updateNoteFields(self, note):
        for name, value in note["fields"].items():
            self.notes[note["id"]]["fields"][name]["value"] = value

    def _removeTags(self, notes, tags):
        drop = set(tags.split())
        for n in notes:
            if n in self.notes:
                self.notes[n]["tags"] = [t for t in self.notes[n]["tags"] if t not in drop]

    def _deleteNotes(self, notes):
        for n in notes:
            for c in self.notes.get(n, {}).get("cards", []):
                self.cards.pop(c, None)
            self.notes.pop(n, None)

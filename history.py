"""Sync history: records what each sync changed so that any sync can be undone."""

import json
import os
from dataclasses import dataclass, field
from datetime import datetime

MAX_RECORDS = 50


def load_history(path: str) -> list[dict]:
    if not os.path.exists(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return []
    return [r for r in data if isinstance(r, dict)] if isinstance(data, list) else []


def save_history(path: str, records: list[dict]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(records[-MAX_RECORDS:], f, ensure_ascii=False, indent=2)


def append_record(path: str, record: dict) -> None:
    records = load_history(path)
    records.append(record)
    save_history(path, records)


def make_record(opts, res, profile: str = "", now: datetime | None = None) -> dict:
    now = now or datetime.now()
    return {
        "time": now.isoformat(timespec="seconds"),
        "profile": profile,
        "dry_run": bool(opts.dry_run),
        "sync_mode": opts.sync_mode,
        "source_deck": opts.source_deck,
        "target_deck": opts.target_deck,
        "counts": {"moved": res.moved, "created": res.created, "skipped": res.skipped,
                   "errors": res.errors, "updated": res.updated},
        "moved_cards": res.moved_hist,
        "created_notes": res.created_hist,
        "updated_notes": res.updated_hist,
        "tagged_notes": res.tagged_hist,
        "rows": res.rows,
        "log": res.log,
        "undone": False,
    }


def record_has_changes(rec: dict) -> bool:
    return any(rec.get(k) for k in ("moved_cards", "created_notes", "updated_notes", "tagged_notes"))


def record_summary(rec: dict) -> str:
    c = rec.get("counts") or {}
    if c:
        parts = [f"{c.get('moved', 0)} moved", f"{c.get('created', 0)} created"]
        if c.get("updated"):
            parts.append(f"{c['updated']} updated")
        if c.get("skipped"):
            parts.append(f"{c['skipped']} skipped")
        if c.get("errors"):
            parts.append(f"{c['errors']} errors")
        return ", ".join(parts)
    return f"{len(rec.get('moved_cards') or [])} moved, {len(rec.get('created_notes') or [])} created"


def record_time(rec: dict) -> str:
    t = rec.get("time")
    if not t:
        return "(older sync)"
    try:
        return datetime.fromisoformat(t).strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return str(t)


def describe_undo(rec: dict) -> list[str]:
    lines = []
    if rec.get("moved_cards"):
        lines.append(f"Move {len(rec['moved_cards'])} card(s) back to their previous deck(s)")
    if rec.get("created_notes"):
        lines.append(f"Delete {len(rec['created_notes'])} created note(s)")
    if rec.get("updated_notes"):
        lines.append(f"Restore the old field text on {len(rec['updated_notes'])} note(s)")
    if rec.get("tagged_notes"):
        lines.append(f"Remove the added tags from {len(rec['tagged_notes'])} note(s)")
    return lines


@dataclass
class UndoResult:
    restored_cards: int = 0
    deleted_notes: int = 0
    restored_notes: int = 0
    untagged_notes: int = 0
    errors: list[str] = field(default_factory=list)


def undo_record(client, rec: dict) -> UndoResult:
    """Reverse one sync. Each step is independent, so a note you already deleted by hand
    doesn't stop the rest from being undone."""
    out = UndoResult()

    for item in rec.get("updated_notes") or []:
        try:
            client.call("updateNoteFields", note={"id": item["noteId"], "fields": item["oldFields"]})
            out.restored_notes += 1
        except Exception as exc:
            out.errors.append(f"restore note {item.get('noteId')}: {exc}")

    for item in rec.get("tagged_notes") or []:
        try:
            client.call("removeTags", notes=[item["noteId"]], tags=" ".join(item["tags"]))
            out.untagged_notes += 1
        except Exception as exc:
            out.errors.append(f"remove tags on note {item.get('noteId')}: {exc}")

    by_deck: dict[str, list[int]] = {}
    for item in rec.get("moved_cards") or []:
        if item.get("previousDeck") and item.get("cardId") is not None:
            by_deck.setdefault(item["previousDeck"], []).append(item["cardId"])
    for deck, cards in by_deck.items():
        try:
            client.call("changeDeck", cards=cards, deck=deck)
            out.restored_cards += len(cards)
        except Exception as exc:
            out.errors.append(f"move cards back to '{deck}': {exc}")

    created = rec.get("created_notes") or []
    if created:
        try:
            client.call("deleteNotes", notes=created)
            out.deleted_notes += len(created)
        except Exception as exc:
            out.errors.append(f"delete created notes: {exc}")
    return out

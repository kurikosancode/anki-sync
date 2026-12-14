"""Plain-text and CSV reports of a sync (or dry run)."""

import csv
import io


def build_report_text(title: str, log: list[str]) -> str:
    return title + "\n" + "=" * len(title) + "\n" + "\n".join(log) + "\n"


def build_report_csv(rows: list[dict]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["#", "Word", "Result", "Detail", "Section"])
    for r in rows:
        writer.writerow([r.get("idx", ""), r.get("word", ""), r.get("kind", ""), r.get("text", ""), r.get("section", "")])
    return buf.getvalue()

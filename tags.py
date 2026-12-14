"""Tag templates: {date}, {month}, {year}, {profile}, {section} are filled in per row."""

import re

_TOKEN = re.compile(r"\{(\w+)\}")


def _tag_safe(value: str) -> str:
    """Anki tags can't contain spaces or commas."""
    return re.sub(r"[,;]+", "", re.sub(r"\s+", "_", value.strip()))


def expand_tags(tags: list[str], row: dict, context: dict) -> list[str]:
    """Fill tokens in each tag. A tag whose token is empty or unknown is dropped
    (so '{section}' never becomes an empty tag)."""
    values = dict(context)
    values["section"] = row.get("section", "") or ""
    out: list[str] = []
    for tag in tags:
        if "{" not in tag:
            out.append(tag)
            continue
        missing = False

        def fill(m: re.Match) -> str:
            nonlocal missing
            value = str(values.get(m.group(1), "") or "")
            if not value:
                missing = True
            return _tag_safe(value)

        expanded = _TOKEN.sub(fill, tag)
        if expanded and not missing:
            out.append(expanded)
    return list(dict.fromkeys(out))

"""Which row of the Rows panel a sync status belongs to."""


def resolve_status_index(idx: int, label: str, labels: list[str],
                         taken: set[int] | frozenset = frozenset()) -> int | None:
    """Page sync numbers each section's rows from 0, so the index alone can point at
    the wrong row (and sections run in priority order, not editor order). The row's
    label is the reliable key; the index is only used for rows without a label.

    -> index into labels, or None when the row isn't shown in the panel.
    """
    if not label:
        return idx if 0 <= idx < len(labels) else None
    matches = [i for i, lbl in enumerate(labels) if lbl == label]
    if not matches:
        return None
    if idx in matches and idx not in taken:
        return idx
    # several rows can share a label: give each status its own row
    free = next((i for i in matches if i not in taken), None)
    if free is not None:
        return free
    return idx if idx in matches else None

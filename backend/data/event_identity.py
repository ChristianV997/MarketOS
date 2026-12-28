"""backend.data.event_identity — a stable identity for an event-log row.

Rows are re-read from the log many times, across restarts and after old rows
are trimmed, so a position in the log can't say whether a row was already
counted. New rows carry their own ``event_id``. Rows written before ids existed
are identified by the outcome fields that never change after logging.
"""
from __future__ import annotations

import hashlib
import json
import uuid
from typing import Any


def new_event_id() -> str:
    return uuid.uuid4().hex


def _number(value: Any) -> float | None:
    # The state database stores these as 32-bit floats, so compare 4 decimals.
    try:
        return round(float(value), 4)
    except (TypeError, ValueError):
        return None


def event_row_key(row: dict[str, Any]) -> str:
    """Return the row's id, or a fingerprint of its content if it has none."""
    event_id = row.get("event_id")
    if event_id:
        return str(event_id)
    content = [str(row.get(name) or "") for name in ("product", "hook", "angle", "ts")]
    content += [_number(row.get(name)) for name in
                ("roas", "cost", "revenue", "ctr", "cvr", "prediction")]
    return "row-" + hashlib.sha256(json.dumps(content).encode("utf-8")).hexdigest()

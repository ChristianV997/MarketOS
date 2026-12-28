"""core.content.feedback_ledger — turn event rows into evidence exactly once.

The feedback worker re-reads the tail of the event log on every run. Playbook
confidence rises with the evidence count and opens the paid-launch gate, so a
row that was counted must never count again, also after a restart. The ledger
keeps the identities of counted rows in state/feedback_counted.json.
"""
from __future__ import annotations

import logging
from threading import Lock

from backend.core.persistence import load_json, save_json_atomic, state_path
from backend.data.event_identity import event_row_key

_log = logging.getLogger(__name__)

_LEDGER_PATH = state_path("feedback_counted.json")
_MAX_KEYS = 5000  # far more than the rows the worker reads in one run


class FeedbackLedger:
    """Identities of the event rows already counted as evidence."""

    def __init__(self, path: str = _LEDGER_PATH) -> None:
        self._lock = Lock()
        self._path = path
        saved = load_json(path)
        keys = saved.get("keys", []) if isinstance(saved, dict) else []
        self._keys: dict[str, None] = dict.fromkeys(str(k) for k in keys)

    def __contains__(self, key: str) -> bool:
        with self._lock:
            return key in self._keys

    def add(self, keys: list[str]) -> None:
        with self._lock:
            self._keys.update(dict.fromkeys(keys))
            for old in list(self._keys)[:-_MAX_KEYS]:
                del self._keys[old]
            if not save_json_atomic(self._path, {"keys": list(self._keys)}):
                _log.warning("feedback_ledger_not_saved keys=%d", len(self._keys))


feedback_ledger = FeedbackLedger()


def collect_feedback(rows: list[dict], phase: str) -> dict[str, int]:
    """Learn patterns and playbooks from the rows not counted before.

    A product learns while the window holds a win for it. Its other rows count
    too, or its ROAS estimate would be an average of wins only; until a win
    appears they stay uncounted.
    """
    from core.content.feedback import batch_classify, classify_video, engagement_score
    from core.content.patterns import extract_patterns, pattern_store
    from core.content.playbook import generate_playbook, playbook_memory

    window = {event_row_key(row): row for row in rows}
    fresh = {key: row for key, row in window.items() if key not in feedback_ledger}
    winning = {row.get("product") for row in window.values()
               if classify_video(row) == "WINNER"}

    # Marked before learning: a crash in between loses evidence, never doubles it.
    counted = [key for key, row in fresh.items() if row.get("product") in winning]
    if counted:
        feedback_ledger.add(counted)

    classified = batch_classify(list(fresh.values()))
    winners = [e for e in classified if e["label"] == "WINNER"]
    if winners:
        pattern_store.update(extract_patterns(winners))

    for product in filter(None, winning):
        events = [e for e in classified if e.get("product") == product]
        if not events:
            continue
        playbook = generate_playbook(product, events, phase)
        # New rows may all be losses: rank hooks and angles over the whole window.
        patterns = extract_patterns([
            {**row, "eng_score": engagement_score(row)}
            for row in window.values() if row.get("product") == product
        ])
        playbook.top_hooks = patterns["top_hooks"][:3]
        playbook.top_angles = patterns["top_angles"][:3]
        playbook_memory.upsert(playbook)
    return {"classified": len(classified), "winners": len(winners)}

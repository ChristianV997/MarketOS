import os
import subprocess
import sys
import time
from pathlib import Path

from backend.integrations.medusa import MedusaCommerceAdapter
from backend.integrations.postiz import PostizPublisherAdapter
from backend.integrations.webhook_dedup import WebhookEventLedger


def test_webhook_ledger_accepts_once_and_is_source_scoped():
    ledger = WebhookEventLedger()
    assert ledger.accept("medusa", "evt-1") is True
    assert ledger.accept("medusa", "evt-1") is False
    assert ledger.accept("postiz", "evt-1") is True
    assert ledger.accept("medusa", "") is False


def test_sidecar_adapters_expose_webhook_deduplication():
    medusa = MedusaCommerceAdapter()
    postiz = PostizPublisherAdapter()
    assert medusa.accept_webhook("order-1") is True
    assert medusa.accept_webhook("order-1") is False
    assert postiz.accept_webhook("post-1") is True
    assert postiz.accept_webhook("post-1") is False


def test_webhook_ledger_can_persist_across_instances(tmp_path: Path):
    db_path = str(tmp_path / "webhooks.sqlite")
    first = WebhookEventLedger(db_path=db_path)
    second = WebhookEventLedger(db_path=db_path)
    assert first.accept("medusa", "evt-persisted") is True
    assert second.accept("medusa", "evt-persisted") is False


def test_webhook_ledger_can_release_failed_delivery(tmp_path: Path):
    db_path = str(tmp_path / "webhooks.sqlite")
    ledger = WebhookEventLedger(db_path=db_path)
    assert ledger.accept("postiz", "evt-failed") is True
    ledger.release("postiz", "evt-failed")
    assert ledger.accept("postiz", "evt-failed") is True


def test_webhook_ledger_persistence_is_restart_safe(tmp_path: Path):
    db_path = str(tmp_path / "webhooks.sqlite")
    first = WebhookEventLedger(db_path=db_path, ttl_s=3600)
    assert first.accept("medusa", "evt-restart") is True
    second = WebhookEventLedger(db_path=db_path, ttl_s=3600)
    assert second.accept("medusa", "evt-restart") is False


_RACE = """
import sys, time
from backend.integrations.webhook_dedup import WebhookEventLedger
ledger, start, accepted = WebhookEventLedger(db_path=sys.argv[1]), float(sys.argv[2]), 0
for i in range(200):
    while time.time() < start + i * 0.004:
        pass
    accepted += ledger.accept("medusa", f"evt-{i}")
print(accepted)
"""


def test_one_process_accepts_an_event_that_reaches_several_at_once(tmp_path: Path):
    root = Path(__file__).resolve().parents[1]
    args = [sys.executable, "-c", _RACE, str(tmp_path / "webhooks.sqlite"), str(time.time() + 3)]
    workers = [subprocess.Popen(args, cwd=root, env={**os.environ, "PYTHONPATH": str(root)},
                                stdout=subprocess.PIPE, text=True) for _ in range(4)]
    assert sum(int(worker.communicate(timeout=60)[0]) for worker in workers) == 200


def test_a_delivery_released_by_another_process_can_be_retried_here(tmp_path: Path):
    db_path = str(tmp_path / "webhooks.sqlite")
    first, second = WebhookEventLedger(db_path=db_path), WebhookEventLedger(db_path=db_path)
    assert first.accept("postiz", "evt-1") is True
    second.release("postiz", "evt-1")
    assert first.accept("postiz", "evt-1") is True

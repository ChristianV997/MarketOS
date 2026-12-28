"""The owner's daily ad cap counts every launch once, and only grows on money that is real."""
from __future__ import annotations

import pytest

from backend.dropship import launch_policy
from backend.metrics import campaign_metrics
from backend.risk import gate, profit_budget


@pytest.fixture(autouse=True)
def engine(monkeypatch, tmp_path):
    from core.risk.global_risk_engine import GlobalRiskEngine

    monkeypatch.delenv("DROPSHIP_BASE_DAILY_CAP", raising=False)
    monkeypatch.setattr("backend.core.persistence.STATE_DIR", str(tmp_path))
    monkeypatch.setattr(campaign_metrics, "_METRICS_PATH", tmp_path / "campaign_metrics.jsonl")
    engine = GlobalRiskEngine(max_daily_spend=1000.0)
    monkeypatch.setattr(gate, "_engine", lambda: engine)
    monkeypatch.setattr(gate, "_capital_context", lambda: (0.0, 0.0))
    return engine


def room() -> float:
    return gate.check_caps(100.0)["adjusted_amount"]


# ── running dropship budgets and the 24h spend log ──────────────────────────

def dropship_launch(monkeypatch, budget, *, extra=()):
    """Run the real launch_candidate() with the store and ad platform stubbed."""
    from backend import dropship

    def launch_product(_build, budget_daily, platforms):
        gate.record_spend(budget)
        return {"status": "ok", "campaigns": [
            {"platform": "meta", "campaign_id": "c_1", "status": "live", "budget": budget}, *extra]}

    monkeypatch.setattr("backend.creation.build_product", lambda _v: {"status": "ok", "page": {}})
    monkeypatch.setattr("backend.launch.launch_product", launch_product)
    result = dropship.launch_candidate({"product": "mug", "verdict": {"product": "mug"}}, budget_daily=budget)
    assert result["launch_status"] == "ok"


def age_launches(seconds):
    data = launch_policy._load(launch_policy._LAUNCHES)
    for launch in data["launches"]:
        launch["ts"] -= seconds
    launch_policy.save_json_atomic(launch_policy.state_path(launch_policy._LAUNCHES), data)


def test_an_older_running_campaign_and_todays_other_launch_add_up():
    launch_policy.record_launch("mug", [{"campaign_id": "c_1", "platform": "meta", "budget": 8.0}], dry_run=False)
    gate.record_spend(8.0)
    assert room() == 0.0


def test_a_dropship_launch_made_today_is_counted_once(monkeypatch):
    dropship_launch(monkeypatch, 8.0)
    assert room() == 2.0
    gate.record_spend(1.5)
    assert room() == 0.5


def test_the_launch_still_counts_once_its_log_entry_is_gone(monkeypatch, engine):
    dropship_launch(monkeypatch, 8.0)
    engine._spend_log.clear()
    age_launches(86_400)
    gate.record_spend(1.5)
    assert room() == 0.5


def test_a_campaign_that_never_reached_the_log_adds_to_it(monkeypatch):
    dropship_launch(monkeypatch, 3.0, extra=[
        {"platform": "meta", "campaign_id": "c_2", "status": "error", "budget": 3.0}])
    gate.record_spend(2.0)
    assert room() == 2.0


def test_a_budget_raised_after_launch_is_never_undercounted(monkeypatch):
    dropship_launch(monkeypatch, 4.0)
    launch_policy.update_campaign("c_1", budget=6.0)
    gate.record_spend(3.0)  # by another launch
    assert room() <= 1.0


# ── orders that may raise the cap ───────────────────────────────────────────

GOOD_ROW = '{"campaign_id": "c_1", "spend_usd": 5.0, "timestamp": 1.0}\n'

@pytest.fixture
def add_order(monkeypatch, tmp_path):
    from backend.commerce.catalog import product_catalog
    from backend.data.repositories import order_repository as repo_module
    from backend.data.repositories.order_repository import CommerceOrder, OrderRepository

    repository = OrderRepository(str(tmp_path / "orders.db"))
    monkeypatch.setattr(repo_module, "order_repository", repository)
    monkeypatch.setattr(product_catalog, "get", lambda _pid: type("Entry", (), {"landed_cost": 10.0})())

    def add(order_id="cs_live_1", currency="usd"):
        repository.record_order(CommerceOrder(
            order_id=order_id, source="stripe", brand_id="b", product_id="p", qty=1,
            amount=1000.0, currency=currency, customer_id="c"))
        repository.update_fulfillment(order_id, "PLACED")

    return add


@pytest.mark.parametrize("currency", ["usd", "USD"])
def test_a_real_order_in_the_store_currency_raises_the_cap(add_order, currency):
    add_order(currency=currency)
    campaign_metrics._METRICS_PATH.write_text(GOOD_ROW)  # spend proven, not assumed
    assert profit_budget.daily_cap() > 100.0


def test_a_missing_metric_log_keeps_the_base_cap(add_order):
    # No log is not proof of zero spend (review on PR 581).
    add_order()
    assert not campaign_metrics._METRICS_PATH.exists()
    assert profit_budget.daily_cap() == 10.0


@pytest.mark.parametrize("order_id", ["cs_test_a1", "dry_1", "test_1"])
def test_a_test_order_does_not_raise_the_cap(add_order, order_id):
    add_order(order_id=order_id)
    assert profit_budget.daily_cap() == 10.0


@pytest.mark.parametrize("currency", ["mxn", "jpy", "eur", "", None])
def test_an_order_in_another_or_unknown_currency_does_not_raise_the_cap(add_order, currency):
    add_order(currency=currency)
    assert profit_budget.daily_cap() == 10.0


def test_ingest_does_not_invent_a_missing_currency(add_order):
    from backend.commerce.orders import ingest_order
    from backend.data.repositories.order_repository import order_repository

    ingest_order("stripe", {"order_id": "cs_live_9", "product_id": "p", "amount": 1000.0})
    assert order_repository.get_order("cs_live_9").currency == ""


# ── ad spend that can't be read ─────────────────────────────────────────────


def test_a_readable_metric_log_lets_the_cap_grow(add_order):
    add_order()
    campaign_metrics._METRICS_PATH.write_text(GOOD_ROW)
    assert profit_budget.daily_cap() > 100.0


@pytest.mark.parametrize("damage", [
    b'{"campaign_id": "c_2", "spend_usd": 90', b"\xff\xfe\x00", b"[]", b"7",
    b'{"campaign_id": "c_2", "timestamp": 1.0}',
    b'{"campaign_id": "c_2", "spend_usd": null, "timestamp": 1.0}',
    b'{"campaign_id": "c_2", "spend_usd": NaN, "timestamp": 1.0}',
    b'{"campaign_id": "c_2", "spend_usd": -Infinity, "timestamp": 1.0}',
])
def test_a_damaged_metric_log_keeps_the_base_cap(add_order, damage):
    add_order()
    campaign_metrics._METRICS_PATH.write_bytes(GOOD_ROW.encode() + damage + b"\n")
    assert profit_budget.daily_cap() == 10.0


def test_an_unreadable_metric_log_keeps_the_base_cap(add_order):
    add_order()
    campaign_metrics._METRICS_PATH.mkdir()  # opening it fails, whoever runs the tests
    assert profit_budget.daily_cap() == 10.0


# ── direct TikTok creates ───────────────────────────────────────────────────

@pytest.fixture
def tiktok(monkeypatch):
    """Live TikTok mode with the platform call stubbed; returns the budgets sent."""
    from backend.integrations import tiktok_ads
    from connectors import tiktok_ads as connector

    sent: list[float] = []

    def post(path, payload):
        sent.append(payload["budget"])
        return {"code": 0, "data": {"campaign_id": f"c_{len(sent)}"}}

    monkeypatch.setattr(tiktok_ads, "_DRY_RUN", False)
    monkeypatch.setattr(tiktok_ads, "_post", post)
    monkeypatch.setattr(connector, "ACCESS_TOKEN", "t")
    monkeypatch.setattr(connector, "ADVERTISER_ID", "a")
    return sent


def via_connector(budget):
    from connectors.tiktok_ads import create_campaign
    return create_campaign("c", budget=budget)


def via_ads_launch(budget):
    from core.execution.ads_launch import launch_ads_for_product
    return launch_ads_for_product("mug", budget=budget)


DIRECT = pytest.mark.parametrize("create", [via_connector, via_ads_launch])


@DIRECT
def test_a_direct_create_is_held_to_the_cap_and_counted(live_approved, tiktok, engine, create):
    assert create(50.0)["status"] == "created"
    assert tiktok == [10.0]
    assert engine.today_spend() == 10.0
    assert create(50.0) == {"campaign_id": "", "status": "error"}
    assert tiktok == [10.0]


@DIRECT
def test_a_direct_create_obeys_the_kill_switch(live_approved, tiktok, engine, create):
    engine.activate_kill_switch("test")
    assert create(5.0)["status"] == "error"
    assert tiktok == []


@DIRECT
def test_a_direct_create_needs_approval(tiktok, engine, create):
    assert create(5.0)["status"] == "error"
    assert tiktok == []
    assert engine.today_spend() == 0.0


@DIRECT
def test_a_dry_run_create_is_not_counted_as_spend(monkeypatch, tiktok, engine, create):
    from backend.integrations import tiktok_ads
    monkeypatch.setattr(tiktok_ads, "_DRY_RUN", True)
    assert create(50.0)["status"] == "created"
    assert tiktok == [50.0]
    assert engine.today_spend() == 0.0


def test_a_playbook_launch_is_still_counted_once(live_approved, tiktok, engine):
    from backend.integrations.tiktok_ads import launch_from_playbook
    launch_from_playbook({"product": "mug", "estimated_roas": 0.1, "video_ids": ["v1"]})
    assert engine.today_spend() == tiktok[0] == 5.0

"""The direct ad connectors obey the kill switch and daily cap once approval opens.

Approval is forced on by the ``live_approved`` fixture and HTTP is stubbed.
"""
from __future__ import annotations

import pytest

from backend.integrations import adobe_ajo
from backend.risk import gate
from core.ads.meta import create_ad
from core.ads.tiktok import create_campaign
from core.risk.global_risk_engine import GlobalRiskEngine

pytestmark = pytest.mark.usefixtures("live_approved")


class Reply:
    content = b"{}"

    def __init__(self, body):
        self.body = body

    def raise_for_status(self):
        pass

    def json(self):
        return self.body


@pytest.fixture(autouse=True)
def engine(monkeypatch):
    engine = GlobalRiskEngine(max_daily_spend=100.0)
    monkeypatch.setattr(gate, "_engine", lambda: engine)
    monkeypatch.setattr("core.risk.global_risk_engine.global_risk_engine", engine)
    monkeypatch.setattr(gate, "_capital_context", lambda: (0.0, 0.0))
    return engine


@pytest.fixture
def http(monkeypatch):
    """Records each write; set ``http.reply`` to a body or an exception."""
    import requests

    class Http:
        reply: object = {}
        sent: list = []

    Http.sent = []

    def send(_url, json=None, data=None, **_kwargs):
        Http.sent.append(json if json is not None else data)
        if isinstance(Http.reply, Exception):
            raise Http.reply
        return Reply(Http.reply)

    monkeypatch.setattr(requests, "post", send)
    monkeypatch.setattr(requests, "patch", send)
    monkeypatch.setattr(adobe_ajo, "_is_configured", lambda: True)
    monkeypatch.setattr(adobe_ajo, "_headers", dict)
    return Http


def tiktok(budget=40.0, **extra):
    return create_campaign("t", {"name": "c", "budget": budget, **extra})


def meta(daily_budget=40.0):
    return create_ad("act", "t", {"name": "a"}, daily_budget=daily_budget)


def adobe(current_budget=40.0, multiplier=2.0):
    return adobe_ajo.scale_campaign("c1", multiplier, current_budget=current_budget)


LAUNCHES = pytest.mark.parametrize("launch", [tiktok, meta, adobe])


@LAUNCHES
def test_kill_switch_stops_the_write(http, engine, launch):
    engine.activate_kill_switch("test")
    assert "error" in launch()
    assert http.sent == []


@LAUNCHES
def test_a_spent_daily_cap_stops_the_write(http, engine, launch):
    engine.record_spend(100.0)
    assert "error" in launch()
    assert http.sent == []


@LAUNCHES
def test_a_write_uses_up_the_daily_cap(http, engine, launch):
    assert "error" not in launch()
    assert engine.today_spend() == 40.0
    launch()
    launch()
    launch()
    assert engine.today_spend() <= 100.0


@LAUNCHES
def test_an_unanswered_write_still_counts(http, engine, launch):
    http.reply = TimeoutError("no answer")
    assert "error" in launch()
    assert engine.today_spend() == 40.0


@LAUNCHES
@pytest.mark.parametrize("amount", [None, "40", True, float("nan"), float("inf"), 0.0, -5.0])
def test_an_unusable_budget_is_refused(http, engine, launch, amount):
    assert "error" in launch(amount)
    assert http.sent == []
    assert engine.today_spend() == 0.0


def test_tiktok_budget_is_cut_to_what_is_left(http, engine):
    engine.record_spend(75.0)
    payload = {"name": "c", "budget": 40.0}
    create_campaign("t", payload)
    assert http.sent == [{"name": "c", "budget": 25.0, "budget_mode": "BUDGET_MODE_DAY"}]
    assert payload == {"name": "c", "budget": 40.0}


@pytest.mark.parametrize("mode", ["BUDGET_MODE_INFINITE", "BUDGET_MODE_DYNAMIC_DAILY_BUDGET", None])
def test_tiktok_refuses_a_budget_mode_that_does_not_bind(http, mode):
    assert tiktok(budget_mode=mode) == {"error": "budget_unknown"}
    assert http.sent == []


def test_a_platform_refusal_spends_nothing(http, engine):
    http.reply = {"code": 40002, "message": "bad"}
    tiktok()
    http.reply = {"error": {"message": "bad"}}
    meta()
    assert len(http.sent) == 2
    assert engine.today_spend() == 0.0


def test_meta_refuses_an_ad_whose_ad_set_is_over_the_cap(http, engine):
    """An ad cannot shrink its ad set's budget, so a partial allowance is a refusal."""
    engine.record_spend(75.0)
    assert "error" in meta()
    assert http.sent == []


def test_adobe_multiplier_is_cut_to_what_is_left(http, engine):
    engine.record_spend(90.0)
    result = adobe(current_budget=30.0, multiplier=2.0)
    assert http.sent == [{"budgetMultiplier": 1.3333}]
    assert result["budget_multiplier"] == 1.3333
    assert engine.today_spend() == 100.0


@pytest.mark.parametrize("multiplier", [1.0, -1.0, float("nan"), float("inf")])
def test_adobe_refuses_a_multiplier_that_is_not_an_increase(http, multiplier):
    assert "error" in adobe(multiplier=multiplier)
    assert http.sent == []


def test_adobe_refuses_an_increase_of_unknown_size(http):
    assert adobe_ajo.apply_decision("c1", "scale", 1.5) == {
        "status": "blocked", "error": "budget_unknown", "campaign_id": "c1"}
    assert http.sent == []


def test_adobe_can_still_cut_and_pause(http, engine):
    engine.record_spend(100.0)
    engine.activate_kill_switch("test")
    adobe_ajo.scale_campaign("c1", 0.5)
    adobe_ajo.pause_campaign("c1")
    assert http.sent == [{"budgetMultiplier": 0.5}, {"status": "STOPPED"}]
    assert engine.today_spend() == 100.0

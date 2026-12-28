"""The Meta client on the real SDK with only the HTTP transport faked.

Stubbing the SDK classes hid that the calls did not exist in the installed SDK,
so nothing here replaces anything above ``requests``' HTTP adapter.
"""
from __future__ import annotations

import json
from urllib.parse import parse_qs, urlsplit

import pytest
import requests

import backend.integrations.meta_ads_client as meta


class FakeGraph:
    """Records every request; ``answer`` maps a path suffix to an id, body or exception."""

    def __init__(self):
        self.sent: list[tuple[str, str, dict]] = []
        self.answer: dict[str, object] = {}

    def send(self, _adapter, request, **kwargs):
        assert kwargs.get("timeout"), "every call to Meta needs a timeout"
        path = urlsplit(request.url).path.split("/", 2)[-1].strip("/")
        body = {k: v[0] for k, v in parse_qs(request.body or "").items()}
        self.sent.append((request.method, path, body))
        answer = self.answer.get(path.rsplit("/", 1)[-1], {"success": True})
        if isinstance(answer, list):
            answer = answer.pop(0)
        if isinstance(answer, Exception):
            raise answer
        if callable(answer):
            answer = answer(body)
        response = requests.Response()
        response.status_code = 200
        response.request, response.url = request, request.url
        response._content = json.dumps(answer).encode()
        return response

    def writes(self):
        return [(path, body) for method, path, body in self.sent if method == "POST"]


@pytest.fixture
def graph(monkeypatch):
    from facebook_business.api import FacebookAdsApi

    fake = FakeGraph()
    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", lambda self, req, **kw: fake.send(self, req, **kw))
    monkeypatch.setattr("backend.integrations.retry_middleware.time.sleep", lambda _s: None)
    monkeypatch.setenv("META_DRY_RUN", "false")
    monkeypatch.setattr(meta, "ACCESS_TOKEN", "FAKE-TOKEN-NOT-REAL")
    monkeypatch.setattr(meta, "AD_ACCOUNT_ID", "123")
    monkeypatch.setattr(meta, "_api_initialized", False)
    monkeypatch.setattr(FacebookAdsApi, "_default_api", None)
    return fake


@pytest.mark.usefixtures("live_approved")
class TestCreates:
    @pytest.mark.parametrize("account", ["123", "act_123", " act_123 "])
    def test_campaign_and_ad_set_reach_the_account_paused_in_cents(self, graph, monkeypatch, account):
        monkeypatch.setattr(meta, "AD_ACCOUNT_ID", account)
        graph.answer = {"campaigns": {"id": "c1"}, "adsets": {"id": "s1"}}

        assert meta.create_campaign("Lamp") == "c1"
        assert meta.create_ad_set("c1", "Lamp set", daily_budget=10.0) == "s1"

        (campaign_path, campaign), (set_path, ad_set) = graph.writes()
        assert (campaign_path, set_path) == ("act_123/campaigns", "act_123/adsets")
        assert campaign["status"] == ad_set["status"] == "PAUSED"
        assert (ad_set["campaign_id"], ad_set["daily_budget"]) == ("c1", "1000")

    @pytest.mark.parametrize("targeting, sent", [
        (None, {"geo_locations": {"countries": ["US"]}}),
        ({"geo_locations": {"countries": ["MX"]}, "age_min": 25, "age_max": 44},) * 2,
    ])
    def test_ad_set_targeting(self, graph, targeting, sent):
        graph.answer = {"adsets": {"id": "s1"}}
        assert meta.create_ad_set("c1", name="s", targeting=targeting) == "s1"
        assert json.loads(graph.writes()[0][1]["targeting"]) == sent

    def test_the_page_and_pixel_are_sent_when_set(self, graph, monkeypatch):
        monkeypatch.setenv("META_PAGE_ID", "111")
        monkeypatch.setenv("META_PIXEL_ID", "222")
        monkeypatch.setenv("META_AD_IMAGE_URL", "https://shop.example/lamp.jpg")
        graph.answer = {"adsets": {"id": "s1"}, "adcreatives": {"id": "cr1"}, "ads": {"id": "a1"}}

        assert meta.create_ad_set("c1", name="s") == "s1"
        assert meta.create_ad("s1", "Ad", headline="H", body="B", link_url="https://shop.example/p") == "a1"

        (_, ad_set), (_, creative), _ = graph.writes()
        assert json.loads(ad_set["promoted_object"]) == {"pixel_id": "222", "custom_event_type": "PURCHASE"}
        story = json.loads(creative["object_story_spec"])
        assert story["page_id"] == "111"
        assert story["link_data"] == {
            "link": "https://shop.example/p", "name": "H", "message": "B",
            "picture": "https://shop.example/lamp.jpg",
            "call_to_action": {"type": "SHOP_NOW", "value": {"link": "https://shop.example/p"}}}

    def test_ad_is_created_paused_from_its_own_creative(self, graph):
        graph.answer = {"adcreatives": {"id": "cr1"}, "ads": {"id": "a1"}}

        assert meta.create_ad("s1", "Ad", headline="H", body="B", link_url="https://shop.example/p") == "a1"

        (creative_path, creative), (ad_path, ad) = graph.writes()
        assert (creative_path, ad_path) == ("act_123/adcreatives", "act_123/ads")
        assert (creative["title"], creative["body"], creative["object_url"]) == ("H", "B", "https://shop.example/p")
        assert (ad["adset_id"], ad["status"], json.loads(ad["creative"])) == ("s1", "PAUSED", {"creative_id": "cr1"})

    def test_batch_keeps_order_and_blanks_a_failed_ad(self, graph):
        batches = []

        def answer(body):
            calls = json.loads(body["batch"])
            batches.append(calls)
            if calls[0]["relative_url"].endswith("/adcreatives"):
                return [{"code": 200, "body": json.dumps({"id": "cr1"})},
                        {"code": 400, "body": json.dumps({"error": {"message": "bad"}})},
                        {"code": 200, "body": json.dumps({"id": "cr3"})}]
            return [{"code": 200, "body": json.dumps({"id": f"ad-{n}"})} for n, _ in enumerate(calls)]

        graph.answer = {"": answer}
        ads = [{"name": f"n{i}", "headline": f"h{i}", "body": "b", "link_url": "https://x.example"} for i in range(3)]

        assert meta.create_ads_batch("s1", ads) == ["ad-0", "", "ad-1"]
        creatives, created = batches
        assert [c["relative_url"] for c in creatives] == ["act_123/adcreatives"] * 3
        assert [c["relative_url"] for c in created] == ["act_123/ads"] * 2
        bodies = [parse_qs(c["body"]) for c in created]
        assert [b["status"] for b in bodies] == [["PAUSED"]] * 2
        assert [json.loads(b["creative"][0]) for b in bodies] == [{"creative_id": "cr1"}, {"creative_id": "cr3"}]

    @pytest.mark.parametrize("edge, create", [
        ("campaigns", lambda: meta.create_campaign("c")),
        ("adsets", lambda: meta.create_ad_set("c1", "s")),
        ("adcreatives", lambda: meta.create_ad("s1", "a")),
        ("", lambda: meta.create_ads_batch("s1", [{"name": "a"}])),
    ])
    def test_a_create_that_timed_out_is_not_sent_again(self, graph, edge, create):
        """Meta may have made the object before the answer was lost."""
        graph.answer = {edge: requests.exceptions.ReadTimeout("no answer")}

        assert create() == ([] if edge == "" else "")
        assert len(graph.sent) == 1


def test_creates_send_nothing_without_approval(graph):
    assert meta.create_campaign("c") == ""
    assert meta.create_ad_set("c1", "s") == ""
    assert meta.create_ad("s1", "a") == ""
    assert meta.create_ads_batch("s1", [{"name": "a"}]) == []
    assert graph.sent == []


class TestPause:
    def test_pause_reaches_meta(self, graph):
        assert meta.pause_campaign("9001") is True
        assert graph.writes() == [("9001", {"status": "PAUSED"})]

    def test_pause_is_retried_after_a_timeout(self, graph):
        graph.answer = {"9001": [requests.exceptions.ReadTimeout("no answer"), {"success": True}]}
        assert meta.pause_campaign("9001") is True
        assert len(graph.sent) == 2

    @pytest.mark.parametrize("env, token", [("true", "FAKE"), ("false", "")])
    def test_real_campaign_is_not_reported_paused_when_meta_is_not_called(self, graph, monkeypatch, env, token):
        monkeypatch.setenv("META_DRY_RUN", env)
        monkeypatch.setattr(meta, "ACCESS_TOKEN", token)
        assert meta.pause_campaign("9001") is False
        assert meta.pause_campaign("dry_meta_1_1") is True
        assert graph.sent == []


def test_unpaused_campaign_keeps_its_budget_committed(monkeypatch):
    from backend.dropship import launch_policy as policy
    from backend.optimization import budget_scaling as bs

    monkeypatch.setenv("BUDGET_APPLY_LIVE", "true")
    monkeypatch.setenv("META_DRY_RUN", "true")
    policy.record_launch("Lamp", [{"campaign_id": "9001", "platform": "meta", "budget": 10.0}], dry_run=False)

    result = bs.apply_scaling_decisions([
        {"campaign_id": "9001", "platform": "meta", "action": "kill", "source": "dropship_trial",
         "current_budget": 10.0, "new_budget": 0.0}])

    assert result["not_actuated"] == ["9001"]
    assert policy.launch_history()[0]["campaigns"][0]["status"] == "active"
    assert policy.committed_daily_budget() == 10.0


def test_insights_use_the_account_once_and_note_the_read(graph, monkeypatch):
    monkeypatch.setattr(meta, "AD_ACCOUNT_ID", "act_123")
    graph.answer = {"insights": {"data": [{"campaign_id": "9001", "spend": "4.5", "clicks": "2", "impressions": "50"}]}}
    assert meta.get_campaign_lifetime_insights(["9001"])["9001"]["spend"] == 4.5
    assert graph.sent[0][:2] == ("GET", "act_123/insights")
    assert meta.last_spend_read("9001") > 0
    assert meta.last_spend_read("never") == 0.0

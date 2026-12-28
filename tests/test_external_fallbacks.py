from types import SimpleNamespace

import pytest

from backend.integrations import shopify_client
from backend.integrations import meta_ads_client
from backend.core.state import ensure_state_shape
from backend.decision.engine import decide


def _unconfigured_shopify(monkeypatch):
    monkeypatch.setattr(shopify_client, "SHOP_URL", None)
    monkeypatch.setattr(shopify_client, "ACCESS_TOKEN", None)


def test_unconfigured_shopify_is_unavailable_not_made_up_sales(monkeypatch):
    import backend.execution.loop as loop
    from backend.metrics.profitability import _shopify_ground_truth
    from orchestrator.main import _run_metrics_ingestion

    _unconfigured_shopify(monkeypatch)
    spend = {"total_spend": 100.0, "campaigns": [], "source": "live"}
    monkeypatch.setattr(meta_ads_client, "get_ad_spend", lambda **k: spend)
    monkeypatch.setattr(loop, "get_ad_spend", lambda **k: spend)
    monkeypatch.setattr(loop, "_real_roas_cache", None)
    monkeypatch.setattr(loop, "_real_data_counter", 9)

    assert shopify_client.get_orders(last_n_minutes=10) is None
    assert loop._refresh_real_roas() is None
    assert _shopify_ground_truth(7) is None
    metrics = _run_metrics_ingestion()["metrics"]
    assert "real_roas" not in metrics
    assert "shopify_revenue" not in metrics


def test_placeholder_ad_spend_never_becomes_a_real_roas(monkeypatch):
    import backend.execution.loop as loop

    monkeypatch.setattr(loop, "get_orders", lambda **k: [{"total_price": 300.0}])
    monkeypatch.setattr(loop, "get_ad_spend",
                        lambda **k: {"total_spend": 120.0, "campaigns": [], "source": "fallback"})
    monkeypatch.setattr(loop, "_real_roas_cache", None)
    monkeypatch.setattr(loop, "_real_data_counter", 9)

    assert loop._refresh_real_roas() is None


def _broken_shopify(monkeypatch, sdk):
    monkeypatch.setattr(shopify_client, "SHOP_URL", "shop.example")
    monkeypatch.setattr(shopify_client, "ACCESS_TOKEN", "token")
    monkeypatch.setattr(shopify_client, "shopify", sdk)


def _raise(*_args, **_kwargs):
    raise ConnectionError("shopify down")


@pytest.mark.parametrize("sdk", [
    None,
    SimpleNamespace(Session=_raise),
    SimpleNamespace(Session=lambda *a: None,
                    ShopifyResource=SimpleNamespace(activate_session=lambda s: None),
                    Order=SimpleNamespace(find=_raise)),
    SimpleNamespace(Session=lambda *a: None,
                    ShopifyResource=SimpleNamespace(activate_session=lambda s: None),
                    Order=SimpleNamespace(find=lambda **k: [SimpleNamespace(id=1, total_price="bad")])),
], ids=["no-sdk", "session", "request", "malformed"])
def test_failed_shopify_call_never_returns_mock_orders(monkeypatch, sdk):
    _broken_shopify(monkeypatch, sdk)
    assert shopify_client.get_orders() is None


def test_failed_shopify_call_never_becomes_a_real_roas(monkeypatch):
    import backend.execution.loop as loop
    from backend.metrics.profitability import _shopify_ground_truth
    from orchestrator.main import _run_metrics_ingestion

    _broken_shopify(monkeypatch, None)
    spend = {"total_spend": 100.0, "campaigns": [], "source": "live"}
    monkeypatch.setattr(meta_ads_client, "get_ad_spend", lambda **k: spend)
    monkeypatch.setattr(loop, "get_ad_spend", lambda **k: spend)
    monkeypatch.setattr(loop, "_real_roas_cache", None)
    monkeypatch.setattr(loop, "_real_data_counter", 9)

    assert loop._refresh_real_roas() is None
    assert _shopify_ground_truth(7) is None
    metrics = _run_metrics_ingestion()["metrics"]
    assert "real_roas" not in metrics
    assert "shopify_revenue" not in metrics


def test_meta_ads_fallback_without_credentials(monkeypatch):
    monkeypatch.setattr(meta_ads_client, "ACCESS_TOKEN", None)
    monkeypatch.setattr(meta_ads_client, "AD_ACCOUNT_ID", None)
    ads = meta_ads_client.get_ad_spend(last_n_minutes=10)
    assert ads["total_spend"] > 0
    assert len(ads["campaigns"]) > 0
    assert [c["campaign_id"] for c in ads["campaigns"]] == ["camp_1", "camp_2", "camp_3"]


def test_meta_ads_fallback_without_sdk(monkeypatch):
    monkeypatch.setattr(meta_ads_client, "ACCESS_TOKEN", "token")
    monkeypatch.setattr(meta_ads_client, "AD_ACCOUNT_ID", "account")
    monkeypatch.setattr(meta_ads_client, "FacebookAdsApi", None)
    ads = meta_ads_client.get_ad_spend(last_n_minutes=10)
    assert ads["total_spend"] > 0
    assert len(ads["campaigns"]) > 0


def test_ensure_state_shape_backfills_legacy_state():
    class LegacyState:
        pass

    state = ensure_state_shape(LegacyState())
    assert hasattr(state, "event_log")
    assert hasattr(state.event_log, "rows")
    assert hasattr(state, "graph")
    assert hasattr(state.graph, "edges")
    assert hasattr(state, "capital")
    assert hasattr(state, "memory")


def test_decide_handles_legacy_state_shape():
    class LegacyState:
        pass

    decisions = decide(LegacyState())
    assert isinstance(decisions, list)
    assert len(decisions) > 0

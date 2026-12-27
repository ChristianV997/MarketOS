"""Tests for services.product_research.audit.run_product_audit."""
import backend.core.persistence as pers
import pytest
from backend.workspaces.client_workspace import ClientWorkspace
from backend.workspaces.registry import get_workspace_registry
from services.product_research.audit import run_product_audit
from services.product_research.schemas import ProductAuditResult


def _fake_signals(force_refresh=False):
    return [{"product": "Widget", "score": 0.8, "source": "mock", "platform": "mock"}]


@pytest.fixture(autouse=True)
def _isolated(monkeypatch, tmp_path):
    monkeypatch.setattr(pers, "STATE_DIR", str(tmp_path))
    # Same interception point tests/test_dropship_discovery.py uses to keep
    # discover_products' own dedup/scoring/registration logic real while
    # avoiding the network-touching adapter fetch path underneath it.
    from core.signals import signal_engine
    monkeypatch.setattr(signal_engine, "get", _fake_signals)


class TestProductAuditStructure:
    def test_returns_result_and_envelope_with_expected_fields(self):
        result, envelope = run_product_audit("Widget", category="general")

        assert isinstance(result, ProductAuditResult)
        assert result.product_name == "Widget"
        assert result.recommendation == "no_live_data"  # suppliers and ad library default to dry-run
        assert envelope.service_name == "product_research"
        assert envelope.status == "completed"

    def test_data_provenance_reports_source_status(self):
        result, _ = run_product_audit("Widget")
        names = {row["name"] for row in result.data_provenance}
        assert names  # discovery_registry.status_report() is populated by adapter self-registration


class TestProductAuditDryRunDisclaimer:
    def test_markdown_contains_dry_run_disclaimer_by_default(self):
        from services.product_research.report import render_product_audit_markdown
        result, _ = run_product_audit("Widget")
        md = render_product_audit_markdown(result)
        assert "DRY RUN" in md

    def test_markdown_omits_disclaimer_when_not_dry_run(self):
        from services.product_research.report import render_product_audit_markdown
        ws = get_workspace_registry().register(ClientWorkspace(name="live-ws", dry_run_default=False))
        result, _ = run_product_audit("Widget", workspace=ws)
        md = render_product_audit_markdown(result)
        assert "DRY RUN" not in md


class TestProductAuditEnvelope:
    def test_envelope_registered_and_retrievable(self):
        from backend.experiments.registry import get_experiment_registry
        result, envelope = run_product_audit("Widget")
        fetched = get_experiment_registry().get(envelope.experiment_id)
        assert fetched is not None
        assert fetched.status == "completed"

    def test_audit_log_refs_populated(self):
        from backend.experiments.audit_log import transitions_for
        _, envelope = run_product_audit("Widget")
        assert envelope.audit_log_refs
        events = transitions_for(envelope)
        event_names = {e["event"] for e in events}
        assert "experiment_created" in event_names
        assert "experiment_completed" in event_names


class TestProductAuditNeverRaises:
    def test_never_raises_when_no_supplier_found(self, monkeypatch):
        # validator.py binds find_best_supplier at module-import time
        # (`from backend.validation.suppliers import find_best_supplier`),
        # so it must be patched on the validator module itself, not on
        # backend.validation.suppliers.
        monkeypatch.setattr("backend.validation.validator.find_best_supplier", lambda *a, **k: None)
        result, envelope = run_product_audit("Nonexistent Product X")
        assert result.recommendation == "red"
        assert envelope.status == "completed"

    def test_never_raises_when_discovery_context_fails(self, monkeypatch):
        def _boom(*a, **k):
            raise RuntimeError("network unavailable")
        monkeypatch.setattr("backend.discovery.discover_products", _boom)
        result, envelope = run_product_audit("Widget")
        assert isinstance(result, ProductAuditResult)
        assert envelope.status == "completed"


def _supplier(*_args, **_kwargs):
    from backend.validation.suppliers import SupplierQuote
    return SupplierQuote("cjdropshipping", "cj_1", "Widget", cost=8.0, shipping=2.0,
                         fulfillment_days=7, reliability=0.9)


def _live_ads(*_args, **_kwargs):
    return [{"advertiser": "Real Shop", "body": "", "spend_upper": 10.0, "impressions_upper": 100.0}], False


class TestSimulatedInputsGiveNoVerdict:
    def test_an_invented_product_is_not_graded(self):
        from services.product_research.report import render_product_audit_markdown

        result, envelope = run_product_audit("zzqx nonexistent thing 99")

        assert result.recommendation == result.validation["recommendation"] == "no_live_data"
        assert result.status == "needs_live_data"
        assert result.validation["simulated_inputs"] == ["supplier_quote", "competitor_ads"]
        assert result.validation["confidence"] is None
        assert result.validation["ready_for_creation"] is False
        assert result.supplier is None and result.pricing == {}
        for figure in ("margin", "competition", "supplier", "suggested_price"):
            assert result.validation[figure] is None
        assert "gives no verdict" in result.warnings[0]
        assert "gives no verdict" in render_product_audit_markdown(result)
        assert envelope.status == "completed"

    def test_comparables_carry_no_simulated_competition(self):
        result, _ = run_product_audit("Widget")
        for item in result.discovery["comparables"]:
            assert item["market_saturation"] is None and item["opportunity_score"] is None

    def test_a_live_quote_is_kept_when_only_the_ad_data_is_simulated(self, monkeypatch):
        monkeypatch.setattr("backend.validation.validator.find_best_supplier", _supplier)
        result, _ = run_product_audit("Widget")

        assert result.recommendation == "no_live_data"
        assert result.validation["simulated_inputs"] == ["competitor_ads"]
        assert result.supplier["cost"] == 8.0 and result.pricing
        assert result.validation["competition"] is None

    def test_live_inputs_still_produce_a_verdict(self, monkeypatch):
        monkeypatch.setattr("backend.validation.validator.find_best_supplier", _supplier)
        monkeypatch.setattr("backend.discovery.ad_intelligence.search_ads_with_source", _live_ads)
        result, _ = run_product_audit("Widget")

        assert result.recommendation in ("green", "yellow", "red")
        assert result.warnings == [] and result.status == "ready_for_client_service"

    def test_a_failed_live_quote_is_marked_simulated(self, monkeypatch):
        from backend.validation import suppliers

        client = suppliers._CLIENTS[0]
        monkeypatch.setattr(suppliers, "_DRY_RUN", False)
        monkeypatch.setattr(client, "is_configured", lambda: True, raising=False)

        def _down(_name):
            raise RuntimeError("supplier unavailable")

        monkeypatch.setattr(client, "_live_quote", _down, raising=False)
        assert client.quote("Widget").simulated is True

"""Tests for backend.adapters.research.competition_evidence."""
from __future__ import annotations

import ipaddress
import socket
from unittest.mock import patch

import pytest

from backend.adapters.research import competition_evidence as mod
from backend.contracts.adapters import SidecarContext

JSONLD_PRODUCT_HTML = """
<html><head>
<script type="application/ld+json">
{"@context": "https://schema.org", "@type": "Product", "name": "Portable Espresso Maker",
 "brand": {"name": "AcmeBrand"},
 "aggregateRating": {"ratingValue": "4.5", "reviewCount": "128"},
 "image": ["https://example.com/img.jpg"],
 "offers": {"price": "29.99", "priceCurrency": "USD", "availability": "InStock",
            "seller": {"name": "Acme Store"},
            "shippingDetails": {"shippingRate": {"value": "4.99"}}}}
</script>
</head><body>Product page</body></html>
"""

NO_PRODUCT_HTML = "<html><body><p>Just a page with no structured data.</p></body></html>"

_real_check_robots = mod._check_robots


@pytest.fixture(autouse=True)
def _clear_cache():
    mod._CACHE.clear()
    yield
    mod._CACHE.clear()


@pytest.fixture(autouse=True)
def _no_real_robots_fetch():
    with patch.object(mod, "_check_robots", return_value=None):
        yield



def _dns_record(address: str):
    family = socket.AF_INET6 if ipaddress.ip_address(address).version == 6 else socket.AF_INET
    sockaddr = (address, 0, 0, 0) if family == socket.AF_INET6 else (address, 0)
    return (family, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", sockaddr)


@pytest.fixture(autouse=True)
def _offline_network(monkeypatch):
    """All DNS and actual connections are fixture-only regardless of CI networking."""
    def resolve(hostname, _port):
        try:
            address = str(ipaddress.ip_address(hostname))
        except ValueError:
            # Synthetic globally-routable resolver answers; no hosts are contacted.
            addresses = {"example.com": "93.184.216.34", "www.etsy.com": "93.184.216.35"}
            if hostname not in addresses:
                raise AssertionError("unexpected DNS lookup in competition fixture")
            address = addresses[hostname]
        return [_dns_record(address)]

    attempts = []
    def no_connection(*args, **kwargs):
        attempts.append(True)
        raise AssertionError("actual network connection in competition fixture")

    monkeypatch.setattr(mod.socket, "getaddrinfo", resolve)
    monkeypatch.setattr(socket.socket, "connect", no_connection)
    monkeypatch.setattr(socket.socket, "connect_ex", no_connection)
    yield
    assert attempts == []


class TestUrlSafety:
    def test_rejects_non_http_scheme(self):
        with pytest.raises(ValueError):
            mod._validate_public_url("ftp://example.com/product/x")

    def test_rejects_no_hostname(self):
        with pytest.raises(ValueError):
            mod._validate_public_url("https:///product/x")

    def test_rejects_private_ip_literal(self):
        with pytest.raises(PermissionError):
            mod._validate_public_url("http://169.254.169.254/latest/meta-data/")

    def test_rejects_loopback(self):
        with pytest.raises(PermissionError):
            mod._validate_public_url("http://127.0.0.1/product/x")

    def test_accepts_arbitrary_public_host_no_fixed_allowlist(self):
        # Unlike cj_public_evidence, this module supports any public
        # storefront domain an operator supplies — no ALLOWED_HOSTS.
        assert mod._validate_public_url("https://example.com/product/x") == "example.com"

    def test_fetch_competitor_offer_degrades_on_rejected_url(self):
        offer = mod.fetch_competitor_offer("http://127.0.0.1/product/x", context=SidecarContext(dry_run=False))
        assert offer.confidence == 0.0
        assert all(status == "missing" for status in offer.field_status.values())
        assert offer.warnings[0].startswith("rejected:")


class TestDryRunGate:
    def test_dry_run_never_performs_network_io(self, monkeypatch):
        monkeypatch.setenv("MARKETOS_PHASE1_JS_RENDER", "1")
        monkeypatch.setenv("CRAWL4AI_ALLOWED_DOMAINS", "example.com")
        with patch.object(mod.socket, "getaddrinfo", side_effect=AssertionError("DNS forbidden in dry-run")) as dns:
            with patch.object(mod, "_bounded_get", side_effect=AssertionError("must not be called in dry-run")) as fetch:
                with patch.object(mod, "_check_robots", side_effect=AssertionError("robots forbidden in dry-run")) as robots:
                    with patch.object(mod.Crawl4AIResearchAdapter, "discover_sync") as render:
                        offer = mod.fetch_competitor_offer("https://example.com/product/x", context=SidecarContext(dry_run=True))
        dns.assert_not_called()
        fetch.assert_not_called()
        robots.assert_not_called()
        render.assert_not_called()
        assert offer.warnings == ("dry_run_simulated",)
        assert offer.extraction_method == "simulated"
        assert offer.confidence == 0.0
        assert all(status == "missing" for status in offer.field_status.values())


class TestJsonLdExtraction:
    def test_extracts_observed_fields_including_competition_specific_ones(self):
        with patch.object(mod, "_bounded_get", return_value=JSONLD_PRODUCT_HTML):
            offer = mod.fetch_competitor_offer("https://example.com/product/espresso.html", context=SidecarContext(dry_run=False))
        assert offer.title == "Portable Espresso Maker"
        assert offer.price == 29.99
        assert offer.brand == "AcmeBrand"
        assert offer.seller == "Acme Store"
        assert offer.rating == 4.5
        assert offer.review_count == 128
        assert offer.shipping_cost == 4.99
        assert offer.image == "https://example.com/img.jpg"
        assert offer.field_status["price"] == "observed"
        assert offer.field_status["rating"] == "observed"
        assert offer.field_status["variant_count"] == "missing"
        assert offer.confidence > 0.0

    def test_page_without_structured_data_degrades_honestly(self):
        with patch.object(mod, "_bounded_get", return_value=NO_PRODUCT_HTML):
            offer = mod.fetch_competitor_offer("https://example.com/product/missing.html", context=SidecarContext(dry_run=False))
        assert offer.title == ""
        assert offer.price is None
        assert all(status == "missing" for status in offer.field_status.values())
        assert "no_structured_product_data_found" in offer.warnings

    def test_malformed_jsonld_does_not_raise(self):
        html = '<script type="application/ld+json">{not valid json</script>'
        with patch.object(mod, "_bounded_get", return_value=html):
            offer = mod.fetch_competitor_offer("https://example.com/product/broken.html", context=SidecarContext(dry_run=False))
        assert offer.price is None
        assert offer.confidence == 0.0

    def test_never_invents_a_price_when_page_shows_none(self):
        html = '<script type="application/ld+json">{"@type": "Product", "name": "Widget"}</script>'
        with patch.object(mod, "_bounded_get", return_value=html):
            offer = mod.fetch_competitor_offer("https://example.com/product/widget.html", context=SidecarContext(dry_run=False))
        assert offer.price is None
        assert offer.field_status["price"] == "missing"
        assert "price_not_found_in_structured_data" in offer.warnings

    def test_never_fabricates_variant_count(self):
        # No general schema.org Product signal reliably exposes variant
        # count for a single listing page; this must never be guessed.
        with patch.object(mod, "_bounded_get", return_value=JSONLD_PRODUCT_HTML):
            offer = mod.fetch_competitor_offer("https://example.com/product/espresso.html", context=SidecarContext(dry_run=False))
        assert offer.variant_count is None
        assert offer.field_status["variant_count"] == "missing"


class TestOptionalJsRendering:
    def test_js_render_fallback_is_disabled_by_default(self, monkeypatch):
        monkeypatch.delenv("MARKETOS_PHASE1_JS_RENDER", raising=False)
        with patch.object(mod, "_bounded_get", return_value=NO_PRODUCT_HTML):
            with patch.object(mod.Crawl4AIResearchAdapter, "discover_sync") as render:
                offer = mod.fetch_competitor_offer(
                    "https://example.com/product/static.html",
                    context=SidecarContext(dry_run=False),
                )
        render.assert_not_called()
        assert offer.warnings == ("no_structured_product_data_found",)

    def test_allowlisted_js_render_fallback_maps_competitor_fields(self, monkeypatch):
        monkeypatch.setenv("MARKETOS_PHASE1_JS_RENDER", "1")
        monkeypatch.setenv("CRAWL4AI_ALLOWED_DOMAINS", "example.com")
        records = [{
            "name": "Rendered Competitor Espresso Maker",
            "product_id": "COMP-RENDERED-001",
            "selling_price": 32.50,
            "currency": "USD",
            "availability": "InStock",
            "brand": "RenderedBrand",
            "seller": "Rendered Store",
            "rating": 4.6,
            "review_count": 42,
            "shipping_cost": 5.0,
        }]
        with patch.object(mod, "_bounded_get", return_value=NO_PRODUCT_HTML):
            with patch.object(mod.Crawl4AIResearchAdapter, "discover_sync", return_value=records):
                offer = mod.fetch_competitor_offer(
                    "https://example.com/product/rendered.html",
                    context=SidecarContext(dry_run=False),
                )
        assert offer.title == "Rendered Competitor Espresso Maker"
        assert offer.price == 32.50
        assert offer.brand == "RenderedBrand"
        assert offer.rating == 4.6
        assert offer.field_status["shipping_cost"] == "observed"
        assert offer.extraction_method == "crawl4ai_js_rendered_structured_product"


class TestSourceLabeling:
    def test_explicit_source_hint_is_used(self):
        with patch.object(mod, "_bounded_get", return_value=NO_PRODUCT_HTML):
            offer = mod.fetch_competitor_offer("https://example.com/x", source="etsy", context=SidecarContext(dry_run=False))
        assert offer.source == "etsy"

    def test_known_host_label_inferred_without_hint(self):
        with patch.object(mod, "_bounded_get", return_value=NO_PRODUCT_HTML):
            offer = mod.fetch_competitor_offer("https://www.etsy.com/x", context=SidecarContext(dry_run=False))
        assert offer.source == "etsy"

    def test_unknown_host_labeled_generic(self):
        with patch.object(mod, "_bounded_get", return_value=NO_PRODUCT_HTML):
            offer = mod.fetch_competitor_offer("https://example.com/x", context=SidecarContext(dry_run=False))
        assert offer.source == "public_storefront"


class TestRedirectAndSizeSafety:
    def test_redirect_response_is_rejected(self):
        with patch("requests.get") as mock_get:
            mock_get.return_value.status_code = 302
            offer = mod.fetch_competitor_offer("https://example.com/x", context=SidecarContext(dry_run=False))
        mock_get.assert_called_once()
        assert mock_get.call_args.kwargs["allow_redirects"] is False
        assert offer.warnings[0].startswith("fetch_failed:")

    def test_oversized_response_is_rejected(self):
        with patch("requests.get") as mock_get:
            mock_get.return_value.status_code = 200
            mock_get.return_value.raise_for_status.return_value = None
            mock_get.return_value.iter_content.return_value = [b"x" * (mod.MAX_RESPONSE_BYTES + 1)]
            offer = mod.fetch_competitor_offer("https://example.com/x", context=SidecarContext(dry_run=False))
        assert offer.warnings[0].startswith("fetch_failed:")


class TestCaching:
    def test_second_fetch_uses_cache_not_network(self):
        with patch.object(mod, "_bounded_get", return_value=JSONLD_PRODUCT_HTML) as mock_get:
            mod.fetch_competitor_offer("https://example.com/product/espresso.html", context=SidecarContext(dry_run=False))
            mod.fetch_competitor_offer("https://example.com/product/espresso.html", context=SidecarContext(dry_run=False))
        assert mock_get.call_count == 1


class TestRobotsEnforcement:
    def test_robots_disallow_blocks_fetch(self):
        class _StubRobots:
            def read(self):
                pass

            def can_fetch(self, agent, url):
                return False

        with patch("urllib.robotparser.RobotFileParser", return_value=_StubRobots()):
            with pytest.raises(PermissionError):
                _real_check_robots("example.com", "https://example.com/product/x")

    def test_unreadable_robots_blocks_fetch(self):
        class _StubRobots:
            def read(self):
                raise OSError("network unavailable")

        with patch("urllib.robotparser.RobotFileParser", return_value=_StubRobots()):
            with pytest.raises(PermissionError):
                _real_check_robots("example.com", "https://example.com/product/x")

    def test_robots_allow_permits_fetch(self):
        class _StubRobots:
            def read(self):
                pass

            def can_fetch(self, agent, url):
                return True

        with patch("urllib.robotparser.RobotFileParser", return_value=_StubRobots()):
            _real_check_robots("example.com", "https://example.com/product/x")  # does not raise


class TestScoreOffers:
    def test_ranks_by_relevance_completeness_confidence(self):
        with patch.object(mod, "_bounded_get", return_value=JSONLD_PRODUCT_HTML):
            good = mod.fetch_competitor_offer("https://example.com/good", context=SidecarContext(dry_run=False))
        bad_html = '<script type="application/ld+json">{"@type": "Product", "name": "Unrelated Gadget"}</script>'
        with patch.object(mod, "_bounded_get", return_value=bad_html):
            bad = mod.fetch_competitor_offer("https://example.com/bad", context=SidecarContext(dry_run=False))
        ranked = mod.score_offers([bad, good], "portable espresso maker")
        assert ranked[0]["listing_id"] == good.external_listing_id
        assert ranked[0]["composite_score"] >= ranked[1]["composite_score"]

    def test_empty_offers_returns_empty_ranking(self):
        assert mod.score_offers([], "anything") == []


class TestHealth:
    def test_health_reports_not_reachable_in_this_sandbox(self):
        health = mod.health()
        assert health.configured is True
        assert health.reachable is False
        assert "jsonld_extraction" in health.capabilities


@pytest.mark.parametrize("url", [
    "ftp://example.com/product/x",
    "https:///product/x",
    "https://example.com:65536/product/x",
    "http://127.0.0.1/product/x",
    "http://169.254.169.254/latest/meta-data/",
    "http://[::1]/x",
    "http://100.64.0.1/x",
])
def test_dry_run_rejects_unsafe_structural_or_literal_url_without_dns(url):
    with patch.object(mod.socket, "getaddrinfo", side_effect=AssertionError("DNS forbidden")) as dns:
        with patch.object(mod, "_bounded_get") as fetch:
            offer = mod.fetch_competitor_offer(url, context=SidecarContext(dry_run=True))
    dns.assert_not_called()
    fetch.assert_not_called()
    assert offer.warnings[0].startswith("rejected:")
    assert offer.confidence == 0.0
    assert all(status == "missing" for status in offer.field_status.values())


@pytest.mark.parametrize("addresses", [
    ["93.184.216.34", "127.0.0.1"],
    ["10.0.0.1", "93.184.216.34"],
    ["93.184.216.34", "fe80::1"],
    ["93.184.216.34", "100.64.0.1"],
    [],
])
def test_live_preflight_blocks_mixed_nonpublic_or_empty_dns_before_fetch(addresses):
    with patch.object(mod.socket, "getaddrinfo", return_value=[_dns_record(ip) for ip in addresses]) as dns:
        with patch.object(mod, "_bounded_get") as fetch:
            with patch.object(mod, "_check_robots") as robots:
                offer = mod.fetch_competitor_offer("https://example.com/product/x", context=SidecarContext(dry_run=False))
    dns.assert_called_once()
    fetch.assert_not_called()
    robots.assert_not_called()
    assert offer.warnings[0].startswith("rejected:")
    assert offer.confidence == 0.0


def test_live_preflight_blocks_unresolved_dns_before_fetch():
    with patch.object(mod.socket, "getaddrinfo", side_effect=socket.gaierror(socket.EAI_NONAME, "fixture")) as dns:
        with patch.object(mod, "_bounded_get") as fetch:
            with patch.object(mod, "_check_robots") as robots:
                offer = mod.fetch_competitor_offer("https://example.com/product/x", context=SidecarContext(dry_run=False))
    dns.assert_called_once()
    fetch.assert_not_called()
    robots.assert_not_called()
    assert offer.warnings[0].startswith("rejected:")
    assert offer.confidence == 0.0

"""backend.validation.suppliers — multi-supplier sourcing layer.

Five supplier clients (CJ Dropshipping, Zendrop, Spocket, Printful, AutoDS)
behind a common interface.  All calls are dry-run by default
(SUPPLIERS_DRY_RUN=true) and return deterministic mock quotes derived from
the product name, so the whole validation pipeline works offline and in
tests without credentials.

Production activation per supplier: set SUPPLIERS_DRY_RUN=false and supply
the supplier's API key env var (see each client class).

Public surface:
    find_best_supplier(product) → SupplierQuote  (cheapest reliable quote)
    quote_all(product)          → list[SupplierQuote]
"""
from __future__ import annotations

import hashlib
import logging
import os
import threading
import time
from dataclasses import dataclass, asdict
from typing import Any

from backend.patterns.errors import SupplierQuoteError
from backend.validation.margin_calculator import (
    category_return_rate, RETURN_RELIABILITY_SENSITIVITY,
)
from backend.economics.supplier_feedback import supplier_feedback, supplier_feedback_live

_log = logging.getLogger(__name__)

_DRY_RUN = os.getenv("SUPPLIERS_DRY_RUN", "true").lower() != "false"

# Reliability floor: quotes below this are excluded from find_best_supplier
_MIN_RELIABILITY = float(os.getenv("SUPPLIER_MIN_RELIABILITY", "0.7"))

# Separate flag from SUPPLIERS_DRY_RUN: live QUOTING never implies live
# ORDERING — a supplier's catalog API being configured doesn't mean we're
# ready to actually spend real money placing orders against it.
_ORDERS_DRY_RUN = os.getenv("SUPPLIER_ORDERS_DRY_RUN", "true").lower() != "false"


def _orders_halted() -> str:
    """Why a real supplier order must wait, or "" when it may be sent. An
    unreadable switch counts as on."""
    try:
        from core.risk.global_risk_engine import global_risk_engine
        return "kill_switch_active" if global_risk_engine.kill_switch_active else ""
    except Exception as exc:
        _log.warning("supplier_kill_switch_unreadable error=%s", exc)
        return "kill_switch_unreadable"


class ExistingOrderLookupError(RuntimeError):
    """The supplier could not say whether it already has this order, so none was created."""


@dataclass
class SupplierQuote:
    """One supplier's offer for a product."""
    supplier: str
    product_id: str
    product_name: str
    cost: float               # unit cost
    shipping: float           # shipping to customer
    fulfillment_days: int
    reliability: float        # 0–1 supplier track record
    simulated: bool = False   # generated from the product name, not a supplier's answer
    # "live" when the quote came from the supplier's real API; "mock" for the
    # deterministic offline quote (dry-run, unconfigured, or a live failure).
    # The launch policy refuses to spend real money on a mock quote.
    source: str = "mock"

    @property
    def landed_cost(self) -> float:
        return round(self.cost + self.shipping, 2)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["landed_cost"] = self.landed_cost
        # Only live quotes carry the marker, so offline verdicts (and any
        # hashes computed over them) are unchanged.
        if d.get("source") != "live":
            d.pop("source", None)
        return d


_CJ_API = "https://developers.cjdropshipping.com/api2.0/v1"

# The three fields CJ's Create Order V2 rejects an order without, besides the
# address and products. Older code sent none of them.
CJ_REQUIRED_ORDER_FIELDS = ("shippingCustomerName", "logisticName", "fromCountryCode")


def cj_from_country(order: dict) -> str:
    """Warehouse country the order ships from: the order's own value, else
    CJ_FROM_COUNTRY_CODE, else CN (CJ's main warehouses)."""
    value = order.get("from_country") or os.getenv("CJ_FROM_COUNTRY_CODE", "CN")
    return str(value or "").strip().upper()


def build_cj_order_payload(order: dict, *, vid: str, logistic_name: str,
                           from_country: str) -> tuple[dict, list[str]]:
    """Build the JSON body for CJ's createOrderV2 and list any required field
    that is missing or malformed. The caller must not submit when the list is
    non-empty. Pure function so it can be tested without the network.

    Payment: payType defaults to 3 (create the order only; nothing is paid
    from the CJ balance). Set CJ_PAY_TYPE=2 to pay from the balance. The
    order is a CJ sandbox order (simulated payment) unless
    CJ_ORDER_SANDBOX=false.
    """
    shipping = order.get("shipping", {}) or {}
    name = str(shipping.get("name") or order.get("customer_name") or "").strip()
    country = str(shipping.get("country", "") or "").strip().upper()
    address = str(shipping.get("line1", "") or "").strip()
    qty = int(order.get("qty", 1) or 1)
    try:
        pay_type = int(os.getenv("CJ_PAY_TYPE", "3"))
    except ValueError:
        pay_type = 3
    if pay_type not in (2, 3):
        pay_type = 3
    # A test-mode order (Shopify test, Stripe test key) is never bought for real.
    sandbox = (os.getenv("CJ_ORDER_SANDBOX", "true").lower() != "false"
               or str(order.get("order_id", "")).startswith(("test", "cs_test_")))

    payload = {
        "orderNumber": str(order.get("order_id", "")),
        "shippingCustomerName": name,
        "shippingCountryCode": country,
        "shippingProvince": str(shipping.get("state", "") or ""),
        "shippingCity": str(shipping.get("city", "") or ""),
        "shippingAddress": address,
        "shippingAddress2": str(shipping.get("line2", "") or ""),
        "shippingZip": str(shipping.get("postal_code", "") or ""),
        "shippingPhone": str(shipping.get("phone", "") or order.get("customer_phone", "") or ""),
        "logisticName": str(logistic_name or "").strip(),
        "fromCountryCode": str(from_country or "").strip().upper(),
        "payType": pay_type,
        "isSandbox": 1 if sandbox else 0,
        "products": [{"vid": str(vid or ""), "quantity": qty}],
    }

    missing: list[str] = []
    for key in CJ_REQUIRED_ORDER_FIELDS:
        if not payload[key]:
            missing.append(key)
    if len(payload["fromCountryCode"]) != 2 and "fromCountryCode" not in missing:
        missing.append("fromCountryCode")
    if not payload["orderNumber"]:
        missing.append("orderNumber")
    if len(country) != 2:
        missing.append("shippingCountryCode")
    if not address:
        missing.append("shippingAddress")
    if not payload["products"][0]["vid"]:
        missing.append("products.vid")
    return payload, missing


def _stable_fraction(seed: str) -> float:
    """Deterministic pseudo-random fraction in [0, 1) from a string seed."""
    digest = hashlib.md5(seed.encode()).hexdigest()
    return int(digest[:8], 16) / 0xFFFFFFFF


class SupplierClient:
    """Base supplier client.  Subclasses define name, env key, and cost band.

    The mock quote is deterministic per (supplier, product) so validation
    results are reproducible across runs and in tests.
    """

    name = "base"
    api_key_env = ""
    # Mock cost band and profile — rough real-world shape per supplier
    cost_band: tuple[float, float] = (5.0, 30.0)
    shipping_band: tuple[float, float] = (1.0, 6.0)
    base_reliability = 0.85
    base_fulfillment_days = 9

    def is_configured(self) -> bool:
        return bool(self.api_key_env and os.getenv(self.api_key_env))

    def quote(self, product_name: str) -> SupplierQuote | None:
        """Return a quote for the product, or None when unavailable.

        Live failures are wrapped as SupplierQuoteError (retryable=True) so
        callers that care can distinguish "supplier had a bad moment" from a
        real bug, even though this method itself falls back to a mock quote
        either way — validation must never block on one flaky supplier.
        """
        if _DRY_RUN or not self.is_configured():
            return self._mock_quote(product_name)
        try:
            live_quote = self._live_quote(product_name)
            if live_quote is not None:
                live_quote.source = "live"
            return live_quote
        except Exception as exc:
            wrapped = SupplierQuoteError(
                f"{self.name} live quote failed for {product_name!r}: {exc}",
                service=self.name,
            )
            _log.warning("supplier_quote_failed supplier=%s product=%s "
                        "retryable=%s error=%s",
                        self.name, product_name, wrapped.retryable, exc)
            return self._mock_quote(product_name)

    # -- mock path -----------------------------------------------------------

    def _mock_quote(self, product_name: str) -> SupplierQuote:
        f_cost  = _stable_fraction(f"{self.name}:{product_name}:cost")
        f_ship  = _stable_fraction(f"{self.name}:{product_name}:ship")
        f_rel   = _stable_fraction(f"{self.name}:{product_name}:rel")
        lo, hi  = self.cost_band
        slo, shi = self.shipping_band
        return SupplierQuote(
            supplier=self.name,
            product_id=f"{self.name}_{hashlib.md5(product_name.encode()).hexdigest()[:10]}",
            product_name=product_name,
            cost=round(lo + f_cost * (hi - lo), 2),
            shipping=round(slo + f_ship * (shi - slo), 2),
            fulfillment_days=self.base_fulfillment_days,
            reliability=round(min(0.99, self.base_reliability + f_rel * 0.1), 2),
            simulated=True,
        )

    # -- live path (overridden per supplier) ----------------------------------

    def _live_quote(self, product_name: str) -> SupplierQuote | None:
        raise NotImplementedError

    # -- order placement (Phase D) ---------------------------------------

    def place_order(self, order: dict) -> dict:
        """Place a fulfillment order with this supplier.

        *order* = {order_id, supplier_product_id, qty, shipping: {...}}.
        Returns {status, supplier_order_id, dry_run}. Dry-run under
        SUPPLIER_ORDERS_DRY_RUN (default true, independent of the quoting
        dry-run flag) — deterministic id derived from our own order_id so
        placement is idempotent (a retry after a crash mid-place resolves
        to the same supplier_order_id rather than double-ordering).
        status "retry": nothing was ordered, and asking again later is safe.

        *order* may carry ``may_exist`` (False skips looking for an earlier order) and
        ``before_create``, called just before the request that creates one; it returns
        why not to send it, or "".
        A real order is held that way while the kill switch is on.
        """
        if _ORDERS_DRY_RUN or not self.is_configured():
            return self._dry_place_order(order)
        halted = _orders_halted()
        if halted:
            return {"status": "retry", "held": True, "supplier_order_id": "", "error": halted,
                    "dry_run": False}
        try:
            return self._live_place_order(order)
        except ExistingOrderLookupError as exc:
            _log.warning("supplier_existing_order_lookup_failed supplier=%s order=%s error=%s",
                        self.name, order.get("order_id", ""), exc)
            return {"status": "retry", "supplier_order_id": "",
                   "error": f"existing_order_lookup_failed: {exc}", "dry_run": False}
        except Exception as exc:
            _log.warning("supplier_place_order_failed supplier=%s order=%s error=%s",
                        self.name, order.get("order_id", ""), exc)
            return {"status": "error", "supplier_order_id": "",
                   "error": str(exc), "dry_run": False}

    def order_status(self, supplier_order_id: str) -> dict:
        """Poll fulfillment status for a previously-placed order.

        Returns {status: placed|shipped|delivered|failed|unknown, tracking?}.
        A lookup that failed is "unknown" with an error, never "failed": it
        says nothing about the order. Dry
        ids always resolve to a stable, deterministic status so shadow-mode
        rehearsals can exercise the full state machine without a real
        supplier ever being called.
        """
        if _ORDERS_DRY_RUN or supplier_order_id.startswith("dry_so_"):
            return self._dry_order_status(supplier_order_id)
        try:
            return self._live_order_status(supplier_order_id)
        except Exception as exc:
            _log.warning("supplier_order_status_failed supplier=%s id=%s error=%s",
                        self.name, supplier_order_id, exc)
            return {"status": "unknown", "error": str(exc) or type(exc).__name__}

    def _dry_place_order(self, order: dict) -> dict:
        order_id = str(order.get("order_id", ""))
        stem = hashlib.md5(f"{self.name}:{order_id}".encode()).hexdigest()[:12]
        supplier_order_id = f"dry_so_{self.name}_{stem}"
        _log.info("supplier_dry_order_placed supplier=%s order=%s supplier_order=%s",
                  self.name, order_id, supplier_order_id)
        return {"status": "ok", "supplier_order_id": supplier_order_id, "dry_run": True}

    def _dry_order_status(self, supplier_order_id: str) -> dict:
        # Deterministic per-id progression so tests/rehearsals are stable:
        # the fraction of ids that "ship" vs stay "placed" is fixed, not
        # time-based, so repeated polls in a test don't flap.
        f = _stable_fraction(f"{supplier_order_id}:status")
        if f < 0.85:
            return {"status": "shipped", "tracking": f"DRYTRACK{supplier_order_id[-8:].upper()}"}
        return {"status": "placed"}

    def _live_place_order(self, order: dict) -> dict:
        raise NotImplementedError(
            f"{self.name} live order placement not yet implemented — "
            "fill in from the supplier's developer portal when credentials arrive"
        )

    def _live_order_status(self, supplier_order_id: str) -> dict:
        raise NotImplementedError(
            f"{self.name} live order status not yet implemented"
        )


def _parse_cj_expiry(value: Any) -> float:
    """CJ returns expiry timestamps as "YYYY-MM-DD HH:MM:SS" strings.
    Falls back to a conservative 15-days-from-now on any parse failure —
    never raises, since a slightly-wrong cached expiry just causes one
    extra re-auth, not a broken client."""
    if value:
        try:
            import datetime
            return datetime.datetime.strptime(str(value), "%Y-%m-%d %H:%M:%S").timestamp()
        except Exception:
            pass
    return time.time() + 15 * 86400


class _CJTokenManager:
    """Fetches and caches CJ Dropshipping's access/refresh token pair.

    CJ's real API (unlike the placeholder this replaced) never accepts the
    raw CJ_API_KEY as a request header directly — it must first be
    exchanged, together with the account email, for a short-lived
    accessToken (~15 days) and a refreshToken via a dedicated
    authentication endpoint. This manager caches both, transparently
    refreshing the access token ~1 day before it expires (falling back to
    a full re-authentication if the refresh token itself has lapsed), so
    every live CJ call site just asks for access_token() and never touches
    the raw API key.
    """
    _AUTH_URL = "https://developers.cjdropshipping.com/api2.0/v1/authentication/getAccessToken"
    _REFRESH_URL = "https://developers.cjdropshipping.com/api2.0/v1/authentication/refreshAccessToken"
    _REFRESH_MARGIN_S = 86400  # refresh a day before expiry, not at the wire

    def __init__(self) -> None:
        self._access_token = ""
        self._access_expiry = 0.0
        self._refresh_token = ""
        self._refresh_expiry = 0.0

    def _authenticate(self) -> None:
        resp = _cj_call(
            "post", self._AUTH_URL,
            json={"email": os.environ["CJ_EMAIL"], "password": os.environ["CJ_API_KEY"]},
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json().get("data", {}) or {}
        self._access_token = str(data.get("accessToken", ""))
        self._refresh_token = str(data.get("refreshToken", ""))
        self._access_expiry = _parse_cj_expiry(data.get("accessTokenExpiryDate"))
        self._refresh_expiry = _parse_cj_expiry(data.get("refreshTokenExpiryDate"))
        if not self._access_token:
            raise SupplierQuoteError("cj_dropshipping authentication returned no accessToken",
                                     service="cj_dropshipping")

    def _refresh(self) -> None:
        resp = _cj_call(
            "post", self._REFRESH_URL, json={"refreshToken": self._refresh_token}, timeout=15,
        )
        resp.raise_for_status()
        data = resp.json().get("data", {}) or {}
        access_token = str(data.get("accessToken", ""))
        if not access_token:
            raise SupplierQuoteError("cj_dropshipping refresh returned no accessToken",
                                     service="cj_dropshipping")
        self._access_token = access_token
        self._access_expiry = _parse_cj_expiry(data.get("accessTokenExpiryDate"))
        if data.get("refreshToken"):  # CJ may rotate the refresh token too
            self._refresh_token = str(data["refreshToken"])
            self._refresh_expiry = _parse_cj_expiry(data.get("refreshTokenExpiryDate"))

    def access_token(self) -> str:
        """Return a valid access token, refreshing or re-authenticating as
        needed. Never caches a stale token past its margin."""
        now = time.time()
        if self._access_token and now < self._access_expiry - self._REFRESH_MARGIN_S:
            return self._access_token
        if self._refresh_token and now < self._refresh_expiry:
            try:
                self._refresh()
                return self._access_token
            except Exception as exc:
                _log.warning("cj_token_refresh_failed error=%s — falling back to re-auth", exc)
        self._authenticate()
        return self._access_token


_cj_token_manager = _CJTokenManager()


_CJ_ORDER_LIST_PAGE_SIZE = 50
_CJ_ORDER_LIST_MAX_PAGES = 40
_CJ_PAGE_INTERVAL_S = 1.1  # CJ allows entry-level accounts one request per second
_cj_pace_lock = threading.Lock()
_cj_next_call_at = 0.0

# CJ's codes for too many requests, quota used up and no points left: the request was not acted on.
_CJ_REJECTED_CODES = {1600200, 1600201, 16900500}
_CJ_ORDER_EXISTS = 1603003


class CJRateLimited(RuntimeError):
    """CJ turned the request away for now, so nothing was done."""


def _cj_code(resp: Any) -> int:
    try:
        return int(resp.json().get("code") or 0)
    except Exception:
        return 0


def _cj_call(method: str, url: str, **kwargs: Any) -> Any:
    """One CJ request, no sooner than the pace CJ allows after the last one."""
    import requests
    global _cj_next_call_at
    with _cj_pace_lock:
        delay = _cj_next_call_at - time.monotonic()
        if delay > 0:
            time.sleep(delay)
        _cj_next_call_at = time.monotonic() + _CJ_PAGE_INTERVAL_S
    resp = getattr(requests, method)(url, **kwargs)
    if getattr(resp, "status_code", 200) == 429 or _cj_code(resp) in _CJ_REJECTED_CODES:
        raise CJRateLimited("supplier_rate_limited")
    return resp


def _cj_is_temporary(exc: Exception) -> bool:
    """A timeout, lost connection, server error or rate limit: worth asking again."""
    status = getattr(getattr(exc, "response", None), "status_code", None)
    if status is not None:
        return status >= 500 or status == 429
    return isinstance(exc, (OSError, CJRateLimited))


def _cj_try_later(error: str) -> dict:
    return {"status": "retry", "supplier_order_id": "", "error": error, "dry_run": False}


class CJDropshippingClient(SupplierClient):
    """CJ Dropshipping — https://developers.cjdropshipping.com"""
    name = "cj_dropshipping"
    api_key_env = "CJ_API_KEY"
    cost_band = (4.0, 25.0)
    shipping_band = (1.5, 5.0)
    base_reliability = 0.88
    base_fulfillment_days = 8

    def is_configured(self) -> bool:
        # CJ's real auth flow needs both the account email and the API key
        # (exchanged together for an access token — see _CJTokenManager);
        # the base class only checks api_key_env, which isn't sufficient here.
        return bool(os.getenv("CJ_EMAIL") and os.getenv(self.api_key_env))

    _READ_ONLY_PATHS = frozenset({
        "/product/list",
        "/product/listV2",
        "/product/query",
        "/product/stock/queryByVid",
        "/product/stock/queryBySku",
    })
    _READ_ONLY_POST_PATHS = frozenset({"/logistic/freightCalculate"})
    # Added for candidate discovery. Unlike the Phase 1 catalog GETs, live calls
    # to these also need the TrustOS and Approval Ledger provider-read gates.
    _POLICY_GATED_GET_PATHS = frozenset({"/product/listV2"})

    def _require_provider_read_permission(self, injected: Any | None, access_token: str | None, allow_network: bool) -> None:
        if injected is not None:
            if not access_token:
                raise SupplierQuoteError("cj_fixture_access_token_required", service=self.name)
            return
        if not allow_network:
            raise SupplierQuoteError("cj_live_network_disabled", service=self.name)
        from evaluation.companyos.approval_ledger import simulate_action
        from evaluation.trustos.gate_runner import evaluate_action

        trust_gate = evaluate_action("run_provider_readonly_call")
        approval_gate = simulate_action("provider_call")
        if trust_gate.decision != "allow" or approval_gate.result != "would_auto_allow_draft":
            raise SupplierQuoteError("cj_provider_read_only_call_blocked_by_policy", service=self.name)
        if not self.is_configured():
            raise SupplierQuoteError("cj_credentials_missing", service=self.name)

    def read_only_get(
        self,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        timeout: float = 15.0,
        request_get: Any | None = None,
        access_token: str | None = None,
        allow_network: bool = False,
    ) -> dict[str, Any]:
        """Perform one explicitly allowlisted CJ catalog GET.

        This is shared by the existing supplier client and the Phase 1
        evidence adapter. It cannot reach order, payment, logistics-write, or
        any other non-catalog endpoint. ``request_get`` and ``access_token``
        are test seams; production uses the existing token manager.
        ``allow_network`` applies only to ``_POLICY_GATED_GET_PATHS``; callers
        of the other catalog paths apply their own gates.
        """
        if path not in self._READ_ONLY_PATHS:
            raise SupplierQuoteError("cj_read_only_endpoint_not_allowlisted", service=self.name)
        if path in self._POLICY_GATED_GET_PATHS:
            self._require_provider_read_permission(request_get, access_token, allow_network)
        import requests
        getter = request_get or requests.get
        response = getter(
            f"https://developers.cjdropshipping.com/api2.0/v1{path}",
            headers={"CJ-Access-Token": access_token or _cj_token_manager.access_token()},
            params=params or {},
            timeout=min(max(float(timeout), 1.0), 30.0),
        )
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict):
            raise SupplierQuoteError("cj_read_only_response_not_object", service=self.name)
        return payload

    def read_only_post(
        self,
        path: str,
        *,
        json_body: dict[str, Any] | None = None,
        timeout: float = 15.0,
        request_post: Any | None = None,
        access_token: str | None = None,
        allow_network: bool = False,
    ) -> dict[str, Any]:
        """POST only the documented, read-only freight quote endpoint.

        Test transports must inject both ``request_post`` and a fixture token;
        the production transport requires the TrustOS and
        Approval Ledger provider-read gates. The endpoint allowlist excludes
        every order, payment, inventory-mutation, and fulfillment operation.
        """
        if path not in self._READ_ONLY_POST_PATHS:
            raise SupplierQuoteError("cj_read_only_endpoint_not_allowlisted", service=self.name)
        self._require_provider_read_permission(request_post, access_token, allow_network)

        import requests

        poster = request_post or requests.post
        response = poster(
            f"https://developers.cjdropshipping.com/api2.0/v1{path}",
            headers={"CJ-Access-Token": access_token or _cj_token_manager.access_token()},
            json=json_body or {},
            timeout=min(max(float(timeout), 1.0), 30.0),
        )
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict):
            raise SupplierQuoteError("cj_read_only_response_not_object", service=self.name)
        return payload

    def _live_quote(self, product_name: str) -> SupplierQuote | None:
        import requests
        resp = requests.get(
            "https://developers.cjdropshipping.com/api2.0/v1/product/list",
            headers={"CJ-Access-Token": _cj_token_manager.access_token()},
            params={"productNameEn": product_name, "pageSize": 1},
            timeout=15,
        )
        resp.raise_for_status()
        rows = resp.json().get("data", {}).get("list", [])
        if not rows:
            return None
        row = rows[0]
        return SupplierQuote(
            supplier=self.name,
            product_id=str(row.get("pid", "")),
            product_name=product_name,
            cost=float(row.get("sellPrice", 0) or 0),
            shipping=float(row.get("logisticPrice", 0) or 0),
            fulfillment_days=int(row.get("deliveryTime", self.base_fulfillment_days) or self.base_fulfillment_days),
            reliability=self.base_reliability,
        )

    def _find_existing_order(self, order_number: str) -> str:
        """Look up whether *order_number* (our own order_id, sent as CJ's
        orderNumber) already has a CJ order before creating a new one — a
        retry after a timed-out create call must not risk placing a second
        physical order for the same customer. Returns the existing CJ
        orderId, or "" if CJ's whole order list was read without finding it.

        CJ documents no order-number filter for this list, so every page is
        read and only an exact match counts. Raises ExistingOrderLookupError
        when the list can't be read to its end or its rows carry no number."""
        seen = 0
        for page in range(1, _CJ_ORDER_LIST_MAX_PAGES + 1):
            try:
                resp = _cj_call(
                    "get", f"{_CJ_API}/shopping/order/list",
                    headers={"CJ-Access-Token": _cj_token_manager.access_token()},
                    params={"orderNumber": order_number, "pageNum": page,
                            "pageSize": _CJ_ORDER_LIST_PAGE_SIZE},
                    timeout=15,
                )
                resp.raise_for_status()
                data = resp.json()["data"]
                rows = data["list"] or []
                for row in rows:
                    if "orderNum" not in row and "orderNumber" not in row:
                        raise ValueError("order list rows have no order number")
                    if order_number in (row.get("orderNum"), row.get("orderNumber")):
                        return str(row["orderId"])
                seen += len(rows)
                if not rows and seen < int(data.get("total") or 0):
                    raise ValueError("order list ended before its total")
                # Without a total, only an empty page is the end: CJ may cap the page size.
                done = not rows or seen >= int(data.get("total") or seen + 1)
            except Exception as exc:
                raise ExistingOrderLookupError(str(exc) or type(exc).__name__) from exc
            if done:
                break
        else:
            raise ExistingOrderLookupError(f"order list longer than {seen} orders")
        return ""

    def _resolve_variant_id(self, product_or_variant_id: str) -> str:
        """CJ orders take a variant id (vid), but catalog quotes return the
        product id (pid). Look up the product's variants and use the first
        vid. If the lookup returns nothing usable, the id is assumed to be a
        vid already (callers that stored a vid keep working)."""
        pid = str(product_or_variant_id or "")
        if not pid:
            return ""
        try:
            resp = _cj_call(
                "get", f"{_CJ_API}/product/variant/query",
                headers={"CJ-Access-Token": _cj_token_manager.access_token()},
                params={"pid": pid},
                timeout=15,
            )
            resp.raise_for_status()
            rows = resp.json().get("data")
            if isinstance(rows, list) and rows:
                vid = str(rows[0].get("vid", "") or "")
                if vid:
                    return vid
        except Exception as exc:
            if _cj_is_temporary(exc):  # guessing here would fail the order for good
                raise
            _log.debug("cj_variant_lookup_failed pid=%s error=%s", pid, exc)
        return pid

    def _choose_logistic_name(self, vid: str, qty: int, from_country: str,
                              to_country: str) -> str:
        """Pick the cheapest shipping method CJ offers for this route, or the
        operator's default (CJ_DEFAULT_LOGISTIC_NAME) when the freight
        lookup returns nothing. Returns "" when neither is available, which
        makes the order refuse to submit rather than send an incomplete one."""
        try:
            resp = _cj_call(
                "post", f"{_CJ_API}/logistic/freightCalculate",
                headers={"CJ-Access-Token": _cj_token_manager.access_token()},
                json={"startCountryCode": from_country, "endCountryCode": to_country,
                      "products": [{"quantity": int(qty), "vid": vid}]},
                timeout=15,
            )
            resp.raise_for_status()
            options = resp.json().get("data")
            if isinstance(options, list):
                priced = [o for o in options
                          if isinstance(o, dict) and o.get("logisticName")]
                if priced:
                    best = min(priced, key=lambda o: float(o.get("logisticPrice") or 1e9))
                    return str(best["logisticName"])
        except Exception as exc:
            if _cj_is_temporary(exc) and not os.getenv("CJ_DEFAULT_LOGISTIC_NAME", "").strip():
                raise
            _log.debug("cj_freight_lookup_failed vid=%s error=%s", vid, exc)
        return os.getenv("CJ_DEFAULT_LOGISTIC_NAME", "").strip()

    def _live_place_order(self, order: dict) -> dict:
        order_number = order.get("order_id", "")
        # Reading CJ's list is slow and has a page limit, so only when a create may have gone out.
        existing_id = self._find_existing_order(order_number) if order.get("may_exist", True) else ""
        if existing_id:
            _log.info("cj_order_already_exists order_number=%s cj_order_id=%s — skipping create",
                      order_number, existing_id)
            return {"status": "ok", "supplier_order_id": existing_id, "dry_run": False}

        shipping = order.get("shipping", {}) or {}
        qty = int(order.get("qty", 1) or 1)
        from_country = cj_from_country(order)
        to_country = str(shipping.get("country", "") or "").strip().upper()
        try:  # nothing has been ordered yet, so a failure here can be tried again
            token = _cj_token_manager.access_token()
            vid = self._resolve_variant_id(order.get("supplier_product_id", ""))
            logistic_name = order.get("logistic_name") or self._choose_logistic_name(
                vid, qty, from_country, to_country)
        except Exception as exc:
            _log.warning("cj_order_not_ready order=%s error=%s", order_number, type(exc).__name__)
            return _cj_try_later(f"supplier_not_ready: {exc}")

        payload, missing = build_cj_order_payload(
            order, vid=vid, logistic_name=logistic_name, from_country=from_country)
        if missing:
            _log.warning("cj_order_refused_missing_fields order=%s missing=%s",
                         order_number, ",".join(missing))
            return {"status": "error", "supplier_order_id": "",
                    "error": "missing_required_fields:" + ",".join(missing),
                    "dry_run": False}

        # Checked here, next to the request that costs money: a refund or the kill
        # switch may have come in while the lookups ran.
        halted = _orders_halted()
        check = order.get("before_create")
        try:
            stop = halted or (check() if check else "")
        except Exception as exc:
            return _cj_try_later(f"order_state_unreadable: {exc}")
        if stop:
            return {**_cj_try_later(stop), "held": bool(halted)}
        try:
            resp = _cj_call(
                "post", f"{_CJ_API}/shopping/order/createOrderV2",
                headers={"CJ-Access-Token": token}, json=payload, timeout=15,
            )
        except CJRateLimited as exc:  # CJ turned the request away
            return {**_cj_try_later(str(exc)), "rejected": True}
        if _cj_code(resp) == _CJ_ORDER_EXISTS:
            existing_id = self._find_existing_order(order_number)
            if existing_id:
                return {"status": "ok", "supplier_order_id": existing_id, "dry_run": False}
            return {"status": "error", "supplier_order_id": "",
                    "error": "cj_says_the_order_exists_but_does_not_list_it", "dry_run": False}
        resp.raise_for_status()
        data = resp.json().get("data", {}) or {}
        supplier_order_id = str(data.get("orderId", "") if isinstance(data, dict) else "")
        if not supplier_order_id:
            return {"status": "error", "supplier_order_id": "",
                   "error": "no_order_id_returned", "dry_run": False}
        return {"status": "ok", "supplier_order_id": supplier_order_id, "dry_run": False,
                "sandbox": bool(payload.get("isSandbox")),
                "paid": payload.get("payType") == 2}

    def _live_order_status(self, supplier_order_id: str) -> dict:
        resp = _cj_call(
            "get", f"{_CJ_API}/shopping/order/getOrderDetail",
            headers={"CJ-Access-Token": _cj_token_manager.access_token()},
            params={"orderId": supplier_order_id},
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json().get("data", {})
        cj_status = str(data.get("orderStatus", "")).upper()
        # Default to "unknown" (not "placed") for anything unrecognized —
        # a real CJ cancellation/return-to-sender must never be silently
        # treated as a healthy in-progress order (poll_placed_orders logs
        # "unknown" loudly instead of quietly doing nothing).
        mapped = {"CREATED": "placed", "IN_PRODUCTION": "placed",
                 "SHIPPED": "shipped", "DELIVERED": "delivered",
                 "CANCELLED": "failed", "EXCEPTION": "failed"}.get(cj_status, "unknown")
        result = {"status": mapped}
        tracking = data.get("trackNumber")
        if tracking:
            result["tracking"] = str(tracking)
        return result


class ZendropClient(SupplierClient):
    """Zendrop — https://zendrop.com (partner API)"""
    name = "zendrop"
    api_key_env = "ZENDROP_API_KEY"
    cost_band = (5.0, 28.0)
    shipping_band = (2.0, 6.0)
    base_reliability = 0.86
    base_fulfillment_days = 10

    def _live_quote(self, product_name: str) -> SupplierQuote | None:
        import requests
        resp = requests.get(
            "https://api.zendrop.com/v1/products",
            headers={"Authorization": f"Bearer {os.environ[self.api_key_env]}"},
            params={"search": product_name, "limit": 1},
            timeout=15,
        )
        resp.raise_for_status()
        rows = resp.json().get("data", [])
        if not rows:
            return None
        row = rows[0]
        return SupplierQuote(
            supplier=self.name,
            product_id=str(row.get("id", "")),
            product_name=product_name,
            cost=float(row.get("cost", 0) or 0),
            shipping=float(row.get("shipping_cost", 0) or 0),
            fulfillment_days=int(row.get("processing_days", self.base_fulfillment_days) or self.base_fulfillment_days),
            reliability=self.base_reliability,
        )


class SpocketClient(SupplierClient):
    """Spocket — US/EU-focused suppliers, faster shipping, higher cost."""
    name = "spocket"
    api_key_env = "SPOCKET_API_KEY"
    cost_band = (8.0, 35.0)
    shipping_band = (3.0, 8.0)
    base_reliability = 0.90
    base_fulfillment_days = 5

    def _live_quote(self, product_name: str) -> SupplierQuote | None:
        import requests
        resp = requests.get(
            "https://api.spocket.co/api/v1/products",
            headers={"Authorization": f"Bearer {os.environ[self.api_key_env]}"},
            params={"query": product_name, "per_page": 1},
            timeout=15,
        )
        resp.raise_for_status()
        rows = resp.json().get("products", [])
        if not rows:
            return None
        row = rows[0]
        return SupplierQuote(
            supplier=self.name,
            product_id=str(row.get("id", "")),
            product_name=product_name,
            cost=float(row.get("cost", 0) or 0),
            shipping=float(row.get("shipping_cost", 0) or 0),
            fulfillment_days=self.base_fulfillment_days,
            reliability=self.base_reliability,
        )


class PrintfulClient(SupplierClient):
    """Printful — print-on-demand; higher unit cost, near-perfect reliability."""
    name = "printful"
    api_key_env = "PRINTFUL_API_KEY"
    cost_band = (10.0, 40.0)
    shipping_band = (3.5, 9.0)
    base_reliability = 0.95
    base_fulfillment_days = 6

    def _live_quote(self, product_name: str) -> SupplierQuote | None:
        import requests
        resp = requests.get(
            "https://api.printful.com/products",
            headers={"Authorization": f"Bearer {os.environ[self.api_key_env]}"},
            params={"search": product_name},
            timeout=15,
        )
        resp.raise_for_status()
        rows = resp.json().get("result", [])
        if not rows:
            return None
        row = rows[0]
        return SupplierQuote(
            supplier=self.name,
            product_id=str(row.get("id", "")),
            product_name=product_name,
            cost=float(row.get("price", 0) or 0),
            shipping=4.5,   # Printful flat-rate estimate; refined at order time
            fulfillment_days=self.base_fulfillment_days,
            reliability=self.base_reliability,
        )


class AutoDSClient(SupplierClient):
    """AutoDS — https://www.autods.com (aggregates AliExpress/Walmart/Amazon
    sourcing behind one API). Genuinely differentiated from the other four
    clients here: it's a cross-supplier aggregator with automated price/
    stock monitoring, not another single-catalog reseller wrapper.

    AutoDS API access requires account approval + a one-time activation fee
    (per autods.com/api/) — there is no free/instant sandbox to verify
    against, the same situation CJ/Zendrop/Spocket/Printful started from.
    The endpoint path/response shape below is a best-effort placeholder
    matching AutoDS's documented REST conventions; SupplierClient.quote()'s
    existing try/except already degrades any live-call failure (wrong
    field name included) to the deterministic mock quote, so an
    unverified shape here is exactly as safe as a network outage would be
    — refine against the real developer portal once an approved account
    exists.
    """
    name = "autods"
    api_key_env = "AUTODS_API_KEY"
    cost_band = (5.0, 30.0)
    shipping_band = (2.0, 7.0)
    base_reliability = 0.85
    base_fulfillment_days = 9

    def _live_quote(self, product_name: str) -> SupplierQuote | None:
        import requests
        resp = requests.get(
            "https://api.autods.com/v1/products/search",
            headers={"Authorization": f"Bearer {os.environ[self.api_key_env]}"},
            params={"query": product_name, "limit": 1},
            timeout=15,
        )
        resp.raise_for_status()
        rows = resp.json().get("products", [])
        if not rows:
            return None
        row = rows[0]
        return SupplierQuote(
            supplier=self.name,
            product_id=str(row.get("id", "")),
            product_name=product_name,
            cost=float(row.get("cost", 0) or 0),
            shipping=float(row.get("shipping_cost", 0) or 0),
            fulfillment_days=int(row.get("processing_days", self.base_fulfillment_days) or self.base_fulfillment_days),
            reliability=self.base_reliability,
        )


_CLIENTS: list[SupplierClient] = [
    CJDropshippingClient(),
    ZendropClient(),
    SpocketClient(),
    PrintfulClient(),
    AutoDSClient(),
]

_CLIENTS_BY_NAME: dict[str, SupplierClient] = {c.name: c for c in _CLIENTS}


def get_client(supplier_name: str) -> SupplierClient | None:
    """Look up a registered supplier client by its .name (e.g. "cj_dropshipping")."""
    return _CLIENTS_BY_NAME.get(supplier_name)


def quote_all(product_name: str) -> list[SupplierQuote]:
    """Collect quotes from every supplier concurrently (None results dropped).

    Live supplier calls are network-bound (~1-3s each); querying all four in
    a thread pool turns worst-case ~12s sequential into ~3s.  Result order
    stays deterministic (client registration order), so downstream scoring
    and tests are unaffected.
    """
    from concurrent.futures import ThreadPoolExecutor

    def _safe_quote(client: SupplierClient) -> SupplierQuote | None:
        try:
            return client.quote(product_name)
        except Exception as exc:
            _log.debug("supplier_quote_error supplier=%s error=%s", client.name, exc)
            return None

    with ThreadPoolExecutor(max_workers=len(_CLIENTS)) as pool:
        results = list(pool.map(_safe_quote, _CLIENTS))
    return [q for q in results if q is not None]


def _effective_reliability(quote: SupplierQuote, category: str) -> float:
    """Observed feedback reliability when available (Phase 6c, gated by
    SUPPLIER_FEEDBACK_LIVE), else the quote's own static class reliability."""
    if not supplier_feedback_live():
        return quote.reliability
    return supplier_feedback.reliability_for(
        quote.supplier, category, static_default=quote.reliability)


def _risk_adjusted_cost(quote: SupplierQuote, category: str) -> float:
    """Landed cost inflated by a reliability-sensitive return/complaint-risk
    markup (Phase 6a): a category baseline return rate, plus an additional
    markup for suppliers with weaker reliability — worse quality control
    plausibly correlates with more returns/complaints, independent of
    category. Differentiates suppliers within the same call (unlike simply
    scaling every candidate's cost by the same category rate, which would
    be a no-op for ranking)."""
    reliability = _effective_reliability(quote, category)
    base_rate = category_return_rate(category)
    reliability_markup = max(0.0, 1.0 - reliability) * RETURN_RELIABILITY_SENSITIVITY
    effective_rate = min(0.9, base_rate + reliability_markup)
    return quote.landed_cost * (1.0 + effective_rate)


def _supplier_risk_ranking_live() -> bool:
    return os.getenv("SUPPLIER_RISK_RANKING_LIVE", "false").lower() == "true"


def find_best_supplier(product_name: str, category: str = "general") -> SupplierQuote | None:
    """Cheapest landed cost among suppliers above the reliability floor.

    Phase 6a/6c add a risk-adjusted ranking (category-aware return-rate risk
    plus a reliability-sensitive markup — and, when SUPPLIER_FEEDBACK_LIVE
    is also on, observed EMA reliability instead of the static per-class
    constant) as a shadow-mode alternative: both the legacy plain-landed-
    cost pick and the risk-adjusted pick are always computed and journaled,
    but the legacy pick is what's returned until SUPPLIER_RISK_RANKING_LIVE
    is flipped on — existing callers/tests keep today's exact selection.

    Falls back to the most reliable quote when nothing clears the floor
    (the reliability floor itself already accounts for observed feedback
    when SUPPLIER_FEEDBACK_LIVE is on), and returns None only when no
    supplier produced any quote at all.
    """
    quotes = quote_all(product_name)
    if not quotes:
        return None

    reliable = [q for q in quotes if _effective_reliability(q, category) >= _MIN_RELIABILITY]
    pool = reliable if reliable else quotes

    legacy_pick = min(pool, key=lambda q: q.landed_cost)
    risk_adjusted_pick = min(pool, key=lambda q: _risk_adjusted_cost(q, category))
    live = _supplier_risk_ranking_live()

    try:
        from backend.orchestration.event_store import event_store, new_workflow_id
        event_store.append(
            new_workflow_id("supplierrank"), "shadow_supplier_ranking",
            workflow="suppliers", step="find_best_supplier",
            data={
                "product_name": product_name,
                "category": category,
                "legacy_supplier": legacy_pick.supplier,
                "risk_adjusted_supplier": risk_adjusted_pick.supplier,
                "live": live,
            },
        )
    except Exception:
        # journaling must never break supplier selection, but a silent
        # failure here means the crash-recovery journal event_store's
        # incomplete_workflows() relies on has quietly stopped being written
        _log.warning("supplier_ranking_journal_failed product=%s", product_name,
                    exc_info=True)

    return risk_adjusted_pick if live else legacy_pick

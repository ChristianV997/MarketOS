"""backend.commerce.inventory_sync — keep brand catalogs current.

The catalog is created once by build_product(); nothing since Phase A
re-checked whether a supplier's cost drifted, whether they went out of
stock, or whether the retail price still hits the target margin. This
module closes that gap: for each brand's live catalog entries, re-quote
the bound supplier, recompute retail price on meaningful cost drift, and
pause listings whose supplier can no longer fulfill them.

Always journals shadow_inventory_sync (legacy price/status vs proposed).
When INVENTORY_SYNC_LIVE=true, stockout pauses are applied: they only reduce
exposure. Reprices are never applied here: this path has no verified client
workspace or approval, so a later authorized execution path must consume
verified proposals.
"""
from __future__ import annotations

import logging
import math
import os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Mapping, Sequence

_log = logging.getLogger(__name__)

_REPRICE_THRESHOLD_PCT = float(os.getenv("INVENTORY_REPRICE_THRESHOLD_PCT", "5.0"))


def _live() -> bool:
    return os.getenv("INVENTORY_SYNC_LIVE", "false").lower() == "true"


def _quote_fetch_live() -> bool:
    return os.getenv("INVENTORY_SYNC_QUOTES_LIVE", "false").lower() == "true"


_NO_OBSERVATION = object()


def _finite_number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except Exception:
        return None
    return number if math.isfinite(number) else None


def _get_landed_cost(quote: Any) -> float | None:
    """Require an explicit positive landed total or both known cost components."""
    landed = _quote_value(quote, "landed_cost")
    # Both legacy SupplierQuote and SupplierOffer names are accepted. An
    # explicit second alias must not hide a larger or invalid observation.
    components: list[float | None] = []
    for names in (("unit_cost", "cost"), ("shipping_cost", "shipping")):
        known: list[float] = []
        for name in names:
            component = _quote_value(quote, name)
            if component is not _MISSING and component is not None:
                number = _finite_number(component)
                if number is None or number < 0:
                    return None
                known.append(number)
        if known and any(round(value, 2) != round(known[0], 2) for value in known):
            return None
        components.append(max(known) if known else None)
    unit, shipping = components
    known_components = [value for value in components if value is not None]
    if landed is not _MISSING and landed is not None:
        total = _finite_number(landed)
        # The total may include additional freight, duties or fees, but
        # cannot understate the observed nonnegative cost components.
        # Compare at catalog cent precision; never invent an adjustment.
        known_sum = sum(known_components)
        if total is None or not math.isfinite(known_sum) or round(total, 2) < round(known_sum, 2):
            return None
    else:
        if unit is None or shipping is None:
            return None
        total = _finite_number(round(unit + shipping, 2))
    return total if total is not None and total > 0 else None


def _stock_state(quote: Any) -> tuple[str, str]:
    """Distinguish observed availability, observed stockout, missing and invalid."""
    if quote is None:
        return "unknown", "no_supplier_quote"
    flags = (_quote_value(quote, "stock_ok"), _quote_value(quote, "in_stock"))
    if any(flag is not _MISSING and flag is not None and not isinstance(flag, bool)
           for flag in flags):
        return "invalid", "invalid_stock_flag"
    quantity, units = _strict_inventory(quote)
    if quantity == "invalid":
        return "invalid", "invalid_inventory_units"
    if any(flag is False for flag in flags):
        return "stockout", "supplier_out_of_stock"
    if quantity == "quantity" and units == 0:
        return "stockout", "zero_inventory_units"
    if any(flag is True for flag in flags) or quantity == "quantity":
        return "available", ""
    return "unknown", "unknown_inventory_availability"


def _is_out_of_stock(quote: Any) -> tuple[bool, str]:
    """Check whether *quote* indicates a stockout.

    Returns (is_out_of_stock, reason).
    Preserves unknown-versus-zero: inventory_units=None is unknown (in stock),
    inventory_units <= 0 is an explicit zero / stockout.
    """
    if quote is None:
        return True, "no_supplier_quote"

    # Explicit stock_ok flag
    stock_ok = _quote_value(quote, "stock_ok")
    if stock_ok is False:
        return True, "supplier_out_of_stock"

    # Explicit in_stock flag
    in_stock = _quote_value(quote, "in_stock")
    if in_stock is False:
        return True, "supplier_out_of_stock"

    # Preserving unknown-versus-zero: None is unknown (in stock), <= 0 is zero (out of stock)
    units = _quote_value(quote, "inventory_units")
    if units is _MISSING:
        units = None
    if units is not None:
        try:
            int_units = int(units)
            if int_units <= 0:
                return True, "zero_inventory_units"
        except (OverflowError, ValueError, TypeError):
            pass

    return False, ""


def _observation_time(quote: Any) -> datetime | None:
    observed = _quote_value(_quote_value(quote, "quality"), "observed_at")
    if isinstance(observed, str):
        try:
            observed = datetime.fromisoformat(observed)
        except ValueError:
            return None
    return observed if isinstance(observed, datetime) else None


def _is_stale_observation(quote: Any, *, max_age_hours: float = 48.0) -> bool:
    """Check if *quote* carries data quality metadata indicating stale data."""
    quality = _quote_value(quote, "quality")
    if quality is _MISSING or quality is None:
        return False

    from evaluation.quality import quality_reasons
    from datetime import datetime, timezone
    if isinstance(quality, Mapping):
        from backend.commerce.contracts import _quality_from_dict
        quality_data = dict(quality)
        observed_at = quality_data.get("observed_at")
        if isinstance(observed_at, str):
            try:
                parsed_at = datetime.fromisoformat(observed_at)
            except ValueError:
                parsed_at = None
        else:
            parsed_at = observed_at if isinstance(observed_at, datetime) else None
        if observed_at is not None and parsed_at is None:
            return True
        if parsed_at is not None and parsed_at.tzinfo is None:
            quality_data["observed_at"] = parsed_at.replace(tzinfo=timezone.utc).isoformat()
        quality = _quality_from_dict(quality_data)
    else:
        from dataclasses import replace
        from evaluation.contracts import DataQuality
        if isinstance(quality, DataQuality):
            if not isinstance(quality.observed_at, datetime):
                return True
            if quality.observed_at.tzinfo is None:
                quality = replace(
                    quality,
                    observed_at=quality.observed_at.replace(tzinfo=timezone.utc),
                )
    reasons = quality_reasons(quality, max_age_hours=max_age_hours)
    return "stale_data" in reasons


def _has_untrusted_time(quote: Any, *, max_age_hours: float = 48.0) -> bool:
    """Reprice evidence: do not manufacture times; malformed/future times are unsafe."""
    raw = _quote_value(_quote_value(quote, "quality"), "observed_at")
    if raw is _MISSING or raw is None:
        return False  # absence is advisory only
    observed = _observation_time(quote)
    if observed is None:
        return True
    if observed.tzinfo is None:
        observed = observed.replace(tzinfo=timezone.utc)
    age = datetime.now(timezone.utc) - observed
    return age > timedelta(hours=max_age_hours) or age < timedelta(0)


def _stock_observation_conflicts(quote: Any) -> bool:
    """Availability and quantity can disagree; a pause is then conservative only."""
    flags = (_quote_value(quote, "stock_ok"), _quote_value(quote, "in_stock"))
    quantity, units = _strict_inventory(quote)
    positive = any(flag is True for flag in flags) or (quantity == "quantity" and units > 0)
    negative = any(flag is False for flag in flags) or (quantity == "quantity" and units == 0)
    return positive and negative


def _verified_live_observation(entry: Any, quote: Any) -> bool:
    quality = _quote_value(quote, "quality")
    observed = _observation_time(quote)
    source = _quote_value(quality, "source_ref")
    # This is an evidence-quality check only, not independent source or
    # tenant verification. Legacy missing or ambiguous bindings cannot pass.
    bound = (entry.supplier, entry.supplier_product_id)
    if not all(isinstance(value, str) and bool(value.strip()) for value in bound):
        return False
    if not _has_exact_quote_identity(quote, bound) or _stock_observation_conflicts(quote):
        return False
    return (
        _quote_value(quality, "provenance") == "live"
        and _quote_value(quality, "attribution") == "attributed"
        and _quote_value(quality, "completeness") == "complete"
        and isinstance(source, str) and bool(source.strip())
        and observed is not None and observed.tzinfo is not None
        and not _has_untrusted_time(quote)
    )


_MISSING = object()


def _quote_value(quote: Any, *names: str) -> Any:
    """Read a quote field without collapsing missing fields into zero values."""
    for name in names:
        if isinstance(quote, Mapping):
            if name in quote:
                return quote[name]
        else:
            try:
                return getattr(quote, name)
            except Exception:
                continue
    return _MISSING


def _quote_identity(quote: Any) -> tuple[str, str]:
    supplier = _quote_value(quote, "supplier")
    if supplier is _MISSING or not supplier:
        supplier = _quote_value(quote, "supplier_id")
    product_id = _quote_value(quote, "product_id")
    if product_id is _MISSING or not product_id:
        product_id = _quote_value(quote, "supplier_product_id")
    return (
        "" if supplier is _MISSING or supplier is None else str(supplier),
        "" if product_id is _MISSING or product_id is None else str(product_id),
    )



def _has_exact_quote_identity(quote: Any, bound: tuple[str, str]) -> bool:
    if not all(isinstance(value, str) and bool(value.strip()) for value in bound):
        return False
    if _quote_identity(quote) != bound:
        return False
    for names, expected in ((("supplier", "supplier_id"), bound[0]),
                            (("product_id", "supplier_product_id"), bound[1])):
        for name in names:
            value = _quote_value(quote, name)
            if value is not _MISSING and value is not None and value != "" and str(value) != expected:
                return False
    return True


def _names_another_sku(entry: Any, quote: Any) -> bool:
    """True when *quote* names SKUs and none of them is this listing's.

    Only meaningful for a listing bound to a SKU. A quote naming no SKU, or our
    own product id, is not another product's evidence.
    """
    if not entry.supplier_product_id:
        return False
    names = {
        str(value)
        for value in (_quote_value(quote, "product_id"),
                      _quote_value(quote, "supplier_product_id"))
        if value is not _MISSING and value is not None and value != ""
    }
    return bool(names) and not names & {str(entry.supplier_product_id), str(entry.product_id)}


def _inventory_signature(quote: Any) -> tuple[str, Any]:
    """Return a stable quantity state, retaining unknown versus explicit zero."""
    units = _quote_value(quote, "inventory_units")
    if units is _MISSING or units is None:
        return ("unknown", None)
    try:
        return ("quantity", int(units))
    except (OverflowError, TypeError, ValueError):
        return ("invalid", str(units))


def _strict_inventory(quote: Any) -> tuple[str, Any]:
    """Reprice evidence: only a finite, whole, nonnegative quantity counts."""
    units = _quote_value(quote, "inventory_units")
    if units is _MISSING or units is None:
        return ("unknown", None)
    number = _finite_number(units)
    if number is None or number < 0 or not number.is_integer():
        return ("invalid", str(units))
    return ("quantity", int(number))


def _numeric_field_signature(value: Any) -> tuple[str, Any]:
    if value is _MISSING or value is None:
        return ("missing", None)
    number = _finite_number(value)
    if number is not None:
        return ("number", round(number, 8))
    return ("invalid", str(value))


def _strict_number_signature(value: Any) -> tuple[str, Any]:
    if value is _MISSING or value is None:
        return ("missing", None)
    number = _finite_number(value)
    if number is not None and number >= 0:
        return ("number", round(number, 8))
    return ("invalid", str(value))


def _landed_cost_signature(quote: Any) -> tuple[Any, ...]:
    """Keep missing cost evidence distinct from an explicit numeric zero."""
    landed = _quote_value(quote, "landed_cost")
    if landed is not _MISSING and landed is not None:
        return ("landed", _numeric_field_signature(landed))

    unit_cost = _quote_value(quote, "unit_cost", "cost")
    shipping = _quote_value(quote, "shipping_cost", "shipping")
    if unit_cost is _MISSING and shipping is _MISSING:
        return ("missing", None)
    return (
        "components",
        _numeric_field_signature(unit_cost),
        _numeric_field_signature(shipping),
    )


def _strict_cost_signature(quote: Any) -> tuple[Any, ...]:
    """Keep missing cost evidence distinct from an explicit numeric zero."""
    return (
        _strict_number_signature(_quote_value(quote, "landed_cost")),
        _strict_number_signature(_quote_value(quote, "unit_cost")),
        _strict_number_signature(_quote_value(quote, "cost")),
        _strict_number_signature(_quote_value(quote, "shipping_cost")),
        _strict_number_signature(_quote_value(quote, "shipping")),
    )


def _currency_matches_catalog(quote: Any) -> bool:
    # The legacy CatalogEntry and margin calculator are USD-only; no FX inference.
    currency = _quote_value(quote, "currency")
    return isinstance(currency, str) and currency.strip().upper() == "USD"


def _reconciliation_signature(quote: Any) -> tuple[Any, ...]:
    """Fields whose disagreement could change reconciliation or its safety."""
    stock_ok = _quote_value(quote, "stock_ok")
    in_stock = _quote_value(quote, "in_stock")
    currency = _quote_value(quote, "currency")
    return (
        _quote_identity(quote),
        _inventory_signature(quote),
        ("missing" if stock_ok is _MISSING else stock_ok),
        ("missing" if in_stock is _MISSING else in_stock),
        _landed_cost_signature(quote),
        ("missing" if currency is _MISSING else currency),
    )


def _strict_signature(quote: Any) -> tuple[Any, ...]:
    """Fields whose disagreement makes an observation unfit for repricing."""
    stock_ok = _quote_value(quote, "stock_ok")
    in_stock = _quote_value(quote, "in_stock")
    currency = _quote_value(quote, "currency")
    return (
        _quote_identity(quote),
        _strict_inventory(quote),
        ("missing" if stock_ok is _MISSING else repr(stock_ok)),
        ("missing" if in_stock is _MISSING else repr(in_stock)),
        _strict_cost_signature(quote),
        ("missing" if currency is _MISSING else repr(currency)),
    )


def _stable_observation_key(quote: Any) -> tuple[str, ...]:
    """Sort equivalent observations without depending on input order."""
    quality = _quote_value(quote, "quality")
    quality_values = tuple(
        str(_quote_value(quality, field))
        if _quote_value(quality, field) is not _MISSING
        else ""
        for field in ("provenance", "attribution", "completeness", "source_ref", "observed_at")
    )
    return (
        *_quote_identity(quote),
        repr(_reconciliation_signature(quote)),
        *quality_values,
    )


@dataclass(frozen=True)
class _ConflictingObservation:
    """Fresh observations disagreed: usable to pause, never to reprice."""
    quote: Any


def _select_consistent_observation(quotes: Sequence[Any]) -> Any | None:
    """Select a deterministic quote or fail closed on fresh disagreement.

    Stale observations are retained only when no fresh observation exists so
    callers can preserve the existing skip-stale classification. If fresh
    observations disagree, an explicit out-of-stock observation is the only
    safe representative; otherwise no quote is returned, which pauses.
    """
    if not quotes:
        return None

    fresh_quotes = [quote for quote in quotes if not _is_stale_observation(quote)]
    candidates = fresh_quotes or list(quotes)
    if not fresh_quotes:
        return sorted(candidates, key=_stable_observation_key)[0]

    if len({_reconciliation_signature(quote) for quote in candidates}) == 1:
        representative = sorted(candidates, key=_stable_observation_key)[0]
        if len({_strict_signature(quote) for quote in candidates}) == 1:
            return representative
        return _ConflictingObservation(representative)

    # A disagreement containing an explicit stockout must not be resolved to
    # an optimistic in-stock observation. Preserve the zero/out-of-stock
    # classification and its provenance while failing closed on other conflicts.
    conservative = [quote for quote in candidates if _is_out_of_stock(quote)[0]]
    if conservative:
        return _ConflictingObservation(sorted(conservative, key=_stable_observation_key)[0])
    return None


def _extract_provenance(entry: Any, quote: Any | None) -> dict[str, Any]:
    """Extract supplier and quality provenance for auditability."""
    if quote:
        supplier = _quote_value(quote, "supplier")
        if supplier is _MISSING or not supplier:
            supplier = _quote_value(quote, "supplier_id")
        supplier_product_id = _quote_value(quote, "product_id")
        if supplier_product_id is _MISSING or not supplier_product_id:
            supplier_product_id = _quote_value(quote, "supplier_product_id")
        if supplier is _MISSING or supplier is None:
            supplier = ""
        if supplier_product_id is _MISSING or supplier_product_id is None:
            supplier_product_id = ""
    else:
        supplier = entry.supplier
        supplier_product_id = entry.supplier_product_id

    prov: dict[str, Any] = {
        "supplier": supplier,
        "supplier_product_id": supplier_product_id,
    }
    if quote is not None:
        quality = _quote_value(quote, "quality")
        if quality is not _MISSING and quality is not None:
            if hasattr(quality, "provenance"):
                prov["provenance"] = quality.provenance
                if getattr(quality, "source_ref", ""):
                    prov["source_ref"] = quality.source_ref
            elif isinstance(quality, Mapping):
                prov["provenance"] = quality.get("provenance", "unknown")
                if quality.get("source_ref"):
                    prov["source_ref"] = quality["source_ref"]
    return {k: v for k, v in prov.items() if v}


def _offer_matches_entry(
    entry: Any,
    quote: Any,
    *,
    mapping_key_is_authoritative: bool = False,
) -> bool:
    product_id = _quote_value(quote, "product_id")
    if product_id is _MISSING or not product_id:
        product_id = _quote_value(quote, "supplier_product_id")
    product_name = _quote_value(quote, "product_name")
    title = _quote_value(quote, "title")
    has_product_name = any(
        value is not _MISSING and bool(value)
        for value in (product_name, title)
    )
    if mapping_key_is_authoritative and not has_product_name:
        return True
    return (
        (product_id is not _MISSING and bool(product_id)
         and product_id in (entry.product_id, entry.supplier_product_id))
        or (product_name is not _MISSING and bool(product_name)
            and product_name == entry.title)
        or (title is not _MISSING and bool(title) and title == entry.title)
    )


def _requote(
    entry: Any,
    offers: Sequence[Any] | Mapping[str, Any] | None = None,
) -> Any | None:
    """Find the current quote from *entry*'s bound supplier, if any.

    If *offers* is provided (e.g. offline supplier offers or observations),
    reconciles directly against them. Otherwise queries quote_all(entry.title).
    Live provider fetching requires INVENTORY_SYNC_QUOTES_LIVE=true.
    Prioritizes matching both supplier identity and supplier_product_id.
    """
    if offers is None and not _quote_fetch_live():
        return _NO_OBSERVATION
    if offers is not None and not offers:
        return _NO_OBSERVATION

    quotes: list[Any] = []
    if offers is not None:
        if isinstance(offers, Mapping):
            candidates: list[Any] = []
            for key in (entry.product_id, entry.supplier_product_id, entry.title):
                if key and key in offers:
                    val = offers[key]
                    if isinstance(val, (list, tuple)):
                        candidates.extend(val)
                    else:
                        candidates.append(val)
            candidates = [
                quote for quote in candidates
                if _offer_matches_entry(entry, quote, mapping_key_is_authoritative=True)
            ]
            if not candidates and "" in offers:
                fallback = offers[""]
                candidates = list(fallback) if isinstance(fallback, (list, tuple)) else [fallback]
                candidates = [quote for quote in candidates if _offer_matches_entry(entry, quote)]
            quotes = candidates
        elif isinstance(offers, (list, tuple)):
            quotes = [quote for quote in offers if _offer_matches_entry(entry, quote)]
    else:
        from backend.validation.suppliers import quote_all
        quotes = quote_all(entry.title)

    if not quotes:
        return None

    # Exact match on both supplier and supplier_product_id
    if entry.supplier and entry.supplier_product_id:
        exact_matches = [
            q for q in quotes
            if _quote_identity(q) == (entry.supplier, entry.supplier_product_id)
        ]
        if exact_matches:
            return _select_consistent_observation(exact_matches)

    # Match on supplier name
    if entry.supplier:
        matches = [
            q for q in quotes
            if _quote_identity(q)[0] == entry.supplier
        ]
        if matches:
            ours = [q for q in matches if not _names_another_sku(entry, q)]
            if ours:
                return _select_consistent_observation(ours)
            # Only other SKUs: the supplier still quotes, but not this listing.
            return sorted(matches, key=_stable_observation_key)[0]
        return None  # bound supplier no longer quoting -> treat as stockout

    return _select_consistent_observation(quotes)


def _reprice_action(entry: Any, quote: Any) -> dict[str, Any] | None:
    """Return a proposed reprice action if landed-cost drift exceeds the
    threshold, else None (no action needed)."""
    from backend.validation.margin_calculator import suggest_retail_price

    current_cost = _finite_number(entry.landed_cost)
    if current_cost is None or current_cost <= 0:
        return None
    quote_landed_cost = _get_landed_cost(quote)
    if quote_landed_cost is None:
        return None
    drift_pct = abs(quote_landed_cost - current_cost) / current_cost * 100
    if drift_pct < _REPRICE_THRESHOLD_PCT:
        return None

    new_price = suggest_retail_price(quote_landed_cost, target_net_margin_pct=20.0)
    action: dict[str, Any] = {
        "action": "reprice",
        "product_id": entry.product_id,
        "old_price": entry.retail_price,
        "new_price": round(new_price, 2),
        "old_landed_cost": current_cost,
        "new_landed_cost": quote_landed_cost,
        "drift_pct": round(drift_pct, 2),
    }
    prov = _extract_provenance(entry, quote)
    if prov:
        action["provenance"] = prov
    return action


def _reprice_blocker(entry: Any, quote: Any, conflicting: bool) -> tuple[str, str]:
    """Why *quote* cannot support a reprice, as (action, reason); ("", "") if it can."""
    if _has_untrusted_time(quote):
        return "skip_stale", "stale_observation"
    bound = (entry.supplier, entry.supplier_product_id)
    if all(bound) and not _has_exact_quote_identity(quote, bound):
        return "skip_unavailable", "no_supplier_quote"  # never price from another SKU
    state, reason = _stock_state(quote)
    if state == "invalid":
        return "skip_invalid", reason
    if _get_landed_cost(quote) is None:
        return "skip_invalid", "invalid_landed_cost"
    if conflicting or state != "available":
        return "skip_unavailable", reason or "conflicting_observations"
    if not _currency_matches_catalog(quote):
        return "skip_unavailable", "unverified_or_mismatched_currency"
    if (_finite_number(entry.landed_cost) or 0) <= 0:
        return "skip_unavailable", "unknown_catalog_landed_cost"
    return "", ""


def reconcile_brand(
    brand: Any,
    offers: Sequence[Any] | Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Re-quote every live catalog entry for *brand*; reprice/pause as needed.

    Accepts optional *offers* for deterministic offline batch reconciliation.
    Preserves unknown-versus-zero stock quantities, tracks supplier provenance,
    and handles duplicate/stale observations idempotently.

    All actions are journaled as shadow_inventory_sync. With
    INVENTORY_SYNC_LIVE=true a stockout pause is applied to the storefront: it
    only stops sales, so it does not wait for stronger evidence, including a
    bound supplier returning no quote at all. Evidence naming only another SKU
    is not evidence about the listing and neither pauses nor reprices it.
    Reprices are proposals only, and need evidence good enough to be proposed.
    """
    from backend.commerce.catalog import STATUS_LIVE, STATUS_PAUSED, product_catalog
    from backend.commerce.storefront import get_storefront

    live_requested = _live()
    entries = product_catalog.for_brand(brand.brand_id, status=STATUS_LIVE)
    actions: list[dict] = []
    seen_products: set[str] = set()
    verified_products: set[str] = set()

    for entry in entries:
        if entry.product_id in seen_products:
            continue
        seen_products.add(entry.product_id)

        try:
            if offers is not None:
                quote = _requote(entry, offers=offers)
            else:
                quote = _requote(entry)
        except Exception as exc:
            _log.debug("inventory_requote_failed product=%s error=%s", entry.product_id, exc)
            quote = None

        conflicting = isinstance(quote, _ConflictingObservation)
        if conflicting:
            quote = quote.quote
        if quote is _NO_OBSERVATION:
            actions.append({
                "action": "skip_unavailable",
                "product_id": entry.product_id,
                "reason": (
                    "supplier_quote_fetch_disabled"
                    if offers is None else "no_supplier_observation"
                ),
            })
            continue

        # Another SKU's stock or cost says nothing about this listing.
        if quote is not None and _names_another_sku(entry, quote):
            actions.append({
                "action": "skip_unavailable",
                "product_id": entry.product_id,
                "reason": "supplier_sku_mismatch",
                "provenance": _extract_provenance(entry, quote),
            })
            continue

        if quote is not None and _is_stale_observation(quote):
            _log.warning("inventory_sync_stale_observation product=%s brand=%s", entry.product_id, brand.brand_id)
            actions.append({
                "action": "skip_stale",
                "product_id": entry.product_id,
                "reason": "stale_observation",
                "provenance": _extract_provenance(entry, quote),
            })
            continue

        is_stockout, stockout_reason = _is_out_of_stock(quote)
        if is_stockout:
            action: dict[str, Any] = {
                "action": "pause_stockout",
                "product_id": entry.product_id,
                "reason": stockout_reason,
            }
            if conflicting or _stock_observation_conflicts(quote):
                action["observation_conflict"] = True
            prov = _extract_provenance(entry, quote)
            if prov:
                action["provenance"] = prov
            actions.append(action)
            continue

        action_type, reason = _reprice_blocker(entry, quote, conflicting)
        if reason:
            action = {"action": action_type, "product_id": entry.product_id, "reason": reason}
            prov = _extract_provenance(entry, quote)
            if prov:
                action["provenance"] = prov
            actions.append(action)
            continue

        reprice = _reprice_action(entry, quote)
        if reprice:
            if _verified_live_observation(entry, quote):
                verified_products.add(entry.product_id)
            actions.append(reprice)

    if live_requested:
        pauses = any(action["action"] == "pause_stockout" for action in actions)
        storefront = get_storefront(brand) if pauses else None
        for action in actions:
            action["applied"] = False
            if action["action"] == "reprice":
                # The legacy env flag was not a client-scoped approval.
                action["apply_blocked_reason"] = (
                    "approval_and_workspace_required"
                    if action["product_id"] in verified_products
                    else "unverified_supplier_observation"
                )
            if action["action"] != "pause_stockout":
                continue
            # Each pause applies independently so one storefront failure
            # doesn't abort the rest of the batch.
            try:
                storefront.update_product(brand, action["product_id"],
                                          status=STATUS_PAUSED, stock_ok=False)
                action["applied"] = True
            except Exception as exc:
                action["apply_error"] = str(exc)
                _log.warning("inventory_sync_apply_failed brand=%s product=%s action=%s error=%s",
                            brand.brand_id, action["product_id"], action["action"], exc,
                            exc_info=True)

    live = any(action.get("applied") for action in actions)
    _journal(brand.brand_id, actions, live)
    return {
        "status": "ok", "checked": len(entries), "actions": actions,
        "live": live, "live_requested": live_requested,
    }


def _journal(brand_id: str, actions: list[dict], live: bool) -> None:
    if not actions:
        return
    try:
        from backend.orchestration.event_store import event_store, new_workflow_id
        event_store.append(
            new_workflow_id("inventory"), "shadow_inventory_sync",
            workflow="inventory_sync", step="reconcile",
            data={"brand_id": brand_id, "actions": actions, "live": live},
        )
    except Exception:
        _log.warning("inventory_sync_journal_failed brand=%s", brand_id, exc_info=True)


def reconcile_all_brands(
    offers_by_brand: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Reconcile every active brand's catalog. Returns a rollup summary."""
    from backend.commerce.brands import brand_registry

    total_checked = 0
    total_actions = 0
    total_applied = 0
    per_brand = []
    for brand in brand_registry.all():
        if not brand.active:
            continue
        if offers_by_brand is None:
            brand_offers = None
        else:
            brand_offers = offers_by_brand.get(brand.brand_id, ())
            if brand_offers is None:
                brand_offers = ()
        result = reconcile_brand(brand, offers=brand_offers)
        total_checked += result["checked"]
        total_actions += len(result["actions"])
        total_applied += sum(1 for a in result["actions"] if a.get("applied"))
        if result["actions"]:
            per_brand.append({"brand_id": brand.brand_id,
                              "actions": len(result["actions"])})

    return {"status": "ok" if total_checked else "skipped",
            "brands_checked": len([b for b in brand_registry.all() if b.active]),
            "products_checked": total_checked,
            "actions_taken": total_actions,  # compatibility: proposed/skipped actions
            "applied_actions": total_applied,
            "per_brand": per_brand}

"""What a client document may say about the stored research and the proposed fee.

Selection only: scores, grade, freshness and price range come from the market research report, and contribution
figures from the discovery run over the Decimal economics kernel. A value nobody supplied is ``"unknown"``.
The synthesis counts a missing score as zero and discovery counts an unstated tax or duty rate as zero, so
neither zero is allowed to reach a client here.
"""
from __future__ import annotations

import math
import re
from collections.abc import Mapping
from decimal import Decimal
from typing import Any

from backend.economics.kernel import EconomicsError, Money

UNKNOWN = "unknown"
RESEARCH_BASIS = "Research evidence held by the consultant. Manual and fixture evidence is not live proof."
ECONOMICS_BASIS = ("The consultant's own per-unit planning assumptions, not evidence. "
                   "Downside and upside are planning factors. Not a forecast or a quote.")
FEE_BASIS = "Fee proposed by the consultant. Not a quote, contract or invoice."
_AREAS = ("marketplace", "supplier", "consumer_attention")
_SCENARIOS = {"downside": "worst", "base": "base", "upside": "best"}
_RESULTS = {"net_sales_per_unit": "net_sales", "contribution_before_acquisition": "contribution_before_cac",
            "contribution_after_acquisition": "contribution_after_cac", "break_even_roas": "break_even_roas"}
_CODE = re.compile(r"[a-z0-9_.]{1,80}")
_CURRENCY = re.compile(r"[A-Z]{3}")
_MAX_ITEMS, _MAX_TEXT = 10, 240


def _label(mode: object) -> str:
    """Fixture, derived and live stay distinct from evidence a person supplied."""
    text = str(mode or "")
    if text.startswith("fixture"):
        return "fixture"
    if text in {"manual", "manual_import", "sanitized_report"}:
        return "manual"
    return {"live_readonly": "live", "derived": "derived"}.get(text, UNKNOWN)


def _score(value: object) -> str:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 1:
        return UNKNOWN
    return str(value)


def _codes(values: object) -> list[str]:
    return sorted({item for item in values or () if isinstance(item, str) and _CODE.fullmatch(item)})


def _themes(values: object) -> list[str]:
    """Stored wording, unchanged. Over-long entries are left out rather than cut into something else."""
    items = values if isinstance(values, (list, tuple)) else ()
    kept = (item.strip() for item in items if isinstance(item, str))
    return list(dict.fromkeys(item for item in kept if item and len(item) <= _MAX_TEXT and item.isprintable()))[:_MAX_ITEMS]


def _currency(value: object) -> str:
    text = str(value or "").strip().upper()
    return text if _CURRENCY.fullmatch(text) else UNKNOWN


def _price_range(report: Mapping[str, Any], marketplace: Mapping[str, Any] | None) -> dict[str, str] | str:
    """Lowest and highest price in the marketplace evidence, only when those prices name one currency."""
    band = report.get("pricing_and_willingness_to_pay", {}).get("recommended_price_band") or {}
    if band.get("min") is None or band.get("max") is None:
        return UNKNOWN
    rows = (marketplace or {}).get("candidates") or [{}]
    priced = [item for item in rows[0].get("evidence") or () if isinstance(item, Mapping)
              and any(item.get(key) not in (None, "") for key in ("price", "price_band_min", "price_band_max"))]
    currencies = {_currency(item.get("currency")) for item in priced}
    if len(currencies) != 1 or UNKNOWN in currencies:
        return UNKNOWN
    return {"minimum": str(band["min"]), "maximum": str(band["max"]), "currency": currencies.pop()}


def _stated(value: object) -> object:
    return value.get("amount") if isinstance(value, Mapping) else value


def _unit_economics(view: Mapping[str, Any], stated: Mapping[str, Any]) -> dict[str, Any]:
    """Results only when every cost is known. Single cost amounts are never listed."""
    price = stated.get("price")
    assumptions = stated.get("assumptions") if isinstance(stated.get("assumptions"), Mapping) else {}
    currency = _currency(stated.get("currency") or (price.get("currency") if isinstance(price, Mapping) else None))
    unknown = set(view.get("missing_inputs") or ())
    inclusive = isinstance(price, Mapping) and price.get("tax_inclusion_state") == "inclusive"
    for rate in ("duty_rate", *(() if inclusive else ("tax_rate",))):
        if _stated(assumptions.get(rate)) is None:
            unknown.add(rate)
    if currency == UNKNOWN:
        unknown.add("currency")
    scenarios = view.get("scenarios") if isinstance(view.get("scenarios"), Mapping) else {}
    results: dict[str, dict[str, str]] = {}
    complete = not unknown
    for name, source in _SCENARIOS.items():
        found = scenarios.get(source) if isinstance(scenarios.get(source), Mapping) else {}
        results[name] = {}
        for label, field in _RESULTS.items():
            value = _stated(found.get(field))
            results[name][label] = str(value) if complete and value is not None else UNKNOWN
    complete = complete and all(item["contribution_after_acquisition"] != UNKNOWN for item in results.values())
    unit_price = _stated(price)
    return {
        "status": "calculated" if complete else "incomplete",
        "basis": ECONOMICS_BASIS,
        "currency": currency,
        "unit_price": UNKNOWN if unit_price is None else str(unit_price),
        "unknown_costs": _codes(unknown),
        "scenarios": results,
    }


def research_findings(report: Mapping[str, Any], *, marketplace: Mapping[str, Any] | None,
                      economics_view: Mapping[str, Any], stated_economics: Mapping[str, Any]) -> dict[str, Any]:
    """The client's research section, built only from server-side evidence and the operator's stated costs.

    ``report`` is the market research report over the same stored evidence, and ``marketplace`` that evidence's
    marketplace pillar. No IDs, digests, source references, supplier names or operator summaries are copied.
    """
    rows = {row["pillar"]: row for row in report["evidence_matrix"]}
    evidence = [{
        "area": area,
        "evidence_label": _label(rows[area].get("evidence_mode")),
        "status": str(rows[area]["status"]),
        "observed_on": str(rows[area].get("observed_at") or UNKNOWN)[:10],
    } for area in _AREAS]
    market = report["competitor_and_substitute_evidence"]
    consumer = report["demand_and_customer_evidence"]
    scores = {
        "marketplace_opportunity": _score(market.get("overall_marketplace_opportunity")),
        "supplier_feasibility": _score(report["supplier_feasibility"].get("overall_supplier_feasibility")),
        "consumer_attention": _score(consumer.get("overall_consumer_attention")),
    }
    # A combined view over a missing score would rest on a zero nobody measured.
    scored = UNKNOWN not in scores.values()
    summary = report["executive_summary"]
    # A stored "reject_*" label becomes the recommendation verbatim, so only a plain code passes.
    recommendation = str(summary.get("overall_recommendation"))
    scored = scored and bool(_CODE.fullmatch(recommendation))
    voice = consumer.get("voice_of_customer") if isinstance(consumer.get("voice_of_customer"), Mapping) else {}
    return {
        "basis": RESEARCH_BASIS,
        "evidence": evidence,
        "assessment": {
            "recommendation": recommendation if scored else UNKNOWN,
            "combined_score": _score(summary["combined_opportunity_score"]) if scored else UNKNOWN,
            "evidence_grade": str(summary["confidence_grade"]) if scored else UNKNOWN,
            **scores,
            "market_saturation": _score(market.get("saturation_score")),
        },
        "risks": _codes(report.get("risks")),
        "conflicting_fields": _codes(item.get("field") for item in report.get("conflict_findings") or ()),
        "customer_pain_points": _themes(voice.get("pain_points")),
        "customer_objections": _themes(voice.get("objections")),
        "marketplace_price_range": _price_range(report, marketplace),
        "unit_economics": _unit_economics(economics_view, stated_economics),
    }


def proposed_fee(request: Mapping[str, Any]) -> dict[str, str]:
    """The fee the operator stated, with its currency. A catalog planning band is never shown as a price."""
    economics = request.get("economics") if isinstance(request.get("economics"), Mapping) else {}
    value = economics.get("package_price", economics.get("service_fee"))
    stated_currency = value.get("currency") if isinstance(value, Mapping) else None
    currency = _currency(stated_currency or request.get("pricing_currency"))
    amount = _stated(value)
    if amount is None or isinstance(amount, bool) or currency == UNKNOWN:
        return {"status": UNKNOWN}
    try:
        money = Money(amount, currency)
    except EconomicsError:
        return {"status": UNKNOWN}
    if money.amount < Decimal(0):
        return {"status": UNKNOWN}
    return {"status": "stated", "amount": str(money.amount), "currency": money.currency, "basis": FEE_BASIS}


__all__ = ["UNKNOWN", "proposed_fee", "research_findings"]

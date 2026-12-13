"""Fixture outputs for the approved money-logic fixes.

Covers FIN-001, FIN-002, FIN-003, FIN-005 and FIN-008 to FIN-011. FIN-004 and
FIN-006 are held and are not changed here.

Run from the repository root and write the output to a file outside the tree:

    python3 -I -B docs/ai/agent_org/pilots/money-fixes-2026-12-13.fixture.py > OUT.json

Read-only: it writes nothing itself. It calls only public functions, so the
same script produces the "before" figures on the unchanged code and the
"after" figures on the fixed code. Every output field is kept (nothing is
selected), so a plain diff of the two files shows every number that moved.
"""
from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO))

from backend.economics import (  # noqa: E402
    EvidenceRef,
    MarketLane,
    Money,
    UnitEconomicsAssumptions,
    calculate_unit_economics,
)
from backend.validation.margin_calculator import (  # noqa: E402
    calculate_ltv_adjusted_margin,
    calculate_margin,
    calculate_margin_geo,
    geo_margin_adjusted_roas,
)
from services.unit_economics.break_even import break_even_cac, required_roas  # noqa: E402

MARGIN_CASES = {
    # M1 is the case the FIN-001 knock-on is read from; M2 has a non-zero return rate.
    "M1": dict(supplier_cost=10, retail_price=40, shipping_cost=5, monthly_ad_spend=500, expected_monthly_revenue=5000),
    "M2": dict(supplier_cost=20, retail_price=60, shipping_cost=8, monthly_ad_spend=0, expected_monthly_revenue=3000, return_rate=0.05),
    "M3": dict(supplier_cost=12, retail_price=30, shipping_cost=4, monthly_ad_spend=200, expected_monthly_revenue=4000, return_rate=0.0),
}
BREAK_EVEN_CASES = {
    "B1": dict(supplier_cost=10, retail_price=40, shipping_cost=5, expected_monthly_revenue=5000),
    "B2": dict(supplier_cost=20, retail_price=60, shipping_cost=8, expected_monthly_revenue=3000, return_rate=0.05),
}
GEO_CASES = {
    "G1": dict(supplier_cost=10, retail_price=40, shipping_cost=5, geo="US", payment_method="card"),
    "G2": dict(supplier_cost=15, retail_price=120, shipping_cost=9, return_rate=0.10, geo="UK", payment_method="cod"),
    "G3": dict(supplier_cost=40, retail_price=900, shipping_cost=20, return_rate=0.12, geo="AU", payment_method="cod"),
}


def plain(value):
    """Convert results to JSON-safe values without dropping any field."""
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, dict):
        return {str(key): plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(item) for item in value]
    if hasattr(value, "to_dict"):
        return plain(value.to_dict())
    return value


def margin_figures() -> dict:
    return {name: plain(calculate_margin(**kwargs)) for name, kwargs in MARGIN_CASES.items()}


def break_even_figures() -> dict:
    out = {}
    for name, kwargs in BREAK_EVEN_CASES.items():
        out[name] = {
            "break_even_cac": plain(break_even_cac(**kwargs)),
            "required_roas": plain(required_roas(**kwargs)),
        }
    # Invariant: break-even CAC equals net margin at zero acquisition spend.
    b1 = BREAK_EVEN_CASES["B1"]
    zero_spend = calculate_margin(
        supplier_cost=b1["supplier_cost"],
        retail_price=b1["retail_price"],
        shipping_cost=b1["shipping_cost"],
        monthly_ad_spend=0.0,
        expected_monthly_revenue=b1["expected_monthly_revenue"],
    )
    out["invariant_B1"] = {
        "break_even_cac": out["B1"]["break_even_cac"],
        "calculate_margin_net_at_zero_spend": plain(zero_spend["net_margin"]),
    }
    return out


def geo_figures() -> dict:
    return {name: plain(calculate_margin_geo(**kwargs)) for name, kwargs in GEO_CASES.items()}


def ratio_figures() -> dict:
    # FIN-003 moves this function without changing its numbers; these values must match before and after.
    return {
        "geo_margin_adjusted_roas(3.0, 20.0)": plain(geo_margin_adjusted_roas(3.0, 20.0)),
        "geo_margin_adjusted_roas(3.0, 20.0, 30.0)": plain(geo_margin_adjusted_roas(3.0, 20.0, 30.0)),
    }


def ltv_held_figures() -> dict:
    # FIN-004 is held and not changed. This records only the knock-on from calculate_margin (FIN-001).
    return plain(calculate_ltv_adjusted_margin(**MARGIN_CASES["M1"]))


def _ref(state: str, evidence_id: str) -> EvidenceRef:
    return EvidenceRef(
        evidence_id=evidence_id,
        source_type="fixture_source",
        source_url="fixture://pricing",
        document_ref="fixture-doc",
        captured_at="2026-12-13T00:00:00Z",
        valid_until="2027-12-13T00:00:00Z",
        extraction_method="manual",
        evidence_state=state,
        snapshot_hash="fixture-hash",
    )


def kernel_figures() -> dict:
    out = {}
    ref = _ref("verified", "ref-verified")
    fx = dict(exchange_rate=Decimal("0.9"), exchange_rate_timestamp="2026-12-13T00:00:00Z", uncertainty=Decimal("0.01"))

    # FIN-008: a conversion from a fixture or assumed rate must not keep "verified".
    base = Money("100", "USD", evidence_state="verified")
    out["K1_convert_fixture_source"] = plain(base.convert("EUR", source="fixture", **fx))
    out["K1_convert_explicit_control"] = plain(base.convert("EUR", source="explicit", **fx))

    # FIN-010: arithmetic must not report the left operand's evidence when the other operand is weaker.
    verified = Money("100", "USD", evidence_state="verified")
    fixture = Money("30", "USD", evidence_state="fixture")
    out["K2_verified_plus_fixture"] = plain(verified + fixture)
    out["K2_verified_minus_fixture"] = plain(verified - fixture)
    out["K2_fixture_minus_verified"] = plain(fixture - verified)
    out["K2_verified_minus_verified_control"] = plain(verified - Money("30", "USD", evidence_state="verified"))

    # FIN-009: a Money input with a weaker state must weaken the result, even when every EvidenceRef is verified.
    price = Money("100", "USD", evidence_state="verified", evidence_ref=ref)
    cost_fixture = Money("40", "USD", evidence_state="fixture")
    cac_verified = Money("10", "USD", evidence_state="verified", evidence_ref=ref)
    out["K3_fixture_cost_verified_refs"] = plain(
        calculate_unit_economics(
            price,
            cost_fixture,
            assumptions=UnitEconomicsAssumptions(payment_fee_rate=Decimal("0.03"), cac=cac_verified, evidence_refs=(ref,)),
        )
    )
    # Control: all inputs verified; many inputs are missing (listed, not weakening).
    price_v = Money("100", "USD", evidence_state="verified", evidence_ref=ref)
    cost_v = Money("40", "USD", evidence_state="verified", evidence_ref=ref)
    out["K3_control_all_verified"] = plain(
        calculate_unit_economics(
            price_v,
            cost_v,
            assumptions=UnitEconomicsAssumptions(payment_fee_rate=Decimal("0.03"), evidence_refs=(ref,)),
        )
    )

    # FIN-011: a lane with no tax rate must report tax_rate as missing. The tax amount stays zero.
    lane = MarketLane(
        lane_id="MX-1",
        origin="CN",
        ship_from="CN",
        warehouse="WH-MX",
        destination_country="MX",
        currency="MXN",
    )
    lane_result = calculate_unit_economics(
        Money("1000", "MXN", tax_inclusion_state="exclusive", evidence_state="verified", evidence_ref=ref),
        Money("400", "MXN", evidence_state="verified", evidence_ref=ref),
        lane=lane,
        assumptions=UnitEconomicsAssumptions(payment_fee_rate=Decimal("0.03"), evidence_refs=(ref,)),
    )
    out["K4_lane_without_tax_rate"] = plain(lane_result)
    out["K4_lane_tax_rate_value"] = plain(lane.tax_rate)
    # Observation only (not in the approved list): duty_rate has the same zero default.
    out["K4_lane_duty_rate_value"] = plain(lane.duty_rate)
    return out


def build() -> dict:
    return {
        "margin": margin_figures(),
        "break_even": break_even_figures(),
        "geo": geo_figures(),
        "ratio": ratio_figures(),
        "ltv_held": ltv_held_figures(),
        "kernel": kernel_figures(),
    }


if __name__ == "__main__":
    json.dump(build(), sys.stdout, indent=2, sort_keys=True, default=str)
    sys.stdout.write("\n")

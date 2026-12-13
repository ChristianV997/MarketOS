"""tests/test_money_fixes_2026_12_13.py - pinned after-fix figures for the approved money findings.

Each pinned value is the after figure from docs/ai/agent_org/pilots/money-fixes-2026-12-13.fixture.py; the
before figure is in the comment. FIN-004 is held: its figure moves only through the FIN-001 knock-on.
"""

import pytest

from backend.economics.margin_ratios import geo_margin_adjusted_roas
from backend.validation.margin_calculator import calculate_ltv_adjusted_margin, calculate_margin, calculate_margin_geo
from services.unit_economics.break_even import break_even_cac, required_roas

M1 = dict(supplier_cost=10, retail_price=40, shipping_cost=5, monthly_ad_spend=500, expected_monthly_revenue=5000)
M2 = dict(supplier_cost=20, retail_price=60, shipping_cost=8, monthly_ad_spend=0, expected_monthly_revenue=3000, return_rate=0.05)
M3 = dict(supplier_cost=12, retail_price=30, shipping_cost=4, monthly_ad_spend=200, expected_monthly_revenue=4000, return_rate=0.0)
B1 = dict(supplier_cost=10, retail_price=40, shipping_cost=5, expected_monthly_revenue=5000)
B2 = dict(supplier_cost=20, retail_price=60, shipping_cost=8, expected_monthly_revenue=3000, return_rate=0.05)
G1 = dict(supplier_cost=10, retail_price=40, shipping_cost=5, geo="US", payment_method="card")
G2 = dict(supplier_cost=15, retail_price=120, shipping_cost=9, return_rate=0.10, geo="UK", payment_method="cod")
G3 = dict(supplier_cost=40, retail_price=900, shipping_cost=20, return_rate=0.12, geo="AU", payment_method="cod")


def test_margin_return_loss_is_on_retail_price_fin001():
    # before: M1 return_loss 3.0, net 16.31; M2 return_loss 1.6, net 27.78
    m1 = calculate_margin(**M1)
    assert m1["return_loss"] == pytest.approx(4.8)
    assert m1["net_margin"] == pytest.approx(14.51)
    m2 = calculate_margin(**M2)
    assert m2["return_loss"] == pytest.approx(3.0)
    assert m2["net_margin"] == pytest.approx(26.38)


def test_zero_return_rate_leaves_the_margin_unchanged_fin001():
    # before and after: M3 return_loss 0.0, net 11.11
    m3 = calculate_margin(**M3)
    assert m3["return_loss"] == pytest.approx(0.0)
    assert m3["net_margin"] == pytest.approx(11.11)


def test_break_even_cac_uses_the_kernel_return_fin005():
    # before: B1 20.31 and 1.9695; B2 27.78 and 2.1598
    assert break_even_cac(**B1) == pytest.approx(18.51)
    assert required_roas(**B1) == pytest.approx(2.161)
    assert break_even_cac(**B2) == pytest.approx(26.38)
    assert required_roas(**B2) == pytest.approx(2.2745)


def test_break_even_cac_equals_net_margin_at_zero_spend_fin005():
    zero_spend = calculate_margin(
        supplier_cost=10, retail_price=40, shipping_cost=5, monthly_ad_spend=0.0, expected_monthly_revenue=5000,
    )
    assert zero_spend["net_margin"] == pytest.approx(break_even_cac(**B1))


def test_geo_return_loss_carries_refusal_and_payment_handling_fin001_fin002():
    # before: G1 return_loss 3.0, net 15.31; G2 return_loss 9.15, net 51.47, payment_fee 3.78;
    #         G3 return_loss 98.4, net 476.98, payment_fee 26.4
    g1 = calculate_margin_geo(**G1)
    assert g1["return_loss"] == pytest.approx(5.8)
    assert g1["net_margin"] == pytest.approx(13.51)
    g2 = calculate_margin_geo(**G2)
    assert g2["return_loss"] == pytest.approx(24.0)
    assert g2["net_margin"] == pytest.approx(48.62)
    assert g2["payment_fee"] == pytest.approx(6.18)
    g3 = calculate_margin_geo(**G3)
    assert g3["return_loss"] == pytest.approx(198.0)
    assert g3["net_margin"] == pytest.approx(467.38)
    assert g3["payment_fee"] == pytest.approx(44.4)


def test_geo_margin_ratio_values_are_unchanged_fin003():
    assert geo_margin_adjusted_roas(3.0, 20.0) == pytest.approx(4.0)
    assert geo_margin_adjusted_roas(3.0, 20.0, 30.0) == pytest.approx(2.0)


def test_ltv_margin_moves_only_through_the_fin001_knock_on_fin004_held():
    # before: net 16.54, return_loss 3.0; after: net 14.74, return_loss 4.8
    ltv = calculate_ltv_adjusted_margin(**M1)
    assert ltv["return_loss"] == pytest.approx(4.8)
    assert ltv["net_margin"] == pytest.approx(14.74)

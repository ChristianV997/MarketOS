"""Tests for services.digital_products.validation.validate_digital_product."""
import pytest

from services.digital_products.offer import create_digital_offer
from services.digital_products.validation import validate_digital_product


class TestValidateDigitalProduct:
    def test_zero_price_is_unsafe(self):
        offer = create_digital_offer("Free thing", price=0.0)
        result = validate_digital_product(offer)
        assert result.verdict == "unsafe"

    def test_low_target_buyers_and_warm_audience_is_strong(self):
        offer = create_digital_offer("Thing", price=99.0)
        result = validate_digital_product(offer, target_buyers=5, has_existing_audience=True)
        assert result.verdict == "strong"

    def test_high_target_buyers_cold_traffic_is_fragile_or_unsafe(self):
        offer = create_digital_offer("Thing", price=99.0)
        result = validate_digital_product(offer, target_buyers=500, has_existing_audience=False)
        assert result.verdict in ("fragile", "unsafe")

    def test_required_traffic_matches_formula(self):
        offer = create_digital_offer("Thing", price=99.0)
        result = validate_digital_product(offer, target_buyers=15, assumed_conversion_rate_pct=1.5)
        assert result.required_traffic_estimate == 1000  # ceil(15 / 0.015)

    def test_custom_conversion_rate_overrides_default(self):
        offer = create_digital_offer("Thing", price=99.0)
        result = validate_digital_product(offer, target_buyers=10, assumed_conversion_rate_pct=10.0)
        assert result.required_conversion_rate_pct == 10.0
        assert result.required_traffic_estimate == 100

    def test_never_raises_with_negative_target_buyers(self):
        offer = create_digital_offer("Thing", price=99.0)
        result = validate_digital_product(offer, target_buyers=-5)
        assert result.verdict == "unsafe"




@pytest.mark.parametrize("rate", [0, -1, 101, float("nan"), float("inf"), -float("inf"), True, "5"])
def test_invalid_rate_is_unsafe_and_estimate_is_unavailable(rate):
    offer = create_digital_offer("Thing", price=99.0)
    result = validate_digital_product(offer, target_buyers=10, assumed_conversion_rate_pct=rate)
    assert result.verdict == "unsafe"
    assert result.required_traffic_estimate is None
    assert result.required_conversion_rate_pct is None
    assert result.traffic_estimate_status == "unavailable"
    assert result.conversion_rate_basis == "unavailable"


@pytest.mark.parametrize("rate, expected", [(100, 10), (1.5, 667), (5, 200)])
def test_valid_rate_is_an_assumption_and_ceil_is_exact(rate, expected):
    offer = create_digital_offer("Thing", price=99.0)
    result = validate_digital_product(offer, target_buyers=10, assumed_conversion_rate_pct=rate)
    assert result.required_traffic_estimate == expected
    assert result.required_conversion_rate_pct == rate
    assert result.conversion_rate_basis == "caller_assumption"
    assert result.traffic_estimate_status == "scenario"
    assert "not measured demand" in result.reasoning


def test_default_scenarios_and_tiny_positive_rate_do_not_raise():
    offer = create_digital_offer("Thing", price=99.0)
    cold = validate_digital_product(offer)
    warm = validate_digital_product(offer, has_existing_audience=True)
    tiny = validate_digital_product(offer, assumed_conversion_rate_pct=1e-320)
    assert (cold.required_traffic_estimate, cold.conversion_rate_basis) == (667, "default_cold_assumption")
    assert (warm.required_traffic_estimate, warm.conversion_rate_basis) == (200, "default_warm_assumption")
    assert tiny.required_traffic_estimate > 10000
    assert tiny.verdict == "unsafe"


@pytest.mark.parametrize("target", [0, -1, 1.5, True, float("inf")])
def test_invalid_buyer_target_is_unsafe_and_traffic_unknown(target):
    offer = create_digital_offer("Thing", price=99.0)
    result = validate_digital_product(offer, target_buyers=target)
    assert result.verdict == "unsafe"
    assert result.required_traffic_estimate is None

import json
from decimal import Decimal, localcontext

import pytest

from backend.economics.kernel import Money
from services.market_research_evidence import (
    MISSING,
    InvalidBindingError,
    build_evidence_integrity_report,
    build_observation_identity,
    build_source_identity,
    compare_field_observations,
    detect_field_conflicts,
)
from services.market_research_evidence.schemas import EvidenceProvenance, FieldObservation, json_evidence_value
from services.market_research_evidence.conflict import comparison_has_issue


def _provenance(source_ref: str, *, freshness_status: str = "supplied", field: str = "shipping_cost") -> EvidenceProvenance:
    return EvidenceProvenance(
        pillar="supplier",
        source=build_source_identity("supplier", source_ref),
        observation=build_observation_identity("cand-1", "ws-1", field),
        evidence_mode="manual",
        observed_at="2026-09-01",
        freshness_status=freshness_status,
        capture_method="offline_report",
    )


def _observation(
    value,
    source_ref: str,
    *,
    currency: str | None = "USD",
    unit: str | None = "shipment",
    field: str = "shipping_cost",
    freshness_status: str = "supplied",
) -> FieldObservation:
    return FieldObservation(
        field,
        value,
        _provenance(source_ref, freshness_status=freshness_status, field=field),
        currency=currency,
        unit=unit,
    )


def _status(*observations: FieldObservation):
    results = compare_field_observations("cand-1", tuple(observations))
    assert len(results) == 1
    return results[0]


def test_same_currency_values_are_comparable_without_float_rounding():
    result = _status(
        _observation("10.000000000", "supplier-a"),
        _observation("10.0000000004", "supplier-b"),
    )

    assert result.status == "comparable"
    assert result.delta == Decimal("0.0000000004")
    assert result.currency == "USD"
    assert result.unit == "shipment"


def test_same_currency_difference_is_an_explicit_conflict():
    result = _status(_observation("10", "supplier-a"), _observation("12", "supplier-b"))

    assert result.status == "conflict"
    assert result.delta == Decimal("2")


def test_three_source_span_uses_max_minus_min_not_first_two_sorted():
    """Regression: Money delta must span every accepted observation."""
    result = _status(
        _observation("15", "supplier-m"),
        _observation("10", "supplier-a"),
        _observation("20", "supplier-z"),
    )

    assert result.status == "conflict"
    assert result.delta == Decimal("10")


def test_cross_currency_values_are_not_compared_or_silently_converted():
    result = _status(
        _observation("10", "supplier-a", currency="USD"),
        _observation("10", "supplier-b", currency="MXN"),
    )

    assert result.status == "currency-mismatch"
    assert result.delta is None
    assert result.currency is None
    assert "no implicit fx conversion" in result.note.lower()


@pytest.mark.parametrize("currency", [None, "", "NOT-A-CURRENCY"])
def test_missing_or_invalid_currency_is_not_filled_by_a_default(currency):
    result = _status(
        _observation("10", "supplier-a", currency=currency),
        _observation("12", "supplier-b", currency=currency),
    )

    assert result.status == "currency-missing"
    assert result.delta is None


def test_non_finite_amount_is_insufficient_evidence_not_a_currency_result():
    result = _status(
        _observation("NaN", "supplier-a"),
        _observation("12", "supplier-b"),
    )

    assert result.status == "insufficient-evidence"
    assert result.delta is None


def test_unit_mismatch_is_not_a_numeric_conflict():
    result = _status(
        _observation("10", "supplier-a", unit="item"),
        _observation("10", "supplier-b", unit="shipment"),
    )

    assert result.status == "unit-mismatch"
    assert result.delta is None


def test_missing_and_explicit_zero_remain_distinct():
    result = _status(
        _observation(MISSING, "supplier-a"),
        _observation("0", "supplier-b"),
    )

    assert result.status == "insufficient-evidence"
    assert result.delta is None
    assert result.observations[0]["value"] == MISSING
    assert result.observations[1]["value"] == "0"


def test_stale_evidence_cannot_produce_a_comparable_or_conflict_result():
    result = _status(
        _observation("10", "supplier-a", freshness_status="stale"),
        _observation("12", "supplier-b"),
    )

    assert result.status == "insufficient-evidence"
    assert result.delta is None


def test_duplicate_source_observations_are_not_treated_as_independent_evidence():
    result = _status(
        _observation("10", "supplier-a"),
        _observation("12", "supplier-a"),
    )

    assert result.status == "insufficient-evidence"
    assert result.delta is None


def test_typed_money_uses_the_canonical_money_contract():
    result = _status(
        FieldObservation(
            "shipping_cost",
            Money("10.00", "USD", source="manual", provenance="supplier-a", evidence_state="observed"),
            _provenance("supplier-a"),
            unit="shipment",
        ),
        FieldObservation(
            "shipping_cost",
            Money("12.00", "USD", source="manual", provenance="supplier-b", evidence_state="observed"),
            _provenance("supplier-b"),
            unit="shipment",
        ),
    )

    assert result.status == "conflict"
    assert result.delta == Decimal("2.00")


def test_stale_typed_money_is_not_rehabilitated_by_fresh_provenance():
    stale = Money("10.00", "USD", source="manual", provenance="supplier-a", evidence_state="stale")
    result = _status(
        FieldObservation("shipping_cost", stale, _provenance("supplier-a"), unit="shipment"),
        _observation("12", "supplier-b"),
    )

    assert result.status == "insufficient-evidence"
    assert result.delta is None


def test_stale_typed_money_fails_closed_even_when_other_values_remain():
    """Stale Money must not be dropped so remaining values can still reconcile."""
    stale = Money("10.00", "USD", source="manual", provenance="supplier-a", evidence_state="stale")
    result = _status(
        FieldObservation("shipping_cost", stale, _provenance("supplier-a"), unit="shipment"),
        _observation("12", "supplier-b"),
        _observation("12", "supplier-c"),
    )

    assert result.status == "insufficient-evidence"
    assert result.delta is None


def test_unknown_unit_is_insufficient_evidence_not_comparable():
    result = _status(
        _observation("10", "supplier-a", unit="unknown"),
        _observation("10", "supplier-b", unit="unknown"),
    )

    assert result.status == "insufficient-evidence"
    assert result.delta is None


@pytest.mark.parametrize("unit", [None, "", "unknown"])
@pytest.mark.parametrize("second_price", ["10", "12"])
def test_unresolved_money_comparison_blocks_without_inventing_a_unit(unit, second_price):
    result = _status(
        _observation("10", "supplier-a", unit=unit, field="price"),
        _observation(second_price, "supplier-b", unit=unit, field="price"),
    )

    assert result.status == "insufficient-evidence"
    assert result.delta is None
    assert result.unit is None
    assert comparison_has_issue(result)


def test_single_supplied_value_is_not_a_conflict():
    result = _status(_observation(MISSING, "supplier-a"), _observation("0", "supplier-b"))

    assert result.status == "insufficient-evidence"
    assert not comparison_has_issue(result)


@pytest.mark.parametrize("state", ["stale", "rejected", "unknown", "missing"])
def test_serialized_money_cannot_bypass_evidence_state(state):
    value = Money("10", "USD", evidence_state=state).to_dict()
    result = _status(_observation(value, "a"), _observation("12", "b"))
    assert result.status == "insufficient-evidence"
    assert result.delta is None
    assert comparison_has_issue(result)


def test_serialized_money_matches_typed_money_and_requires_state():
    money = Money("10", "USD", evidence_state="observed")
    other = _observation("12", "b")
    typed = _status(_observation(money, "a"), other)
    serialized = _status(_observation(money.to_dict(), "a"), other)
    assert (serialized.status, serialized.delta, serialized.currency, serialized.unit) == (
        typed.status, typed.delta, typed.currency, typed.unit
    )
    incomplete = money.to_dict()
    del incomplete["evidence_state"]
    assert _status(_observation(incomplete, "a"), other).status == "insufficient-evidence"


def test_serialized_money_rejects_malformed_or_stale_evidence_reference():
    value = Money("10", "USD", evidence_state="observed").to_dict()
    value["evidence_ref"] = {"evidence_id": "ref", "evidence_state": "stale"}
    assert _status(_observation(value, "a"), _observation("12", "b")).status == "insufficient-evidence"
    value["evidence_ref"] = []
    assert _status(_observation(value, "a"), _observation("12", "b")).status == "insufficient-evidence"


@pytest.mark.parametrize(
    "value,currency,unit,status",
    [
        ({"amount": "10", "currency": "MXN"}, "USD", "shipment", "currency-mismatch"),
        ({"amount": "10", "currency": "USD", "currency_code": "MXN"}, "USD", "shipment", "currency-mismatch"),
        ({"amount": "10", "currency": "USD", "unit": "item"}, "USD", "shipment", "unit-mismatch"),
        ({"amount": "10", "unit": "shipment", "quantity_unit": "item"}, "USD", "shipment", "unit-mismatch"),
    ],
)
def test_nested_metadata_cannot_be_overridden(value, currency, unit, status):
    result = _status(_observation(value, "a", currency=currency, unit=unit), _observation("12", "b"))
    assert result.status == status
    assert result.delta is None


@pytest.mark.parametrize(
    "value,status",
    [
        ({"amount": "10", "currency": "USD", "price_currency": "MXN"}, "currency-mismatch"),
        ({"amount": "10", "currency_code": "USD", "price_currency": "MXN"}, "currency-mismatch"),
        ({"amount": "10", "unit": "item", "price_unit": "shipment"}, "unit-mismatch"),
        ({"amount": "10", "quantity_unit": "item", "price_unit": "shipment"}, "unit-mismatch"),
        ({"amount": "10", "price_currency": [], "unit": "item"}, "currency-missing"),
        ({"amount": "10", "price_unit": [], "currency": "USD"}, "insufficient-evidence"),
    ],
)
def test_nested_field_specific_aliases_cannot_hide_conflicts(value, status):
    result = _status(_observation(value, "a", field="benchmark.price", unit="item"),
                     _observation("12", "b", field="benchmark.price", unit="item"))
    assert result.status == status
    assert result.delta is None


def test_matching_nested_field_specific_aliases_are_accepted():
    value = {"amount": "10", "currency": "usd", "price_currency": " USD ",
             "unit": "item", "price_unit": " item ", "evidence_state": "observed"}
    result = _status(_observation(value, "a", field="benchmark.price", unit="item"),
                     _observation("12", "b", field="benchmark.price", unit="item"))
    assert (result.status, result.currency, result.unit) == ("conflict", "USD", "item")


@pytest.mark.parametrize("second_currency,status", [("MXN", "currency-mismatch"), (None, "currency-missing"), ("usd", "conflict")])
def test_scalar_explicit_currency_is_not_ignored_for_nonstandard_fields(second_currency, status):
    result = _status(_observation("10", "a", field="landed_total", currency="USD"),
                     _observation("12", "b", field="landed_total", currency=second_currency))
    assert result.status == status
    assert (result.delta is None) == (status != "conflict")


def test_nested_field_specific_currency_without_generic_is_recognized():
    value = {"amount": "10", "landed_total_currency": "USD", "landed_total_unit": "item"}
    result = _status(_observation(value, "a", field="landed_total", currency=None, unit=None),
                     _observation("12", "b", field="landed_total", currency="USD", unit="item"))
    assert (result.status, result.currency, result.unit) == ("conflict", "USD", "item")


@pytest.mark.parametrize("unit", [[], {}, 7, False, "  ", "UNKNOWN"])
def test_malformed_units_fail_closed_without_crashing(unit):
    result = _status(_observation("10", "a", unit=unit), _observation("12", "b", unit=unit))
    assert result.status == "insufficient-evidence"
    assert result.delta is None


def test_unit_price_requires_currency_and_unit():
    result = _status(
        _observation("10", "a", field="unit_price", currency=None, unit=None),
        _observation("12", "b", field="unit_price", currency=None, unit=None),
    )
    assert result.status == "currency-missing"
    assert result.delta is None


@pytest.mark.parametrize("field", ["price", "score"])
def test_comparison_is_exact_under_low_ambient_decimal_precision(field):
    with localcontext() as context:
        context.prec = 3
        result = _status(
            _observation("123456789.000000001", "a", field=field),
            _observation("123456789.000000003", "b", field=field),
        )
    assert result.status == "conflict"
    assert result.delta == Decimal("0.000000002")


@pytest.mark.parametrize("field", ["price", "score"])
def test_exact_difference_at_opposite_exponent_bounds(field):
    with localcontext() as context:
        context.prec = 2
        context.Emax = 3
        result = _status(_observation("1e64", "a", field=field), _observation("1e-64", "b", field=field))
    assert result.status == "conflict"
    assert result.delta == Decimal("9" * 128 + "e-64")


@pytest.mark.parametrize("amount", ["1e999999", "1e-999999", "9" * 200])
def test_out_of_bounds_decimal_inputs_fail_closed(amount):
    result = _status(_observation(amount, "a"), _observation("12", "b"))
    assert result.status == "insufficient-evidence"
    assert result.delta is None


def test_oversized_integer_cannot_break_json_projection():
    huge = 10 ** 5000
    result = _status(_observation(huge, "a"), _observation("12", "b"))
    assert result.status == "insufficient-evidence"
    json.dumps(result.to_dict())


def test_duplicate_source_order_is_stable_for_long_values():
    first = _observation({"padding": "x" * 300, "amount": "10", "currency": "USD"}, "a")
    second = _observation({"padding": "x" * 300, "amount": "12", "currency": "USD"}, "a")
    assert _status(first, second).to_dict() == _status(second, first).to_dict()


@pytest.mark.parametrize("tolerance", ["NaN", "sNaN", "Infinity", "-1", "1e999999", "9" * 200])
def test_invalid_or_unbounded_tolerance_is_rejected(tolerance):
    with pytest.raises(ValueError, match="invalid comparison tolerance"):
        compare_field_observations("cand-1", (), tolerance=tolerance)


def test_conflicting_typed_money_metadata_fails_closed():
    value = Money("10.00", "USD", source="manual", provenance="supplier-a", evidence_state="observed")
    result = _status(
        FieldObservation("shipping_cost", value, _provenance("supplier-a"), currency="MXN", unit="shipment"),
        _observation("12", "supplier-b"),
    )

    assert result.status == "currency-mismatch"
    assert result.delta is None


def test_typed_money_metadata_accepts_canonical_case_normalization():
    value = Money("10.00", "USD", source="manual", provenance="supplier-a", evidence_state="observed")
    result = _status(
        FieldObservation("shipping_cost", value, _provenance("supplier-a"), currency="usd", unit="shipment"),
        _observation("12", "supplier-b"),
    )

    assert result.status == "conflict"
    assert result.currency == "USD"


def test_typed_money_field_observation_is_json_safe():
    value = Money("10.00", "USD", source="manual", provenance="supplier-a", evidence_state="observed")
    observation = FieldObservation("shipping_cost", value, _provenance("supplier-a"), unit="shipment")

    payload = observation.to_dict()
    json.dumps(payload)
    assert payload["value"]["amount"] == "10.00"


def test_report_preserves_currency_state_and_serializes_deterministically():
    supplier = {
        "evidence_mode": "manual",
        "candidates": [
            {
                "candidate_id": "cand-1",
                "observed_at": "2026-09-01",
                "score": {"overall_supplier_feasibility": 0.6},
                "offers": [
                    {"supplier": "supplier-a", "shipping_cost": "10", "currency": "USD", "unit": "shipment"},
                    {"supplier": "supplier-b", "shipping_cost": "12", "currency": "MXN", "unit": "shipment"},
                ],
            }
        ],
    }

    first = build_evidence_integrity_report(candidate_id="cand-1", workspace_id="ws-1", as_of="2026-09-02", supplier_report=supplier)
    second = build_evidence_integrity_report(candidate_id="cand-1", workspace_id="ws-1", as_of="2026-09-02", supplier_report=supplier)
    data = first.to_dict()

    assert first.fingerprint == second.fingerprint
    assert data["comparison_results"]
    shipping = [item for item in data["comparison_results"] if item["field"] == "shipping_cost"]
    assert shipping[0]["status"] == "currency-mismatch"
    assert shipping[0]["delta"] is None
    json.dumps(data)


@pytest.mark.parametrize(
    "outer,inner",
    [
        ({"shipping_cost_currency": "USD", "currency": "MXN"}, {"amount": "10", "currency": "USD"}),
        ({"currency": "USD"}, {"amount": "10", "shipping_cost_currency": "MXN"}),
        ({"shipping_cost_unit": "item", "unit": "shipment"}, {"amount": "10", "unit": "item"}),
        ({"unit": "item"}, {"amount": "10", "shipping_cost_unit": "shipment"}),
    ],
)
def test_report_rejects_outer_and_nested_alias_conflicts(outer, inner):
    supplier = {
        "evidence_mode": "manual",
        "candidates": [{
            "candidate_id": "cand-1", "observed_at": "2026-09-01",
            "offers": [
                {"supplier": "a", "shipping_cost": inner, **outer},
                {"supplier": "b", "shipping_cost": "12", "currency": "USD", "unit": "item"},
            ],
        }],
    }
    data = build_evidence_integrity_report(
        candidate_id="cand-1", workspace_id="ws-1", as_of="2026-09-02", supplier_report=supplier
    ).to_dict()
    result = next(item for item in data["comparison_results"] if item["field"] == "shipping_cost")
    assert result["status"] in {"currency-mismatch", "currency-missing", "unit-mismatch", "insufficient-evidence"}
    assert result["delta"] is None


def test_report_keeps_legacy_conflict_delta_numeric_and_strict_delta_exact():
    supplier = {
        "evidence_mode": "manual",
        "candidates": [
            {
                "candidate_id": "cand-1",
                "observed_at": "2026-09-01",
                "score": {"overall_supplier_feasibility": 0.6},
                "offers": [
                    {"supplier": "supplier-a", "shipping_cost": "10", "currency": "USD", "unit": "shipment"},
                    {"supplier": "supplier-b", "shipping_cost": "12", "currency": "USD", "unit": "shipment"},
                ],
            }
        ],
    }

    data = build_evidence_integrity_report(candidate_id="cand-1", workspace_id="ws-1", as_of="2026-09-02", supplier_report=supplier).to_dict()
    strict = [item for item in data["comparison_results"] if item["field"] == "shipping_cost"][0]
    legacy = [item for item in data["deterministic_conflicts"] if item["field"] == "shipping_cost"][0]

    assert strict["delta"] == "2"
    assert legacy["delta"] == 2.0


def test_minimal_serialized_money_matches_canonical_unknown_state():
    payload = {"amount": "10", "currency": "USD"}
    other = _observation("10", "b")
    typed = _status(_observation(Money.from_dict(payload), "a"), other)
    serialized = _status(_observation(payload, "a"), other)

    assert typed.status == "insufficient-evidence"
    assert (serialized.status, serialized.delta) == (typed.status, typed.delta)
    assert comparison_has_issue(serialized)


@pytest.mark.parametrize(
    "first_metadata,second_metadata",
    [
        ({"currency": "USD"}, {"currency": "MXN"}),
        ({"unit": "item"}, {"unit": "shipment"}),
    ],
)
def test_same_source_value_ties_are_independent_of_metadata_order(first_metadata, second_metadata):
    first = _observation("10", "a", **first_metadata)
    second = _observation("10", "a", **second_metadata)
    assert _status(first, second).to_dict() == _status(second, first).to_dict()


def test_oversized_nested_values_have_stable_rejected_projection():
    first = _observation({"amount": 10 ** 5000, "currency": "USD", "tag": "a"}, "same")
    second = _observation({"amount": 10 ** 5000, "currency": "USD", "tag": "b"}, "same")
    result = _status(first, second)
    assert result.status == "insufficient-evidence"
    assert result.delta is None
    assert result.to_dict() == _status(second, first).to_dict()
    assert all(item["value"] == "invalid-evidence-value" for item in result.observations)
    assert first.to_dict()["value"] == "invalid-evidence-value"


def test_unbounded_or_malformed_values_are_rejected_without_repr():
    class NoRepr:
        def __repr__(self):
            raise AssertionError("untrusted repr must not be called")

    cyclic = []
    cyclic.append(cyclic)
    for value in (
        NoRepr(), cyclic, {"amount": "10", "extra": "x" * 10000}, [0] * 1000,
        Decimal("1" * 5000), float("inf"),
    ):
        result = _status(_observation(value, "a"), _observation("12", "b"))
        assert result.status == "insufficient-evidence"
        assert result.delta is None
        assert result.observations[0]["value"] == "invalid-evidence-value"


def test_projected_mapping_order_is_stable_in_ordinary_json():
    value = {
        "amount": "10", "currency": "USD", "evidence_state": "observed",
        "unit": "shipment", "details": [{"z": 2, "a": 1}],
    }
    reversed_value = dict(reversed(list(value.items())))
    reversed_value["details"] = [{"a": 1, "z": 2}]
    first = _observation(value, "same")
    second = _observation(reversed_value, "same")

    assert json.dumps(_status(first, second).to_dict()) == json.dumps(_status(second, first).to_dict())


def test_typed_money_projection_has_the_same_key_order_as_its_mapping():
    money = Money("10", "USD", source="test", provenance="test", evidence_state="observed")
    typed = json_evidence_value(money)
    mapping = json_evidence_value(dict(reversed(list(money.to_dict().items()))))

    assert json.dumps(typed) == json.dumps(mapping)


def _bound_observation(candidate_id: str, workspace_id: str, source_ref: str, value: str = "10") -> FieldObservation:
    return FieldObservation(
        "shipping_cost",
        value,
        EvidenceProvenance(
            pillar="supplier",
            source=build_source_identity("supplier", source_ref),
            observation=build_observation_identity(candidate_id, workspace_id, "shipping_cost"),
            evidence_mode="manual",
            observed_at="2026-09-01",
            freshness_status="supplied",
            capture_method="offline_report",
        ),
        currency="USD",
        unit="shipment",
    )


@pytest.mark.parametrize(
    "bindings",
    [
        (("cand-1", "ws-1"), ("other", "ws-1")),
        (("other", "ws-1"), ("other", "ws-1")),
        (("cand-1", "ws-1"), ("cand-1", "ws-2")),
    ],
    ids=["mixed-candidate", "wrong-candidate", "mixed-workspace"],
)
def test_mismatched_observation_binding_is_never_comparable(bindings):
    observations = tuple(
        _bound_observation(candidate_id, workspace_id, f"supplier-{index}")
        for index, (candidate_id, workspace_id) in enumerate(bindings)
    )

    with pytest.raises(InvalidBindingError, match="binding mismatch"):
        compare_field_observations("cand-1", observations)
    with pytest.raises(InvalidBindingError, match="binding mismatch"):
        compare_field_observations("cand-1", observations[::-1])


def test_expected_workspace_is_enforced_even_when_observations_agree_with_each_other():
    observations = (
        _bound_observation("cand-1", "ws-2", "supplier-a"),
        _bound_observation("cand-1", "ws-2", "supplier-b"),
    )

    with pytest.raises(InvalidBindingError, match="binding mismatch"):
        compare_field_observations("cand-1", observations, workspace_id="ws-1")
    assert compare_field_observations("cand-1", observations, workspace_id="ws-2")[0].status == "comparable"


def test_mismatched_field_binding_is_never_comparable():
    from dataclasses import replace

    first = _bound_observation("cand-1", "ws-1", "supplier-a")
    second = _bound_observation("cand-1", "ws-1", "supplier-b")
    mismatched = replace(
        second,
        provenance=replace(
            second.provenance,
            observation=build_observation_identity("cand-1", "ws-1", "price"),
        ),
    )
    for observations in ((first, mismatched), (mismatched, first), (mismatched,)):
        with pytest.raises(InvalidBindingError, match="field binding mismatch"):
            compare_field_observations("cand-1", observations, workspace_id="ws-1")


@pytest.mark.parametrize(
    "first,second",
    [("10", "12"), (10.0, 10.000001), ("10", 10.5), (" 10 ", "1_2"), ("0", "0.01"), ("-1", "1"), ("1e3", "1001")],
)
@pytest.mark.parametrize(
    "currencies,units,freshness",
    [
        (("USD", "USD"), ("shipment", "shipment"), "supplied"),
        ((None, None), (None, None), "supplied"),
        (("USD", None), ("shipment", "shipment"), "supplied"),
        (("USD", "EUR"), ("shipment", "shipment"), "supplied"),
        (("USD", "USD"), (None, None), "supplied"),
        (("USD", "USD"), ("shipment", "kg"), "supplied"),
        (("USD", "USD"), ("shipment", "shipment"), "stale"),
    ],
)
def test_every_price_conflict_the_legacy_detector_flags_stays_flagged(first, second, currencies, units, freshness):
    observations = tuple(
        _observation(
            value, f"supplier-{index}", field="price", currency=currencies[index], unit=units[index],
            freshness_status=freshness,
        )
        for index, value in enumerate((first, second))
    )

    assert detect_field_conflicts("cand-1", observations)
    result = _status(*observations)
    assert result.status != "comparable"
    assert comparison_has_issue(result)

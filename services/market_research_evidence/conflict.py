"""services.market_research_evidence.conflict — deterministic, field-level
conflict detection across independently sourced observations.

`evaluation.commerce.opportunity_synthesis`'s `alias_notes` only fires when
two *candidate rows* share an explicit `source_family` tag and the same
`query` text (SYN-ALIAS-NO-COLLAPSE) — it never compares the same
`candidate_id` reported by two different pillars, and it produces zero
notes whenever `source_family` is simply absent, which understates
disagreement rather than proving its absence. This module is a disjoint,
additive check: for one candidate, it diffs the numeric value each pillar
independently reported for the same named field and flags any real
disagreement, whether or not `source_family` was ever tagged. It is a data-
quality audit, not a second ranker or scorer: it never combines, weights,
or resolves the disagreement, only reports it.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from decimal import Context, Decimal, DecimalException, Inexact, localcontext
from typing import Any, Mapping

from backend.economics.kernel import SUPPORTED_CURRENCIES, EconomicsError, Money

from .identity import InvalidBindingError
from .schemas import ConflictFinding, FieldObservation, bounded_evidence_value, json_evidence_value

DEFAULT_TOLERANCE = 1e-9
DEFAULT_DECIMAL_TOLERANCE = Decimal("0.000000001")
COMPARISON_STATES = (
    "comparable",
    "conflict",
    "currency-mismatch",
    "currency-missing",
    "unit-mismatch",
    "insufficient-evidence",
)
_COMPARISON_ISSUES = frozenset({"conflict", "currency-mismatch", "currency-missing", "unit-mismatch"})
# Bound both coefficient size and exponent before arithmetic. The private
# context can then represent the exact difference even at opposite bounds.
MAX_DECIMAL_DIGITS = 64
MAX_DECIMAL_EXPONENT = 64
_EXACT_PRECISION = MAX_DECIMAL_DIGITS + 2 * MAX_DECIMAL_EXPONENT + 2
_UNUSABLE_STATES = frozenset({"missing", "stale", "rejected", "unknown"})
_MONEY_MARKERS = frozenset({
    "evidence_state", "provenance", "source", "tax_inclusion_state",
    "exchange_rate", "exchange_rate_timestamp", "uncertainty", "evidence_ref",
})
_MONEY_FIELD_NAMES = frozenset({
    "amount",
    "cogs",
    "cost",
    "fee",
    "price",
    "revenue",
    "shipping",
    "shipping_cost",
    "tax",
})


@dataclass(frozen=True)
class _ParsedValue:
    amount: Decimal
    currency: str | None
    unit: str | None


def _is_money_field(field: str) -> bool:
    name = field.rsplit(".", 1)[-1].lower()
    return name in _MONEY_FIELD_NAMES or name.endswith(("_cost", "_fee", "_amount", "_price"))


def _currency_aliases(field: str) -> tuple[str, ...]:
    return (f"{field.rsplit('.', 1)[-1]}_currency", "currency", "currency_code")


def _unit_aliases(field: str) -> tuple[str, ...]:
    return (f"{field.rsplit('.', 1)[-1]}_unit", "unit", "quantity_unit")


def _is_missing(value: Any) -> bool:
    return value is None or (
        isinstance(value, str) and (not value or (len(value) <= 7 and value in {"missing", "unknown"}))
    )


def _source_key(item: FieldObservation) -> tuple[str, str, str]:
    source = item.provenance.source
    return source.source_family, source.source_ref, source.fingerprint


def _sort_key(item: FieldObservation) -> tuple[str, ...]:
    source = item.provenance.source
    value_key = json.dumps(json_evidence_value(item.value), sort_keys=True, separators=(",", ":"), allow_nan=False)
    currency, unit, _ = _metadata(item)
    return (
        source.source_family, source.source_ref, source.fingerprint,
        item.provenance.observed_at, value_key, currency or "", unit or "",
        item.provenance.pillar, item.provenance.freshness_status,
    )


def _bounded_decimal(value: Any) -> Decimal | None:
    """Accept finite, bounded scalar decimals without ambient-context rounding."""
    if isinstance(value, bool) or not isinstance(value, (Decimal, str, int, float)):
        return None
    if isinstance(value, str) and len(value) > 160:
        return None
    if isinstance(value, int) and value.bit_length() > 4 * MAX_DECIMAL_DIGITS:
        return None
    try:
        result = value if isinstance(value, Decimal) else Decimal(str(value))
        if not result.is_finite():
            return None
        parts = result.as_tuple()
        if len(parts.digits) > MAX_DECIMAL_DIGITS or abs(parts.exponent) > MAX_DECIMAL_EXPONENT:
            return None
        return result
    except (DecimalException, ValueError, OverflowError):
        return None


def _metadata(item: FieldObservation) -> tuple[str | None, str | None, str | None]:
    """Reconcile every explicit alias; never let outer metadata mask inner data."""
    value = item.value
    currencies = [item.currency] if item.currency is not None else []
    units = [item.unit] if item.unit is not None else []
    if isinstance(value, Money):
        currencies.append(value.currency)
    elif isinstance(value, Mapping):
        currencies.extend(
            value[key] for key in _currency_aliases(item.field)
            if value.get(key) is not None
        )
        units.extend(
            value[key] for key in _unit_aliases(item.field)
            if value.get(key) is not None
        )
    if any(not isinstance(c, str) or len(c) > 128 or c.strip().upper() not in SUPPORTED_CURRENCIES for c in currencies):
        return None, None, "currency-missing"
    normalized_currencies = {c.strip().upper() for c in currencies}
    if len(normalized_currencies) > 1:
        return None, None, "currency-mismatch"
    currency = next(iter(normalized_currencies), None)
    if any(
        not isinstance(u, str) or len(u) > 128 or not u.strip()
        or not u.isprintable() or u.strip().lower() in {"unknown", "missing"}
        for u in units
    ):
        return currency, None, "invalid-unit"
    normalized_units = {u.strip() for u in units}
    if len(normalized_units) > 1:
        return currency, None, "unit-mismatch"
    return currency, next(iter(normalized_units), None), None


def _serialized_money(value: Any) -> bool:
    # The minimal canonical Money.from_dict payload also defaults its state
    # to unknown. Do not reinterpret it as an observed scalar.
    return isinstance(value, Mapping) and (
        any(key in value for key in _MONEY_MARKERS) or ("amount" in value and "currency" in value)
    )


def _parse_value(item: FieldObservation, *, monetary: bool) -> tuple[_ParsedValue | None, str | None]:
    value = item.value
    if _is_missing(value):
        return None, None
    if not bounded_evidence_value(value)[0]:
        return None, "invalid"

    currency, unit, metadata_error = _metadata(item)
    if metadata_error:
        return None, metadata_error
    if isinstance(value, Money):
        if value.evidence_state in _UNUSABLE_STATES or (
            value.evidence_ref is not None and value.evidence_ref.evidence_state in _UNUSABLE_STATES
        ):
            return None, "stale"
        amount = _bounded_decimal(value.amount)
        return (_ParsedValue(amount, value.currency, unit), None) if amount is not None else (None, "invalid")

    if _serialized_money(value):
        if currency is None:
            return None, "currency-missing"
        amount = _bounded_decimal(value.get("amount"))
        if amount is None:
            return None, "invalid"
        # Validate the same contract as a typed Money, including its state
        # and any evidence reference. Missing state defaults to unknown.
        for key in ("exchange_rate", "uncertainty"):
            if value.get(key) not in (None, "unknown") and _bounded_decimal(value[key]) is None:
                return None, "invalid"
        ref = value.get("evidence_ref")
        if ref is not None and (not isinstance(ref, Mapping) or not ref):
            return None, "invalid"
        if isinstance(ref, Mapping) and ref.get("confidence") not in (None, "unknown") and _bounded_decimal(ref["confidence"]) is None:
            return None, "invalid"
        try:
            money = Money.from_dict({**value, "amount": amount, "currency": currency or ""})
        except (EconomicsError, TypeError, ValueError, DecimalException):
            return None, "invalid"
        if money.evidence_state in _UNUSABLE_STATES or (
            money.evidence_ref is not None and money.evidence_ref.evidence_state in _UNUSABLE_STATES
        ):
            return None, "stale"
        return _ParsedValue(money.amount, money.currency, unit), None

    if isinstance(value, Mapping):
        if "amount" not in value:
            return None, "invalid"
        value = value["amount"]

    amount = _bounded_decimal(value)
    if amount is None:
        return None, "invalid"
    if monetary:
        if not isinstance(currency, str) or not currency.strip():
            return None, "currency-missing"
        try:
            money = Money(amount, currency, source="comparison", provenance="comparison", evidence_state="observed")
        except EconomicsError as error:
            return None, "currency-missing" if str(error) == "invalid currency" else "invalid"
        return _ParsedValue(money.amount, money.currency, unit), None

    return _ParsedValue(amount, None, unit), None


def _render_observation(item: FieldObservation) -> dict[str, Any]:
    source = item.provenance.source
    currency, unit, _ = _metadata(item)
    return {
        "pillar": item.provenance.pillar,
        "source_ref": source.source_ref,
        "value": json_evidence_value(item.value),
        "currency": currency,
        "unit": unit,
        "freshness_status": item.provenance.freshness_status,
        "observed_at": item.provenance.observed_at,
    }


def _finding(
    candidate_id: str,
    field: str,
    items: list[FieldObservation],
    *,
    status: str,
    delta: Any = None,
    currency: str | None = None,
    unit: str | None = None,
    note: str,
) -> ConflictFinding:
    # Preserve only metadata explicitly shared by every observation. An
    # unresolved status is still not permission to compute a delta.
    if status not in {"comparable", "conflict"} and items:
        metadata = [_metadata(item) for item in items]
        currencies = [entry[0] for entry in metadata]
        units = [entry[1] for entry in metadata]
        if currency is None and currencies[0] is not None and all(c == currencies[0] for c in currencies):
            currency = currencies[0]
        if unit is None and units[0] is not None and all(u == units[0] for u in units):
            unit = units[0]
    return ConflictFinding(
        candidate_id=candidate_id,
        field=field,
        observations=tuple(_render_observation(item) for item in items),
        delta=delta,
        note=note,
        status=status,
        currency=currency,
        unit=unit,
    )


def _numeric(value: Any) -> float | None:
    if isinstance(value, bool) or value in (None, "missing", "unknown", ""):
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    if parsed != parsed or parsed in (float("inf"), float("-inf")):
        return None
    return parsed


def detect_field_conflicts(
    candidate_id: str,
    observations: tuple[FieldObservation, ...],
    *,
    tolerance: float = DEFAULT_TOLERANCE,
) -> tuple[ConflictFinding, ...]:
    """Groups `observations` by field name and flags any field where two or
    more pillars reported numerically different values for the same
    candidate. Deterministic: iterates fields and observations in stable
    (sorted) order, so identical input always yields identical output."""
    by_field: dict[str, list[FieldObservation]] = {}
    for item in observations:
        by_field.setdefault(item.field, []).append(item)

    findings: list[ConflictFinding] = []
    for field_name in sorted(by_field):
        items = sorted(by_field[field_name], key=lambda item: item.provenance.pillar)
        numeric_items = [(item, _numeric(item.value)) for item in items]
        numeric_items = [(item, value) for item, value in numeric_items if value is not None]
        if len(numeric_items) < 2:
            continue
        values = [value for _, value in numeric_items]
        delta = max(values) - min(values)
        if delta <= tolerance:
            continue
        rendered = tuple(
            {
                "pillar": item.provenance.pillar,
                "source_ref": item.provenance.source.source_ref,
                "value": value,
                "observed_at": item.provenance.observed_at,
            }
            for item, value in numeric_items
        )
        findings.append(
            ConflictFinding(
                candidate_id=candidate_id,
                field=field_name,
                observations=rendered,
                delta=delta,
                note=(
                    f"{len(numeric_items)} independently sourced observations of "
                    f"'{field_name}' for candidate '{candidate_id}' disagree by {delta}; "
                    "reported as an unresolved conflict, not averaged or resolved."
                ),
            )
        )
    return tuple(findings)


def compare_field_observations(
    candidate_id: str,
    observations: tuple[FieldObservation, ...],
    *,
    tolerance: Decimal | int | str | float = DEFAULT_DECIMAL_TOLERANCE,
    workspace_id: str | None = None,
) -> tuple[ConflictFinding, ...]:
    """Compare evidence values without guessing currency, units, or freshness.

    This is the strict successor path for report consumers. Monetary values are
    parsed through the canonical ``Money`` contract and are never subtracted
    unless both currency and unit metadata agree and every observation is
    current. The existing ``detect_field_conflicts`` function remains the
    legacy dimensionless float path for callers that have not migrated.

    Every observation must be bound to its field, ``candidate_id`` and one workspace
    (``workspace_id`` when given, otherwise the one they all share). Any other
    binding raises ``InvalidBindingError``: no result is produced, so another
    candidate's or client's evidence can never be reported as comparable.
    """
    decimal_tolerance = _bounded_decimal(tolerance)
    if decimal_tolerance is None or decimal_tolerance < 0:
        raise ValueError("invalid comparison tolerance")

    expected_workspace = workspace_id
    for item in observations:
        binding = item.provenance.observation
        if binding.field != item.field:
            raise InvalidBindingError("observation field binding mismatch")
        if binding.candidate_id != candidate_id:
            raise InvalidBindingError("observation candidate binding mismatch")
        if expected_workspace is None:
            expected_workspace = binding.workspace_id
        if binding.workspace_id != expected_workspace:
            raise InvalidBindingError("observation workspace binding mismatch")

    by_field: dict[str, list[FieldObservation]] = {}
    for item in observations:
        by_field.setdefault(item.field, []).append(item)

    results: list[ConflictFinding] = []
    for field in sorted(by_field):
        items = sorted(by_field[field], key=_sort_key)
        present = [item for item in items if not _is_missing(item.value)]
        if len(present) < 2:
            results.append(
                _finding(
                    candidate_id,
                    field,
                    items,
                    status="insufficient-evidence",
                    note="at least two supplied values are required; missing is not zero",
                )
            )
            continue

        monetary = _is_money_field(field) or any(
            isinstance(item.value, Money) or _serialized_money(item.value)
            or item.currency is not None
            or (isinstance(item.value, Mapping) and any(
                item.value.get(key) is not None
                for key in _currency_aliases(field)
            ))
            for item in present
        )
        parsed: list[tuple[FieldObservation, _ParsedValue]] = []
        parse_errors: set[str] = set()
        for item in present:
            value, error = _parse_value(item, monetary=monetary)
            if error:
                parse_errors.add(error)
            elif value is not None:
                parsed.append((item, value))

        if "currency-mismatch" in parse_errors:
            results.append(_finding(candidate_id, field, items, status="currency-mismatch", note="currency metadata disagrees with the typed monetary value"))
            continue
        if "currency-missing" in parse_errors:
            results.append(_finding(candidate_id, field, items, status="currency-missing", note="every monetary observation needs a valid explicit currency"))
            continue
        if "unit-mismatch" in parse_errors:
            results.append(_finding(candidate_id, field, items, status="unit-mismatch", note="unit metadata disagrees within an observation"))
            continue
        if "invalid-unit" in parse_errors:
            results.append(_finding(candidate_id, field, items, status="insufficient-evidence", note="unknown or malformed unit cannot support comparison"))
            continue
        if "stale" in parse_errors:
            results.append(
                _finding(
                    candidate_id,
                    field,
                    items,
                    status="insufficient-evidence",
                    note="stale, rejected, unknown, or missing typed Money evidence_state cannot support comparison",
                )
            )
            continue
        if len(parsed) < 2 or "invalid" in parse_errors:
            results.append(_finding(candidate_id, field, items, status="insufficient-evidence", note="numeric comparison requires two finite supplied values"))
            continue

        currencies = {value.currency for _, value in parsed}
        if len(currencies) > 1:
            results.append(_finding(candidate_id, field, items, status="currency-mismatch", note="currency codes differ; no implicit FX conversion is performed"))
            continue

        units = {value.unit for _, value in parsed}
        if len(units) > 1:
            results.append(_finding(candidate_id, field, items, status="unit-mismatch", note="observations must use one explicit unit before comparison"))
            continue
        if "unknown" in units or "" in units:
            results.append(
                _finding(
                    candidate_id,
                    field,
                    items,
                    status="insufficient-evidence",
                    note="unknown or empty unit cannot support comparison",
                )
            )
            continue
        if monetary and None in units:
            results.append(_finding(candidate_id, field, items, status="insufficient-evidence", note="monetary comparison requires an explicit unit"))
            continue

        if any(item.provenance.freshness_status != "supplied" for item, _ in parsed):
            results.append(_finding(candidate_id, field, items, status="insufficient-evidence", note="stale, future, unknown, or missing freshness cannot support comparison"))
            continue

        source_counts: dict[tuple[str, str, str], int] = {}
        for item, _ in parsed:
            source_counts[_source_key(item)] = source_counts.get(_source_key(item), 0) + 1
        if any(count > 1 for count in source_counts.values()):
            results.append(_finding(candidate_id, field, items, status="insufficient-evidence", note="duplicate values from one source are not independent evidence"))
            continue

        amounts = [value.amount for _, value in parsed]
        currency = next(iter(currencies))
        unit = next(iter(units))
        # Span every accepted observation (max − min). Do not reduce to the
        # first two sorted sources — with three-plus values that under-reports
        # disagreement. Money construction still validates the extremes.
        low = min(amounts)
        high = max(amounts)
        exact_context = Context(prec=_EXACT_PRECISION, Emin=-999999, Emax=999999)
        exact_context.traps[Inexact] = True
        with localcontext(exact_context):
            if monetary:
                left = Money(low, currency, source="comparison", provenance="comparison", evidence_state="observed")
                right = Money(high, currency, source="comparison", provenance="comparison", evidence_state="observed")
                delta = (right - left).amount
            else:
                delta = high - low
        status = "comparable" if delta <= decimal_tolerance else "conflict"
        results.append(
            _finding(
                candidate_id,
                field,
                items,
                status=status,
                delta=delta,
                currency=currency,
                unit=unit,
                note="values agree within the explicit tolerance" if status == "comparable" else "finite values in the same explicit unit disagree",
            )
        )
    return tuple(results)


def comparison_has_issue(result: ConflictFinding) -> bool:
    """Keep unresolved multi-value comparisons visible to downstream gates.

    A lone supplied value (or missing versus zero) is not a conflict. Two
    supplied values that cannot be compared must not look reconciled merely
    because strict comparison could not compute a delta.
    """
    return result.status in _COMPARISON_ISSUES or (
        result.status == "insufficient-evidence"
        and sum(not _is_missing(item["value"]) for item in result.observations) >= 2
    )


__all__ = [
    "COMPARISON_STATES",
    "DEFAULT_DECIMAL_TOLERANCE",
    "DEFAULT_TOLERANCE",
    "compare_field_observations",
    "comparison_has_issue",
    "detect_field_conflicts",
]

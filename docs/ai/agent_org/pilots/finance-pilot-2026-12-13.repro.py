"""Reproduce the behaviour behind the findings recorded in finance-pilot-2026-12-13.json.

Read-only: imports repository code and prints what it does as JSON. It changes nothing.

    PYTHONHASHSEED=1 python3 docs/ai/agent_org/pilots/finance-pilot-2026-12-13.repro.py

The hash claims (W3-F3, W3-F4) only show up across processes, so run this with two
different PYTHONHASHSEED values and compare the replay_hash entries.
"""
from __future__ import annotations

import dataclasses
import json
import sys
from decimal import Decimal
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO))

from backend.contracts.events import Event  # noqa: E402
from backend.economics.kernel import (  # noqa: E402
    EvidenceRef,
    MarketLane,
    Money,
    _evidence_state,
    calculate_unit_economics,
)
from backend.events.replay_certification import (  # noqa: E402
    assert_no_live_authority,
    build_migration_readiness_report,
    validate_event_sequence,
)

observed: dict[str, object] = {}


def record(key: str, fn) -> None:
    try:
        observed[key] = fn()
    except Exception as exc:  # an exception is also an observation
        observed[key] = f"EXC {type(exc).__name__}: {exc}"


def lane(**overrides) -> MarketLane:
    base = {
        "lane_id": "US-TEST", "origin": "CN", "ship_from": "CN",
        "warehouse": "US", "destination_country": "US", "currency": "USD",
    }
    base.update(overrides)
    return MarketLane(**base)


def economics(price: Money, cost: Money, **kwargs) -> dict[str, str]:
    result = calculate_unit_economics(price, cost, **kwargs)
    summary = {"tax": str(result.tax.amount)}
    for field in dataclasses.fields(result):
        if field.name == "evidence_state" or "missing" in field.name or "assum" in field.name:
            summary[field.name] = str(getattr(result, field.name))
    return summary


def opaque_payload_hash() -> str:
    class Opaque:  # no __repr__: its default repr contains a memory address
        pass

    return Event("h2", "w", "canonical", "a", "evt", 1, 1.0, source="test", payload={"o": Opaque()}).replay_hash()


# W1-F1: a fixture FX rate leaves the amount labelled verified.
record("W1-F1 convert with source=fixture -> evidence_state",
       lambda: Money("100", "EUR", evidence_state="verified").convert(
           "USD", exchange_rate="1.08", exchange_rate_timestamp="2026-12-10",
           uncertainty="0.01", source="fixture").evidence_state)

# W1-F2: unit economics takes evidence_state from EvidenceRefs only; fixture inputs are ignored.
record("W1-F2 fixture inputs with verified lane ref -> result",
       lambda: economics(
           Money("100", "USD", evidence_state="fixture"),
           Money("40", "USD", evidence_state="fixture"),
           lane=lane(evidence_refs=(EvidenceRef(evidence_id="r-verified", evidence_state="verified"),)),
       ))

# W1-F3: subtraction takes the label from the left operand only.
record("W1-F3 verified - fixture", lambda: (
    Money("10", "USD", evidence_state="verified") - Money("5", "USD", evidence_state="fixture")).evidence_state)
record("W1-F3 fixture - verified", lambda: (
    Money("5", "USD", evidence_state="fixture") - Money("10", "USD", evidence_state="verified")).evidence_state)

# W1-F4: a lane with no tax rate is priced at 0% and tax_rate is not reported as missing.
exclusive_price = Money("100", "USD", tax_inclusion_state="exclusive", evidence_state="verified")
exclusive_cost = Money("40", "USD", evidence_state="verified")
record("W1-F4 exclusive price, lane without tax_rate",
       lambda: economics(exclusive_price, exclusive_cost, lane=lane()))
record("W1-F4 same price, lane with tax_rate 0.16",
       lambda: economics(exclusive_price, exclusive_cost, lane=lane(tax_rate=Decimal("0.16"))))

# W1-F5: a composite containing unknown is returned as unknown; canonical doc says it demotes to assumed.
record("W1-F5 _evidence_state(unknown + assumed refs)", lambda: _evidence_state([
    EvidenceRef(evidence_id="a", evidence_state="unknown"),
    EvidenceRef(evidence_id="b", evidence_state="assumed"),
]))

# W1-F6: a Money built without a source is labelled 'explicit'.
record("W1-F6 Money('100','USD').source", lambda: Money("100", "USD").source)

# W3-F1: a causation parent missing from history still certifies.
root_event = Event("e1", "w", "workflow", "a", "step", 1, 1.0, source="test")
orphan_event = Event("e3", "w", "workflow", "a", "step", 1, 3.0, causation_id="ghost-e2", source="test")
record("W3-F1 causation to missing event", lambda: {
    "sequence_issues": validate_event_sequence([root_event, orphan_event]),
    "migration_blockers": build_migration_readiness_report([root_event, orphan_event])["migration_blockers"],
})

# W3-F2: live authority in metadata is not seen; in payload it is.
record("W3-F2 metadata live_authority=True", lambda: assert_no_live_authority([
    Event("c1", "w", "canonical", "a", "evt", 1, 1.0, source="test", metadata={"live_authority": True})]))
record("W3-F2 payload live_authority=True", lambda: assert_no_live_authority([
    Event("c2", "w", "canonical", "a", "evt", 1, 1.0, source="test", payload={"live_authority": True})]))

# W3-F5: advisory token matching is a substring match ('live' inside 'delivery').
record("W3-F5 advisory text 'delivery window'", lambda: assert_no_live_authority([
    Event("a1", "w", "advisory", "x", "note", 1, 1.0, source="test", payload={"text": "delivery window for the batch"})]))

# W3-F3: set-valued payload; the hash depends on PYTHONHASHSEED.
record("W3-F3 set-valued payload replay_hash", lambda: Event(
    "h1", "w", "canonical", "a", "evt", 1, 1.0, source="test",
    payload={"tags": {"alpha", "beta", "gamma", "delta", "epsilon", "zeta"}}).replay_hash())

# W3-F4: opaque object payload; the hash changes between processes even with one seed.
record("W3-F4 opaque-object payload replay_hash", opaque_payload_hash)

print(json.dumps(observed, indent=2, sort_keys=True, default=str))

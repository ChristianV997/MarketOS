#!/usr/bin/env python3
"""Discovery pipeline smoke test.

Runs every registered discovery adapter via core.signals.SignalEngine, then
reports which sources returned signals right now. SignalEngine does not fall
back to mock data, so a source that fails or returns nothing adds no signals.
A returned signal is not proof that the source was validated live.

Usage:
    python scripts/run_discovery_smoke_test.py [--json]
"""
import sys
import json as json_lib
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def _fetch_status(row: dict) -> str:
    """What the last fetch did, independent of the registry's fallback labels."""
    if row.get("last_fetch_ts") is None:
        return "not_fetched"
    if row.get("last_error"):
        return "error"
    return "ok" if row.get("last_fetch_count") else "no_data"


def main() -> int:
    json_output = "--json" in sys.argv

    from core.signals import signal_engine
    from backend.discovery.registry import discovery_registry

    signals = signal_engine.get()
    report = [{**row, "status": _fetch_status(row)}
              for row in discovery_registry.status_report()]
    top = signal_engine.top_opportunities(signals, n=5)

    if json_output:
        print(json_lib.dumps({
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "total_signals": len(signals),
            "sources": report,
            "top_opportunities": top,
        }, indent=2, default=str))
        return 0

    now = datetime.now(timezone.utc).isoformat()
    print()
    print(f"MarketOS Discovery Smoke Test — {now}")
    print("=" * 76)
    print(f"{'Source':<20}{'Status':<16}{'Signals':<10}{'Credential Needed'}")
    print("-" * 76)

    for s in report:
        creds = ", ".join(s["credential_env_vars"]) if s["credential_env_vars"] else "none"
        count = s["last_fetch_count"] if s["last_fetch_count"] is not None else "-"
        print(f"{s['name']:<20}{s['status']:<16}{str(count):<10}{creds}")

    print("-" * 76)
    total = len(report)
    delivering = sum(s["status"] == "ok" for s in report)
    errored = sum(s["status"] == "error" for s in report)
    print(f"Total signals: {len(signals)}   |   "
          f"Sources with signals: {delivering}/{total}   |   "
          f"Errored: {errored}/{total}   |   "
          f"No data: {total - delivering - errored}/{total}")

    if not signals:
        print()
        print("⚠️  WARNING: no operational signals from any source right now.")
        print("   Check network access and credentials if this is unexpected.")

    print()
    print("Top 5 opportunities (by score):")
    for i, opp in enumerate(top, start=1):
        product = str(opp.get("product", ""))[:50]
        score = opp.get("score", 0.0)
        source = opp.get("source", "unknown")
        market = opp.get("market", opp.get("platform", ""))
        print(f"  {i}. {product:<52} score={score:<6} source={source:<14} market={market}")

    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())

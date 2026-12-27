"""Operator commands for stored market-research evidence. Needs DATABASE_URL.

  python scripts/market_evidence_admin.py import --workspace ws_... --file manifest.json [--apply]
  python scripts/market_evidence_admin.py purge-expired [--apply]

``import`` accepts manual or sanitized evidence only: a manifest that claims
live or fixture evidence is refused. Without --apply it validates and builds the
report but writes nothing.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.deployment.identity_wiring import DATABASE_VAR, database_problems, postgres_connector  # noqa: E402
from backend.identity.errors import IdentityFoundationError  # noqa: E402
from services.market_research.evidence_store import MAX_BYTES, MarketEvidenceStore  # noqa: E402
from services.market_research.snapshot import parse_manifest  # noqa: E402


def run(argv: list[str] | None = None) -> tuple[int, dict]:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    load = commands.add_parser("import")
    load.add_argument("--workspace", required=True)
    load.add_argument("--file", required=True, type=Path)
    load.add_argument("--apply", action="store_true")
    commands.add_parser("purge-expired").add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)

    subject, pillars = None, {}
    if args.command == "import":
        with args.file.open("rb") as stream:
            subject, pillars = parse_manifest(stream.read(MAX_BYTES + 1), workspace_id=args.workspace)
    if not args.apply:
        return 0, {"dry_run": True, "command": args.command, "pillars": sorted(pillars)}
    dsn = os.environ.get(DATABASE_VAR, "").strip()
    problems = database_problems(dsn)
    if problems:
        return 1, {"error": "database_configuration", "problems": list(problems)}
    store = MarketEvidenceStore(postgres_connector(dsn))
    now = datetime.now(timezone.utc)
    if subject is None:
        return 0, {"deleted": store.purge_expired(now=now)}
    versions = store.record(args.workspace, subject, pillars, now=now)
    return 0, {"subject_id": subject.subject_id,
               "evidence": [{"pillar": v.pillar, "version": v.version, "created": v.created} for v in versions]}


def main(argv: list[str] | None = None) -> int:
    try:
        code, report = run(argv)
    except IdentityFoundationError as exc:
        code, report = 1, {"error": str(exc)}
    except (OSError, ValueError, TypeError, ArithmeticError) as exc:
        code, report = 1, {"error": "evidence_rejected", "type": type(exc).__name__}
    print(json.dumps(report, sort_keys=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())

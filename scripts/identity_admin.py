"""Operator bootstrap for the identity database. Run by a person with DATABASE_URL set.

  python scripts/identity_admin.py check
  python scripts/identity_admin.py migrate [--apply]
  python scripts/identity_admin.py rollback [--apply]     # undoes one step and deletes its data
  python scripts/identity_admin.py create-workspace --type internal --name "My portfolio" --apply
  python scripts/identity_admin.py add-member --workspace ws_... --subject user_... --role internal_operator --apply
  python scripts/identity_admin.py remove-member --workspace ws_... --subject user_... --apply

Nothing is written without --apply. Output never contains the connection string
or a driver message. The issuer of a member always comes from
MARKETOS_IDENTITY_ISSUER, so a membership cannot be added for another issuer by
a typing mistake.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.deployment.identity_wiring import (  # noqa: E402
    DATABASE_VAR,
    ISSUER_VAR,
    database_problems,
    postgres_connector,
    read_identity_deployment,
)
from backend.identity.errors import IdentityFoundationError  # noqa: E402
from backend.deployment.migrations import MigrationError, apply_migrations, pending_migrations, rollback_last  # noqa: E402
from backend.identity.repository import WORKSPACE_TYPES, PostgresWorkspaceRepository, new_workspace_id  # noqa: E402
from backend.identity.roles import ROLES  # noqa: E402


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="validate configuration and report pending migrations")
    commands.add_parser("migrate").add_argument("--apply", action="store_true")
    commands.add_parser("rollback").add_argument("--apply", action="store_true")
    create = commands.add_parser("create-workspace")
    create.add_argument("--type", required=True, choices=WORKSPACE_TYPES)
    create.add_argument("--name", required=True)
    create.add_argument("--apply", action="store_true")
    for name in ("add-member", "remove-member"):
        member = commands.add_parser(name)
        member.add_argument("--workspace", required=True)
        member.add_argument("--subject", required=True)
        if name == "add-member":
            member.add_argument("--role", required=True, choices=ROLES)
        member.add_argument("--apply", action="store_true")
    return parser


def run(argv: list[str] | None = None) -> tuple[int, dict]:
    args = _parser().parse_args(argv)
    dsn = os.environ.get(DATABASE_VAR, "").strip()
    problems = database_problems(dsn)
    if args.command == "check":
        deployment = read_identity_deployment().public_dict()
        if problems:
            return 1, {**deployment, "database": list(problems)}
        pending = pending_migrations(postgres_connector(dsn))
        ready = deployment["status"] == "ready" and not pending
        return (0 if ready else 1), {**deployment, "database": "reachable", "pending_migrations": pending}
    if problems:
        return 1, {"error": "database_configuration", "problems": list(problems)}

    connect = postgres_connector(dsn)
    if args.command == "migrate":
        if args.apply:
            return 0, {"applied": apply_migrations(connect)}
        return 0, {"dry_run": True, "pending_migrations": pending_migrations(connect)}

    if args.command == "rollback":
        return 0, {"dry_run": not args.apply, "step": rollback_last(connect, apply=args.apply)}

    issuer = os.environ.get(ISSUER_VAR, "").strip()
    if args.command.endswith("-member") and not issuer:
        return 1, {"error": f"missing:{ISSUER_VAR}"}
    if not args.apply:
        return 0, {"dry_run": True, "command": args.command}
    repository = PostgresWorkspaceRepository(connect)
    if args.command == "create-workspace":
        workspace_id = new_workspace_id()
        repository.create_workspace(workspace_id, args.type, args.name)
        return 0, {"workspace_id": workspace_id, "workspace_type": args.type}
    if args.command == "add-member":
        repository.add_member(args.workspace, issuer, args.subject, args.role)
        return 0, {"added": True, "role": args.role}
    return 0, {"removed": repository.remove_member(args.workspace, issuer, args.subject)}


def main(argv: list[str] | None = None) -> int:
    try:
        code, report = run(argv)
    except (IdentityFoundationError, MigrationError, ValueError) as exc:
        code, report = 1, {"error": str(exc)}
    except Exception as exc:  # driver text can contain hosts and user names
        code, report = 1, {"error": "database_operation_failed", "type": type(exc).__name__}
    print(json.dumps(report, sort_keys=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())

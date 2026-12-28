"""Operator bootstrap for the identity database. Run by a person with DATABASE_URL set.

  python scripts/identity_admin.py check
  python scripts/identity_admin.py migrate [--apply]
  python scripts/identity_admin.py rollback [--apply]     # undoes one step and deletes its data
  python scripts/identity_admin.py create-workspace --type internal --name "My portfolio" --apply
  python scripts/identity_admin.py add-member --workspace ws_... --subject user_... --role internal_operator --apply
  python scripts/identity_admin.py remove-member --workspace ws_... --subject user_... --apply
  python scripts/identity_admin.py adopt-settings --workspace ws_... --from "old workspace name" --apply

Nothing is written without --apply. Output never contains the connection string
or a driver message. The issuer of a member always comes from
MARKETOS_IDENTITY_ISSUER, so a membership cannot be added for another issuer by
a typing mistake.

adopt-settings copies budget ceilings and allowed integrations saved under an old
workspace name (state/workspaces.json) to a workspace of this database. Live mode
is never copied, and the old entry is kept. It refuses a name that several old
entries share (pass the entry's id instead) and settings of the other workspace type.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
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
from backend.identity.repository import (  # noqa: E402
    CLIENT_TYPE,
    OWNER_TYPE,
    WORKSPACE_TYPES,
    PostgresWorkspaceRepository,
    new_workspace_id,
)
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
    adopt = commands.add_parser("adopt-settings")
    adopt.add_argument("--workspace", required=True)
    adopt.add_argument("--from", dest="source", required=True, help="old workspace name or id")
    adopt.add_argument("--apply", action="store_true")
    return parser


_ADOPTED = ("owner_label", "allowed_integrations", "budget_ceiling_monthly", "budget_ceiling_per_experiment")


def _settings_kind(row: dict) -> str | None:
    """Whose settings an old entry holds, or None when its labels don't say."""
    if CLIENT_TYPE in (row.get("workspace_type"), row.get("mode")):
        return CLIENT_TYPE
    return OWNER_TYPE if row.get("workspace_type") == OWNER_TYPE else None


def _plan_adoption(entries: dict[str, dict], workspace_id: str, workspace_type: str, source: str) -> tuple[dict, dict]:
    """The values to copy and the old entry they come from. Raises ``ValueError`` with the reason to refuse."""
    from backend.workspaces.client_workspace import ClientWorkspace

    if source in entries:
        found = [source]
    else:
        found = [key for key, row in entries.items() if row.get("name") == source and key != workspace_id]
    if len(found) > 1:
        raise ValueError("ambiguous_legacy_name")
    if not found or found[0] == workspace_id:
        raise ValueError("unknown_legacy_settings")
    old = entries[found[0]]
    if _settings_kind(old) not in (None, workspace_type):
        raise ValueError("workspace_type_mismatch")
    current, default = entries.get(workspace_id, {}), ClientWorkspace(workspace_id=workspace_id)
    if current.get("live_mode_enabled"):  # a new ceiling could complete its live checklist
        raise ValueError("workspace_is_live")
    settings = {name: getattr(ClientWorkspace.from_dict(old), name) for name in _ADOPTED}
    if any(current.get(name, getattr(default, name)) not in (getattr(default, name), value) for name, value in settings.items()):
        raise ValueError("workspace_already_has_settings")
    return settings, {"workspace_id": found[0], "live_mode_enabled": bool(old.get("live_mode_enabled"))}


def _adopt_settings(repository: PostgresWorkspaceRepository, workspace_id: str, source: str, *, apply: bool) -> tuple[int, dict]:
    from backend.core.persistence import load_json, update_json
    from backend.workspaces.client_workspace import ClientWorkspace
    from backend.workspaces.registry import get_workspace_registry

    workspace_type = repository.workspace_type(workspace_id)
    if workspace_type is None:
        return 1, {"error": "unknown_workspace"}
    path = get_workspace_registry()._path
    planned = _plan_adoption(load_json(path, default={}) or {}, workspace_id, workspace_type, source)
    settings, old = planned
    if repository.workspace_type(old["workspace_id"]) is not None:
        return 1, {"error": "source_is_a_current_workspace"}
    report = {"workspace_id": workspace_id, "from": old["workspace_id"], "settings": settings,
              "live_mode_copied": False, "legacy_live_mode_enabled": old["live_mode_enabled"]}
    if not apply:
        return 0, {"dry_run": True, **report}

    def change(entries: dict[str, dict]) -> bool:
        # Checked again under the file lock: another process may have changed either entry since the plan.
        if _plan_adoption(entries, workspace_id, workspace_type, source) != planned:
            raise ValueError("settings_changed_meanwhile")
        row = entries.setdefault(workspace_id, ClientWorkspace(
            workspace_id=workspace_id, name=workspace_id, workspace_type=workspace_type,
            mode="client_service" if workspace_type == CLIENT_TYPE else "internal_own_store").to_dict())
        row.update(settings, updated_at=time.time())
        return True

    try:
        update_json(path, change)
    except OSError:  # includes a lock that stays taken
        return 1, {"error": "settings_not_saved"}
    return 0, {"adopted": True, **report}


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

    if args.command == "adopt-settings":
        return _adopt_settings(PostgresWorkspaceRepository(connect), args.workspace, args.source, apply=args.apply)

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

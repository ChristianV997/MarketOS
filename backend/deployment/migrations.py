"""backend.deployment.migrations -- apply the reviewed SQL files once, in order.

Each file and its ledger row commit together, so an interrupted run resumes at
the first file that did not land. A file that changed after it was applied is
refused rather than re-run. PostgreSQL only.
"""
from __future__ import annotations

import hashlib
from collections.abc import Callable
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parents[1]
_IDENTITY = _ROOT / "identity" / "migrations"
_RESEARCH = _ROOT.parent / "services" / "market_research" / "migrations"

MIGRATIONS: tuple[Path, ...] = (
    _IDENTITY / "0001_identity_workspace_foundation.up.sql",
    # Row-level security must follow the tables it protects without a gap an operator can forget.
    _IDENTITY / "0001_identity_workspace_foundation.rls.sql",
    _IDENTITY / "0002_workspace_member_roles.up.sql",
    _RESEARCH / "0001_market_evidence.up.sql",
    _RESEARCH / "0001_market_evidence.rls.sql",
    _RESEARCH / "0002_research_read_grants.up.sql",
    _RESEARCH / "0002_research_read_grants.rls.sql",
)

_LOCK_ID = 7_306_512_001  # any constant; serializes concurrent runners
_LEDGER = """
CREATE TABLE IF NOT EXISTS marketos_schema_migrations (
    name TEXT PRIMARY KEY, sha256 TEXT NOT NULL, applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
ALTER TABLE marketos_schema_migrations ENABLE ROW LEVEL SECURITY;
"""


class MigrationError(RuntimeError):
    """Carries a fixed code and, at most, a migration file name."""


def _files() -> list[tuple[str, str, str]]:
    rows = []
    for path in MIGRATIONS:
        sql = path.read_text(encoding="utf-8")
        rows.append((f"{path.parent.parent.name}/{path.name}", hashlib.sha256(sql.encode()).hexdigest(), sql))
    return rows


def _applied(cursor: Any) -> dict[str, str]:
    cursor.execute("SELECT to_regclass('marketos_schema_migrations')")
    if cursor.fetchone()[0] is None:
        return {}
    cursor.execute("SELECT name, sha256 FROM marketos_schema_migrations")
    return dict(cursor.fetchall())


def _pending(applied: dict[str, str]) -> list[tuple[str, str, str]]:
    pending = []
    for name, digest, sql in _files():
        if name not in applied:
            pending.append((name, digest, sql))
        elif applied[name] != digest:
            raise MigrationError(f"migration_changed_after_apply:{name}")
    return pending


def pending_migrations(connect: Callable[[], Any]) -> list[str]:
    with connect() as connection, connection.cursor() as cursor:
        return [name for name, _, _ in _pending(_applied(cursor))]


def apply_migrations(connect: Callable[[], Any]) -> list[str]:
    done: list[str] = []
    while True:
        # A psycopg connection used as a context manager commits on success and rolls back on error.
        with connect() as connection, connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(%s)", (_LOCK_ID,))
            cursor.execute("SELECT to_regclass('workspaces')")
            if cursor.fetchone()[0] is None:
                raise MigrationError("prerequisite_missing:workspaces (apply deploy/supabase/schema.sql first)")
            cursor.execute(_LEDGER)
            applied = _applied(cursor)
            pending = _pending(applied)
            if not pending:
                return done
            if not applied:
                cursor.execute("SELECT to_regclass('workspace_identity')")
                if cursor.fetchone()[0] is not None:
                    raise MigrationError("tables_exist_without_ledger (files were applied by hand)")
            name, digest, sql = pending[0]
            cursor.execute(sql)
            cursor.execute("INSERT INTO marketos_schema_migrations (name, sha256) VALUES (%s, %s)", (name, digest))
        done.append(name)


def rollback_last(connect: Callable[[], Any], *, apply: bool = False) -> str | None:
    """Undo the newest applied step, with its ledger rows, in one transaction. Deletes that step's data."""
    with connect() as connection, connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", (_LOCK_ID,))
        applied = _applied(cursor)
        _pending(applied)  # refuse when a file changed after it was applied
        for path, (name, _, _) in reversed(list(zip(MIGRATIONS, _files(), strict=True))):
            if name in applied and name.endswith(".up.sql"):
                if apply:
                    cursor.execute(path.with_name(path.name.replace(".up.sql", ".down.sql")).read_text(encoding="utf-8"))
                    cursor.execute(
                        "DELETE FROM marketos_schema_migrations WHERE name = ANY(%s)",
                        ([name, name.replace(".up.sql", ".rls.sql")],),
                    )
                return name
    return None

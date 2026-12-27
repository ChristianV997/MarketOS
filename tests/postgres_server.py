"""A throwaway PostgreSQL server for tests, reachable only through a Unix socket.

Uses server binaries that are already installed (GitHub's Ubuntu runners have
them). Without them it skips locally and fails in CI, so this coverage cannot
disappear unnoticed. It never reads DATABASE_URL, so a test run cannot touch a
configured database.
"""
from __future__ import annotations

import glob
import os
import shutil
import subprocess
import tempfile
import uuid
from contextlib import contextmanager
from pathlib import Path

import pytest

SCHEMA = Path(__file__).resolve().parents[1] / "deploy" / "supabase" / "schema.sql"


def _unavailable(reason: str) -> None:
    (pytest.fail if os.environ.get("GITHUB_ACTIONS") == "true" else pytest.skip)(reason)


def _binary(name: str) -> str | None:
    found = sorted(glob.glob(f"/usr/lib/postgresql/*/bin/{name}"))
    return found[-1] if found else shutil.which(name)


@contextmanager
def temporary_server():
    initdb, pg_ctl = _binary("initdb"), _binary("pg_ctl")
    if not initdb or not pg_ctl:
        _unavailable("PostgreSQL server binaries are not installed")
    prefix: list[str] = []
    root = Path(tempfile.mkdtemp(prefix="mkpg"))
    if os.geteuid() == 0:  # the server refuses to run as root
        runuser = shutil.which("runuser", path=f"{os.environ.get('PATH', '')}:/usr/sbin:/sbin")
        if not runuser or subprocess.run(["id", "postgres"], capture_output=True).returncode:
            _unavailable("running as root without a postgres user")
        shutil.chown(root, "postgres")
        prefix = [runuser, "-u", "postgres", "--"]
    data = root / "data"

    def call(*command: str) -> None:
        subprocess.run([*prefix, *command], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60, cwd="/")

    try:
        call(initdb, "-D", str(data), "-U", "marketos", "--auth=trust", "-E", "UTF8", "--no-sync")
        call(pg_ctl, "-D", str(data), "-w", "-l", str(root / "log"), "-o", f"-c listen_addresses='' -k {root} -c fsync=off", "start")
        yield str(root)
    finally:
        subprocess.run([*prefix, pg_ctl, "-D", str(data), "-m", "immediate", "stop"], capture_output=True, timeout=60, cwd="/")
        shutil.rmtree(root, ignore_errors=True)


@contextmanager
def temporary_database(postgres_server: str):
    """A fresh database holding only the repository's own prerequisite schema."""
    import psycopg

    name = f"t{uuid.uuid4().hex}"
    admin = f"host={postgres_server} user=marketos dbname=postgres"
    with psycopg.connect(admin, autocommit=True) as connection:
        connection.execute(f"CREATE DATABASE {name}")
    dsn = f"host={postgres_server} user=marketos dbname={name}"
    with psycopg.connect(dsn) as connection:
        connection.execute(SCHEMA.read_text(encoding="utf-8"))
    yield dsn
    with psycopg.connect(admin, autocommit=True) as connection:
        connection.execute(f"DROP DATABASE {name} WITH (FORCE)")


@pytest.fixture(scope="session")
def postgres_server():
    pytest.importorskip("psycopg")
    with temporary_server() as server:
        yield server


@pytest.fixture
def postgres_dsn(postgres_server: str):
    with temporary_database(postgres_server) as dsn:
        yield dsn

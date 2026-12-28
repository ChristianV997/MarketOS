"""The identity SQL, migrations, wiring and admin command on a real PostgreSQL server."""
from __future__ import annotations

import json
import threading
import time

import pytest

jwt = pytest.importorskip("jwt")
psycopg = pytest.importorskip("psycopg")
rsa = pytest.importorskip("cryptography.hazmat.primitives.asymmetric.rsa")

from fastapi.testclient import TestClient  # noqa: E402

import backend.core.persistence as persistence  # noqa: E402
from backend.deployment import identity_wiring as wiring  # noqa: E402
from backend.deployment import migrations as runner  # noqa: E402
from backend.identity.errors import StorageConflict, StorageUnavailable  # noqa: E402
from backend.identity.principal import VerifiedPrincipal  # noqa: E402
from backend.identity.repository import CLIENT_TYPE, OWNER_TYPE, PostgresWorkspaceRepository  # noqa: E402
from backend.identity.roles import CLIENT_VIEWER, INTERNAL_OPERATOR, PROFILE_CREATE, PROFILE_READ, PROFILE_UPDATE  # noqa: E402
from scripts import identity_admin  # noqa: E402
from tests.postgres_server import postgres_dsn, postgres_server  # noqa: E402,F401

ISSUER, PARTY = "https://issuer.example.test", "https://app.example.test"


@pytest.fixture
def connect(postgres_dsn):  # noqa: F811
    connect = wiring.postgres_connector(postgres_dsn)
    runner.apply_migrations(connect)
    return connect


def test_migrations_apply_once_and_enable_row_level_security(postgres_dsn):  # noqa: F811
    connect = wiring.postgres_connector(postgres_dsn)
    names = [f"{path.parent.parent.name}/{path.name}" for path in runner.MIGRATIONS]
    assert runner.pending_migrations(connect) == names
    assert runner.apply_migrations(connect) == names
    assert runner.apply_migrations(connect) == [] and runner.pending_migrations(connect) == []
    with connect() as connection:
        rows = connection.execute(
            "SELECT relname, relrowsecurity FROM pg_class WHERE relkind = 'r' AND relnamespace = 'public'::regnamespace"
        ).fetchall()
        unprotected = [name for name, enabled in rows if not enabled]
        assert "workspace_members" in dict(rows) and unprotected == []


def test_interrupted_migration_resumes(postgres_dsn, monkeypatch, tmp_path):  # noqa: F811
    connect = wiring.postgres_connector(postgres_dsn)
    broken = tmp_path / "x" / "migrations" / "0002.up.sql"
    broken.parent.mkdir(parents=True)
    broken.write_text("CREATE TABLE half_done (a TEXT); SELECT missing_function();")
    original = runner.MIGRATIONS
    monkeypatch.setattr(runner, "MIGRATIONS", (original[0], broken))
    with pytest.raises(psycopg.Error):
        runner.apply_migrations(connect)
    with connect() as connection:
        assert connection.execute("SELECT to_regclass('half_done')").fetchone()[0] is None
    monkeypatch.setattr(runner, "MIGRATIONS", original)
    assert len(runner.apply_migrations(connect)) == len(original) - 1


def test_concurrent_runners_apply_each_file_once(postgres_dsn):  # noqa: F811
    connect = wiring.postgres_connector(postgres_dsn)
    results, errors = [], []

    def work():
        try:
            results.extend(runner.apply_migrations(connect))
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=work) for _ in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert not errors and len(results) == len(runner.MIGRATIONS)


def test_changed_file_and_missing_prerequisite_are_refused(connect, monkeypatch, postgres_dsn):  # noqa: F811
    with connect() as connection:
        connection.execute("UPDATE marketos_schema_migrations SET sha256 = 'x' WHERE name LIKE '%0002%'")
    with pytest.raises(runner.MigrationError, match="migration_changed_after_apply"):
        runner.apply_migrations(connect)
    with connect() as connection:
        connection.execute("DROP TABLE workspaces CASCADE")
    with pytest.raises(runner.MigrationError, match="prerequisite_missing"):
        runner.apply_migrations(connect)


def test_repository_contract_on_postgres(connect):
    repo = PostgresWorkspaceRepository(connect)
    repo.create_workspace("ws_owner", OWNER_TYPE, "Owner")
    repo.create_workspace("ws_client", CLIENT_TYPE, "Client")
    repo.add_member("ws_owner", ISSUER, "u1", INTERNAL_OPERATOR)
    repo.add_member("ws_client", ISSUER, "u1", INTERNAL_OPERATOR)
    owner, client = sorted(repo.memberships_for(VerifiedPrincipal(ISSUER, "u1")), key=lambda m: m.workspace_type, reverse=True)
    assert (owner.workspace_id, client.workspace_id) == ("ws_owner", "ws_client")
    repo.add_portfolio_item(owner, name="Blender", evidence_label="manual")
    assert [item.name for item in repo.list_portfolio_items(owner)] == ["Blender"]
    with pytest.raises(StorageConflict):
        repo.add_portfolio_item(owner, name="Blender", evidence_label="manual")
    repo.create_client_profile(client, company_name="Acme", business_type="product", entries=[("segment", "home", None)], permission=PROFILE_CREATE)
    repo.update_client_profile(client, company_name="Acme 2", replace_entries={"segment": [("segment", "office", None)]}, permission=PROFILE_UPDATE)
    profile = repo.get_client_profile(client, permission=PROFILE_READ)
    assert profile.company_name == "Acme 2" and [e.label for e in profile.entries] == ["office"]
    assert repo.remove_member("ws_owner", ISSUER, "u1") is True
    assert repo.remove_member("ws_owner", ISSUER, "u1") is False


def test_unreachable_or_unmigrated_database_is_storage_unavailable(postgres_dsn):  # noqa: F811
    principal = VerifiedPrincipal(ISSUER, "u1")
    for dsn in (postgres_dsn, "host=/nonexistent user=u dbname=d"):
        with pytest.raises(StorageUnavailable):
            PostgresWorkspaceRepository(wiring.postgres_connector(dsn)).memberships_for(principal)


def test_role_that_does_not_own_the_tables_sees_nothing(connect, postgres_dsn):  # noqa: F811
    PostgresWorkspaceRepository(connect).create_workspace("ws_owner", OWNER_TYPE, "Owner")
    with connect() as connection:
        connection.execute("CREATE ROLE outsider LOGIN; GRANT SELECT ON ALL TABLES IN SCHEMA public TO outsider")
    try:
        with psycopg.connect(postgres_dsn.replace("user=marketos", "user=outsider")) as connection:
            assert connection.execute("SELECT count(*) FROM workspace_identity").fetchone()[0] == 0
    finally:
        with connect() as connection:
            connection.execute("DROP OWNED BY outsider; DROP ROLE outsider")


@pytest.fixture
def production(connect, postgres_dsn, tmp_path, monkeypatch):  # noqa: F811
    """The production application, wired by the real configuration path."""
    from backend.api import app

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    entry = {**json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key())), "kid": "k1", "alg": "RS256"}
    jwks = tmp_path / "jwks.json"
    jwks.write_text(json.dumps({"keys": [entry]}))
    env = {wiring.ISSUER_VAR: ISSUER, wiring.PARTIES_VAR: PARTY, wiring.JWKS_VAR: str(jwks), wiring.DATABASE_VAR: postgres_dsn}
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    saved = dict(app.dependency_overrides)
    assert wiring.configure_identity(app).status == "ready"

    def request(subject, method="GET", path="/api/events/timeline", *, lifetime=60, **kwargs):
        now = int(time.time())
        token = jwt.encode({"iss": ISSUER, "sub": subject, "azp": PARTY, "exp": now + lifetime}, key, "RS256", {"kid": "k1"})
        # No context manager: the application lifespan (background runners) does not start.
        return TestClient(app).request(method, path, headers={"Authorization": f"Bearer {token}"}, **kwargs)

    yield request
    app.dependency_overrides.clear()
    app.dependency_overrides.update(saved)


def admin(capsys, *argv):
    code = identity_admin.main(list(argv))
    return code, json.loads(capsys.readouterr().out)


def test_bootstrap_to_authorized_request_expiry_and_revocation(production, capsys):
    assert admin(capsys, "check") == (0, {"status": "ready", "problems": [], "database": "reachable", "pending_migrations": []})
    assert admin(capsys, "create-workspace", "--type", "internal", "--name", "Mine")[1] == {"dry_run": True, "command": "create-workspace"}
    _, created = admin(capsys, "create-workspace", "--type", "internal", "--name", "Mine", "--apply")
    workspace = created["workspace_id"]
    assert production("owner").status_code == 403
    member = ("--workspace", workspace, "--subject", "owner")
    assert admin(capsys, "add-member", *member, "--role", INTERNAL_OPERATOR, "--apply")[0] == 0
    assert admin(capsys, "add-member", "--workspace", workspace, "--subject", "viewer", "--role", CLIENT_VIEWER, "--apply")[0] == 0

    assert production("owner").status_code == 200
    assert production("viewer").status_code == 403
    assert production("stranger").status_code == 403
    assert production("owner", lifetime=-60).status_code == 401
    assert production("owner", path="/api/events/timeline?workspace_id=ws_other").status_code == 403
    # The same live membership row decides the next request.
    assert admin(capsys, "remove-member", *member, "--apply") == (0, {"removed": True})
    assert production("owner").status_code == 403


def test_old_settings_move_only_when_asked_and_never_with_live_mode(production, capsys, tmp_path, monkeypatch):
    import backend.workspaces.registry as workspaces
    from backend.workspaces.client_workspace import ClientWorkspace

    path = str(tmp_path / "workspaces.json")
    registry = workspaces.WorkspaceRegistry(path)
    monkeypatch.setattr(workspaces, "_registry", registry)
    old = registry.register(ClientWorkspace(
        name="my store", live_mode_enabled=True, dry_run_default=False, budget_ceiling_monthly=300.0))
    workspace = admin(capsys, "create-workspace", "--type", "internal", "--name", "Mine", "--apply")[1]["workspace_id"]
    adopt = ("adopt-settings", "--workspace", workspace, "--from", "my store")

    code, preview = admin(capsys, *adopt)
    assert code == 0 and preview["dry_run"] and preview["legacy_live_mode_enabled"] and registry.get(workspace) is None
    assert admin(capsys, *adopt, "--apply")[1]["adopted"] is True
    restarted = workspaces.WorkspaceRegistry(path)
    moved = restarted.get(workspace)
    assert moved.budget_ceiling_monthly == 300.0
    assert moved.live_mode_enabled is False and moved.dry_run_default is True
    assert restarted.get(old.workspace_id) == old
    assert admin(capsys, *adopt, "--apply")[0] == 0, "running it again is safe"

    other = admin(capsys, "create-workspace", "--type", "internal", "--name", "Other", "--apply")[1]["workspace_id"]
    assert admin(capsys, "adopt-settings", "--workspace", other, "--from", workspace)[1] == {"error": "source_is_a_current_workspace"}
    registry.register(ClientWorkspace(workspace_id=other, name=other, live_mode_enabled=True))
    assert admin(capsys, "adopt-settings", "--workspace", other, "--from", "my store")[1] == {"error": "workspace_is_live"}

    moved.budget_ceiling_monthly = 50.0
    registry.update(moved)
    assert admin(capsys, *adopt, "--apply") == (1, {"error": "workspace_already_has_settings"})
    assert admin(capsys, "adopt-settings", "--workspace", "ws_none", "--from", "my store")[1] == {"error": "unknown_workspace"}


@pytest.fixture
def adoption(production, capsys, tmp_path, monkeypatch):
    """The settings file, one database workspace of each type, and the command."""
    import backend.workspaces.registry as workspaces

    path = tmp_path / "workspaces.json"
    monkeypatch.setattr(workspaces, "_registry", workspaces.WorkspaceRegistry(str(path)))
    ids = {kind: admin(capsys, "create-workspace", "--type", kind, "--name", kind, "--apply")[1]["workspace_id"]
           for kind in ("internal", "client_service")}

    def adopt(kind, source, *flags):
        return admin(capsys, "adopt-settings", "--workspace", ids[kind], "--from", source, *flags)
    return path, ids, adopt


def test_adopting_refuses_a_name_that_several_old_entries_share(adoption):
    path, ids, adopt = adoption
    entries = {key: {"workspace_id": key, "name": "my store", "workspace_type": "internal", "budget_ceiling_monthly": budget}
               for key, budget in (("old-1", 100.0), ("old-2", 900.0))}
    path.write_text(json.dumps(entries))
    for flags in ((), ("--apply",)):
        assert adopt("internal", "my store", *flags) == (1, {"error": "ambiguous_legacy_name"})
    assert json.loads(path.read_text()) == entries
    assert adopt("internal", "old-2", "--apply")[1]["settings"]["budget_ceiling_monthly"] == 900.0
    assert json.loads(path.read_text())[ids["internal"]]["budget_ceiling_monthly"] == 900.0


@pytest.mark.parametrize("labels,target,allowed", [
    ({"workspace_type": "client_service"}, "internal", False), ({"workspace_type": "internal"}, "client_service", False),
    ({"workspace_type": "internal", "mode": "client_service"}, "internal", False),
    ({"workspace_type": "client_service"}, "client_service", True), ({"workspace_type": "internal"}, "internal", True),
    ({"workspace_type": "dry_run"}, "client_service", True), ({}, "internal", True)])
def test_adopting_refuses_settings_of_the_other_workspace_type(adoption, labels, target, allowed):
    path, ids, adopt = adoption
    path.write_text(json.dumps({"old-1": {"workspace_id": "old-1", "name": "acme", "budget_ceiling_monthly": 100.0, **labels}}))
    code, report = adopt(target, "acme", "--apply")
    assert (code == 0) is allowed and (ids[target] in json.loads(path.read_text())) is allowed
    assert allowed or report == {"error": "workspace_type_mismatch"}


def test_adopting_keeps_what_another_process_wrote_meanwhile(adoption, monkeypatch):
    path, ids, adopt = adoption
    target = ids["internal"]
    path.write_text(json.dumps({
        "old-1": {"workspace_id": "old-1", "name": "acme", "budget_ceiling_monthly": 100.0},
        target: {"workspace_id": target, "name": target, "workspace_type": "internal"}}))
    real = persistence.update_json

    def racing(edit):
        def update(file, change):
            entries = json.loads(path.read_text())
            edit(entries)
            path.write_text(json.dumps(entries))
            real(file, change)
        monkeypatch.setattr(persistence, "update_json", update)

    racing(lambda entries: entries[target].update(mode="saas_lite", metadata={"note": "new"}, extra=1))
    assert adopt("internal", "acme", "--apply")[1]["adopted"] is True
    row = json.loads(path.read_text())[target]
    assert (row["budget_ceiling_monthly"], row["mode"], row["metadata"], row["extra"]) == (100.0, "saas_lite", {"note": "new"}, 1)

    racing(lambda entries: entries["old-1"].update(budget_ceiling_monthly=5000.0))
    assert adopt("internal", "acme", "--apply")[0] == 1
    path.write_text(json.dumps({**json.loads(path.read_text()), "old-1": {
        "workspace_id": "old-1", "name": "acme", "budget_ceiling_monthly": 100.0}}))
    racing(lambda entries: entries[target].update(live_mode_enabled=True, budget_ceiling_monthly=0.0))
    assert adopt("internal", "acme", "--apply") == (1, {"error": "workspace_is_live"})
    assert json.loads(path.read_text())[target]["budget_ceiling_monthly"] == 0.0


def test_database_outage_is_503_without_detail(production, connect):
    with connect() as connection:
        connection.execute("DROP TABLE workspace_members")
    response = production("owner")
    assert response.status_code == 503 and response.json() == {"detail": {"code": "storage_unavailable"}}


def test_admin_command_hides_connection_details(monkeypatch, capsys):
    monkeypatch.setenv("DATABASE_URL", "host=/nonexistent-secret-host user=u dbname=d")
    code, report = admin(capsys, "migrate", "--apply")
    assert code == 1 and report["error"] == "database_operation_failed" and "secret-host" not in json.dumps(report)
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:hunter22@db.example.test/x")
    code, report = admin(capsys, "check")
    assert code == 1 and report["database"] == ["database_sslmode_not_explicit"] and "hunter22" not in json.dumps(report)


def test_every_step_rolls_back_newest_first_and_reapplies(postgres_dsn):  # noqa: F811
    connect = wiring.postgres_connector(postgres_dsn)
    applied = runner.apply_migrations(connect)
    expected = [name for name in reversed(applied) if name.endswith(".up.sql")]
    assert runner.rollback_last(connect) == expected[0]
    assert runner.pending_migrations(connect) == []  # a preview changes nothing
    steps = []
    while step := runner.rollback_last(connect, apply=True):
        steps.append(step)
        assert step in runner.pending_migrations(connect)
    assert steps == expected
    assert runner.apply_migrations(connect) == applied


def test_hand_applied_tables_are_named_as_the_problem(postgres_dsn):  # noqa: F811
    connect = wiring.postgres_connector(postgres_dsn)
    with connect() as connection:
        connection.execute(runner.MIGRATIONS[0].read_text())
    with pytest.raises(runner.MigrationError, match="tables_exist_without_ledger"):
        runner.apply_migrations(connect)


def test_text_postgres_cannot_hold_is_a_storage_error_without_driver_text(connect):
    with pytest.raises(StorageUnavailable) as caught:
        PostgresWorkspaceRepository(connect)._run(lambda cursor: cursor.execute("SELECT %s", ("a\x00b",)))
    assert "NUL" not in str(caught.value) and caught.value.__cause__ is None

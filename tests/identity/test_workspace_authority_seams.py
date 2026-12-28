"""PostgreSQL membership decides who may act where; ``state/workspaces.json`` only holds settings under that id.

The first part drives every gated route of the production app against a real local PostgreSQL server with signed
tokens. The second part covers what a settings entry, or a request, could otherwise do to a workspace.
"""
from __future__ import annotations

import json
import re

import pytest

import backend.core.persistence as persistence
from backend.identity.repository import CLIENT_TYPE, OWNER_TYPE, PostgresWorkspaceRepository
from backend.identity.roles import CLIENT_VIEWER, INTERNAL_OPERATOR
from backend.workspaces.client_workspace import ClientWorkspace
from backend.workspaces.registry import WorkspaceRegistry
from tests.identity.test_postgres_deployment import ISSUER, connect, production  # noqa: F401
from tests.identity.test_route_sign_in import ANY_MEMBER, GATED, PUBLIC, ROUTES
from tests.identity.test_service_route_workspace import OTHER, OWN, RUNS, client  # noqa: F401
from tests.postgres_server import postgres_dsn, postgres_server  # noqa: F401

PROFILE = "/api/organization/client-profile"


@pytest.fixture
def members(production, connect, monkeypatch, tmp_path):  # noqa: F811
    """Two internal workspaces and one client workspace, with one kind of member each."""
    monkeypatch.setenv("MARKETOS_EVENT_READ_RATE_LIMIT", "100000")
    monkeypatch.setattr(persistence, "STATE_DIR", str(tmp_path))
    repo = PostgresWorkspaceRepository(connect)
    for workspace, kind in (("ws_a", OWNER_TYPE), ("ws_b", OWNER_TYPE), ("ws_c", CLIENT_TYPE)):
        repo.create_workspace(workspace, kind, workspace)
    for subject, workspace, role in (
        ("operator", "ws_a", INTERNAL_OPERATOR), ("revoked", "ws_a", INTERNAL_OPERATOR),
        ("viewer", "ws_a", CLIENT_VIEWER), ("no-role", "ws_a", None), ("client-operator", "ws_c", INTERNAL_OPERATOR),
        ("both", "ws_a", INTERNAL_OPERATOR), ("both", "ws_b", INTERNAL_OPERATOR),
    ):
        repo.add_member(workspace, ISSUER, subject, role)
    assert repo.remove_member("ws_a", ISSUER, "revoked")
    return production


def _url(path):
    return re.sub(r"{[^}]+}", "x", path)


@pytest.mark.parametrize("subject,lifetime,status", [
    ("operator", -60, 401), ("revoked", 60, 403), ("stranger", 60, 403), ("viewer", 60, 403), ("no-role", 60, 403),
    ("client-operator", 60, 403), ("both", 60, 403),
])
def test_every_gated_route_refuses_whoever_postgres_does_not_authorize(members, subject, lifetime, status):
    skipped = {("viewer", ANY_MEMBER), ("no-role", ANY_MEMBER)}
    answers = {
        (method, path): members(subject, method, _url(path), lifetime=lifetime).status_code for method, path in GATED
        if (subject, (method, path)) not in skipped and not (subject == "client-operator" and path == PROFILE)
    }
    # A person with several internal workspaces must pick one by header here; every other route refuses them.
    expected = {route: 400 if subject == "both" and route == ANY_MEMBER else status for route in answers}
    assert {route: got for route, got in answers.items() if got != expected[route]} == {}


def test_a_workspace_named_in_the_request_never_selects_one(members):
    """Another existing workspace and one that does not exist get the same refusal, on every route that takes a label."""
    checked = 0
    for path, route in ROUTES:
        if path in PUBLIC:
            continue
        labels = [p.name for p in route.dependant.query_params if p.name in ("workspace", "workspace_id")]
        required = {p.name: "1" for p in route.dependant.query_params if p.field_info.is_required()}
        for method in route.methods:
            for label in labels:
                answers = [members("operator", method, _url(path), params={**required, label: name}) for name in ("ws_b", "ws_none")]
                assert [a.status_code for a in answers] == [403, 403], path
                assert answers[0].text == answers[1].text, path
                checked += 1
    assert checked > 70


# -- settings entries ---------------------------------------------------------------------------------------------


@pytest.fixture
def settings(tmp_path):
    path = tmp_path / "workspaces.json"
    return path, WorkspaceRegistry(str(path))


@pytest.mark.parametrize("path", RUNS)
def test_a_run_never_writes_back_settings_that_changed_while_it_ran(client, monkeypatch, tmp_path, path):  # noqa: F811
    """An operator turns live mode off just after a request has read the settings."""
    import api.routes.services as services

    operator = WorkspaceRegistry(str(tmp_path / "workspaces.json"))
    operator.update(ClientWorkspace(workspace_id=OWN, name=OWN, live_mode_enabled=True, budget_ceiling_monthly=900.0))
    lookup = services.service_workspace

    def lookup_then_operator_changes(access):
        found = lookup(access)
        operator.update(ClientWorkspace(workspace_id=OWN, name=OWN, live_mode_enabled=False, budget_ceiling_monthly=10.0))
        return found

    monkeypatch.setattr(services, "service_workspace", lookup_then_operator_changes)
    assert client.post(path, params=RUNS[path]).status_code == 200
    saved = operator.get(OWN)
    assert (saved.live_mode_enabled, saved.budget_ceiling_monthly) == (False, 10.0)


def test_a_command_without_a_workspace_keeps_the_saved_settings(settings, monkeypatch, capsys):
    import backend.workspaces.registry as module
    from marketos import cli

    _, registry = settings
    monkeypatch.setattr(module, "_registry", registry)
    saved = registry.update(ClientWorkspace(name="cli-default", budget_ceiling_monthly=300.0))
    assert cli.main(["services", "unit-economics", "--product", "Widget", "--cost", "10", "--price", "40"]) == 0
    capsys.readouterr()
    assert registry.get(saved.workspace_id) == saved


@pytest.mark.parametrize("path", RUNS)
def test_an_entry_without_an_id_belongs_to_the_id_it_is_stored_under(client, tmp_path, path):  # noqa: F811
    """Its name must not become a second id for the same workspace, and the entry is left as it is."""
    from backend.experiments.registry import get_experiment_registry

    file = tmp_path / "workspaces.json"
    file.write_text(json.dumps({OWN: {"name": "My old store", "budget_ceiling_monthly": 50.0}}))
    before = file.read_bytes()
    answer = client.post(path, params=RUNS[path])
    assert answer.status_code == 200, answer.text
    assert get_experiment_registry().get(answer.json()["experiment_id"]).workspace_id == OWN
    assert file.read_bytes() == before
    assert not (tmp_path / "workspaces").exists() or [p.name for p in (tmp_path / "workspaces").iterdir()] == [OWN]


@pytest.mark.parametrize("path", RUNS)
def test_an_entry_that_names_another_workspace_is_refused_not_followed(client, tmp_path, path):  # noqa: F811
    from backend.experiments.registry import get_experiment_registry

    file = tmp_path / "workspaces.json"
    file.write_text(json.dumps({OWN: {"workspace_id": OTHER, "name": "x", "live_mode_enabled": True}}))
    before = file.read_bytes()
    answer = client.post(path, params=RUNS[path])
    assert (answer.status_code, answer.json()) == (500, {"error": "service_unavailable"})
    assert file.read_bytes() == before
    assert get_experiment_registry().for_workspace(OTHER) == []
    assert not (tmp_path / "workspaces" / OTHER).exists()


def test_registry_reads_agree_on_the_id_an_entry_is_stored_under(settings):
    path, registry = settings
    path.write_text(json.dumps({"ws_1": {"name": "one"}, "ws_2": {"workspace_id": "ws_9", "name": "two"}}))
    first = registry.get("ws_1")
    assert first.workspace_id == "ws_1" and registry.get("ws_1") == first == registry.by_name("one")
    assert registry.register_if_absent(ClientWorkspace(workspace_id="ws_1", name="other")) == first
    for read in (lambda: registry.get("ws_2"), lambda: registry.by_name("two"),
                 lambda: registry.register_if_absent(ClientWorkspace(workspace_id="ws_2"))):
        with pytest.raises(ValueError, match="workspace_entry_names_another_workspace"):
            read()
    # The leakage check needs the ids of every entry, so listing never stops at a bad one.
    assert [w.workspace_id for w in registry.list_all()] == ["ws_1", "ws_9"]


def test_a_name_that_several_entries_share_picks_none_of_them(settings):
    path, registry = settings
    registry.register(ClientWorkspace(workspace_id="ws_live", name="acme", live_mode_enabled=True))
    assert registry.by_name("acme").workspace_id == "ws_live"
    registry.register(ClientWorkspace(workspace_id="ws_dry", name="acme"))
    before = path.read_bytes()
    with pytest.raises(ValueError, match="ambiguous_workspace_name"):
        registry.by_name("acme")
    assert path.read_bytes() == before


# -- publishing ---------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("wrap", [lambda b: b, lambda b: {"bundle": b}], ids=["flat", "bundle"])
def test_a_published_bundle_belongs_to_the_verified_workspace(members, monkeypatch, wrap):
    from backend.commerce.loop import CommerceLoop

    seen = []
    monkeypatch.setattr(CommerceLoop, "publish_creatives", lambda self, bundles, **kw: seen.extend(b.workspace for b in bundles) or [])
    bundle = {"creative_id": "c", "product_id": "p"}
    answers = [members("operator", "POST", "/commerce/publish", json=wrap({**bundle, "workspace": name})) for name in ("ws_b", "ws_none")]
    assert [a.status_code for a in answers] == [403, 403] and answers[0].text == answers[1].text and seen == []
    for body in (bundle, {**bundle, "workspace": "ws_a"}):
        assert members("operator", "POST", "/commerce/publish", json=wrap(body)).status_code == 200
    assert seen == ["ws_a", "ws_a"]

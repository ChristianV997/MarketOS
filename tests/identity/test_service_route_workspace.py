"""Services, stack planner, observability, topology and sleep routes act only for the caller's workspace.

Requests go through the production app on a temporary state directory; every record is synthetic.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

import backend.core.persistence as persistence
from backend.api import app
from backend.workspaces.client_workspace import ClientWorkspace
from tests.identity.test_route_sign_in import ROUTES

OWN, OTHER = "ws_synthetic", "ws_other"  # OWN is the workspace ``sign_in_operator`` verifies

RUNS = {
    "/api/services/product-audit": {"product": "Widget"},
    "/api/services/ecommerce-operator": {"product": "Widget"},
    "/api/services/unit-economics": {"product": "Widget", "cost": 10.0, "price": 40.0},
    "/api/services/creative-growth": {"product": "Widget"},
    "/api/services/customer-intelligence": {"business_type": "clinic"},
    "/api/services/digital-product": {"offer_name": "Playbook"},
    "/api/services/sales-automation": {"vertical": "car_sales"},
    "/api/services/profit-stack-advisor": {"business_name": "Own Store"},
}
READS = ["/observability/snapshot", "/observability/entropy", "/topology", "/topology/cognition", "/topology/entropy"]


@pytest.fixture
def client(sign_in_operator, monkeypatch, tmp_path):
    from backend.contracts.registry import ArtifactRegistry
    from backend.experiments import registry as experiments
    from backend.workspaces import registry as workspaces
    from core.signals import signal_engine

    monkeypatch.setattr(persistence, "STATE_DIR", str(tmp_path))
    monkeypatch.setattr(workspaces, "_registry", None)
    monkeypatch.setattr(experiments, "_experiment_registry", experiments.ExperimentRegistry(ArtifactRegistry(), hydrate=False))
    monkeypatch.setattr(signal_engine, "get", lambda force_refresh=False: [])
    sign_in_operator(app)
    return TestClient(app)


def _workspaces():
    from backend.workspaces.registry import get_workspace_registry

    return get_workspace_registry()


def test_every_route_that_takes_a_workspace_label_is_bound_to_the_verified_one():
    labelled = {path: route for path, route in ROUTES if any(p.name == "workspace" for p in route.dependant.query_params)}
    assert set(labelled) == {*RUNS, *READS, "/api/stack/recommend", "/runtime/sleep/run"}
    for path, route in labelled.items():
        assert any(str(a).split(".")[-1].rstrip("'>") == "WorkspaceAccess" for a in route.endpoint.__annotations__.values()), path


@pytest.mark.parametrize("path", [*RUNS, "/api/stack/recommend", "/runtime/sleep/run"])
def test_a_run_for_another_workspace_is_refused_and_records_nothing(client, tmp_path, path):
    # The other workspace exists, and is refused like one that does not.
    _workspaces().register(ClientWorkspace(workspace_id=OTHER, name="Other"))
    before = sorted(tmp_path.rglob("*"))
    answers = [client.post(path, params={**RUNS.get(path, {}), "workspace": name}) for name in (OTHER, "Other", "nobody")]
    assert [a.status_code for a in answers] == [403] * 3
    assert len({a.text for a in answers}) == 1
    assert sorted(tmp_path.rglob("*")) == before
    assert [w.workspace_id for w in _workspaces().list_all()] == [OTHER]


@pytest.mark.parametrize("path", READS)
def test_a_read_for_another_workspace_is_refused(client, path):
    for name in (OTHER, "default"):
        assert client.get(path, params={"workspace": name}).status_code == 403
    for params in ({}, {"workspace": OWN}):
        answer = client.get(path, params=params)
        assert answer.status_code == 200 and answer.json()["workspace"] == OWN


@pytest.mark.parametrize("path", RUNS)
def test_a_run_is_recorded_for_the_verified_workspace(client, path):
    from backend.experiments.registry import get_experiment_registry

    for params in (RUNS[path], {**RUNS[path], "workspace": OWN}):
        answer = client.post(path, params=params)
        assert answer.status_code == 200, answer.text
        assert get_experiment_registry().get(answer.json()["experiment_id"]).workspace_id == OWN
    assert [w.workspace_id for w in _workspaces().list_all()] == [OWN]


def test_settings_come_from_the_workspace_id_and_never_from_a_matching_name(client, monkeypatch):
    from services.ecommerce_operator import launch_guard

    used = []
    evaluate = launch_guard.evaluate_launch_readiness
    monkeypatch.setattr(launch_guard, "evaluate_launch_readiness", lambda envelope, *, workspace, **kw: used.append(workspace) or evaluate(envelope, workspace=workspace, **kw))

    def run():
        assert client.post("/api/services/ecommerce-operator", params={"product": "Widget"}).status_code == 200
        return used[-1]

    # Another workspace that carries this one's id as its name, with live actions allowed.
    _workspaces().register(ClientWorkspace(workspace_id=OTHER, name=OWN, live_mode_enabled=True, dry_run_default=False))
    first = run()
    assert (first.workspace_id, first.live_mode_enabled, first.dry_run_default) == (OWN, False, True)

    # The verified workspace's own saved settings are used and kept.
    _workspaces().update(ClientWorkspace(workspace_id=OWN, name="Mine", budget_ceiling_per_experiment=25.0))
    assert run().budget_ceiling_per_experiment == 25.0
    assert _workspaces().get(OWN).name == "Mine"


def test_topology_shows_only_the_callers_lineage(client, monkeypatch):
    from backend.runtime.topology import workspace_topology

    seen = []
    monkeypatch.setattr(workspace_topology, "populate_lineage", lambda graph, workspace, **kw: seen.append(workspace))
    assert client.get("/topology").json()["workspace"] == OWN
    assert client.get("/topology/cognition").json()["workspace"] == OWN
    assert set(seen) == {OWN}


def test_a_sleep_run_does_not_change_the_shared_scheduler(client, monkeypatch):
    from backend.runtime.sleep import consolidation_engine, replay_scheduler

    cycles = []

    class Engine:
        def __init__(self, *, workspace, window_hours):
            cycles.append((workspace, window_hours))
            self.workspace = workspace

        def run_cycle(self):
            return {"workspace": self.workspace}

    scheduler = replay_scheduler.ReplayScheduler(workspace="engine", window_hours=24.0, enabled=False)
    monkeypatch.setattr(replay_scheduler, "get_scheduler", lambda: scheduler)
    monkeypatch.setattr(replay_scheduler, "_emit_scheduler_tick", lambda *a: None)
    monkeypatch.setattr(consolidation_engine, "ConsolidationEngine", Engine)

    for params in ({"workspace": OWN, "window_hours": 1.5}, {}):
        assert client.post("/runtime/sleep/run", params=params).status_code == 200
    assert cycles == [(OWN, 1.5), ("engine", 24.0)]
    assert (scheduler.workspace, scheduler.window_hours) == ("engine", 24.0)

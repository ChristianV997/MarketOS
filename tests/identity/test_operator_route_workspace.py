"""Discovery, governance, operations, optimization and deliverables routes serve only the caller's workspace.

Requests go through the production app. The registries are real, on temporary files; every record is synthetic.
"""
from __future__ import annotations

import importlib

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from api.routes import deliverables, discovery, governance, operations, optimization
from backend.api import app

OWN, OTHER = "ws_synthetic", "ws_other"  # OWN is the workspace ``sign_in_operator`` verifies
ROUTERS = (discovery, governance, operations, optimization, deliverables)

# These answer from fixed catalogues or blank templates; no workspace's data is in them.
STATIC = {
    "/api/governance/service-contracts",
    "/api/discovery/source-playbooks", "/api/discovery/source-playbooks/{parser_type}",
    "/api/discovery/connector-stubs", "/api/discovery/connector-stubs/{connector_name}",
    "/api/discovery/import-templates", "/api/discovery/import-templates/{template_id}",
}
ROUTES = [route for module in ROUTERS for route in module.router.routes if isinstance(route, APIRoute)]
FILTERED = sorted(r.path for r in ROUTES if "GET" in r.methods and any(p.name == "workspace_id" for p in r.dependant.query_params))

REGISTRIES = {
    "discovery": ("backend.discovery.discovery_registry", "DiscoveryRegistry"),
    "refinement": ("backend.discovery.refinement_registry", "RefinementRegistry"),
    "calibration": ("backend.discovery.calibration_registry", "CalibrationRegistry"),
    "import": ("backend.discovery.import_registry", "EvidenceImportRegistry"),
    "acquisition": ("backend.discovery.acquisition_registry", "AcquisitionRegistry"),
    "sprint": ("backend.discovery.validation_sprint_registry", "ValidationSprintRegistry"),
    "opportunity": ("backend.discovery.opportunity_registry", "OpportunityRegistry"),
    "governance": ("backend.governance.registry", "GovernanceRegistry"),
    "report": ("backend.organization.report_registry", "ReportRegistry"),
    "operations": ("backend.operations.operations_registry", "OperationsRegistry"),
    "optimization": ("backend.optimization.optimization_registry", "OptimizationRegistry"),
    "deliverable": ("backend.deliverables.registry", "DeliverableRegistry"),
}

# list path, registry, the registry's collection, and the by-id path when there is one
RECORDS = [
    ("/api/discovery/source-calibrations", "calibration", "runs", "/{id}"),
    ("/api/discovery/source-calibration/profiles", "calibration", "profiles", None),
    ("/api/discovery/source-calibration/signals", "calibration", "signals", None),
    ("/api/discovery/acquisition-plans", "acquisition", "plans", "/{id}"),
    ("/api/discovery/gap-analyses", "refinement", "gap_analyses", "/{id}"),
    ("/api/discovery/import-plans", "refinement", "import_plans", "/{id}"),
    ("/api/discovery/comparisons", "refinement", "comparisons", "/{id}"),
    ("/api/discovery/imports", "import", "import_jobs", None),
    ("/api/discovery/source-quality", "import", "source_quality", "/{id}"),
    ("/api/discovery/evidence", "discovery", "evidence", None),
    ("/api/discovery/categories", "discovery", "categories", "/{id}"),
    ("/api/discovery/hypotheses", "discovery", "hypotheses", "/{id}"),
    ("/api/discovery/opportunities", "opportunity", "opportunities", "/{id}"),
    ("/api/discovery/opportunity-pipeline/snapshots", "opportunity", "snapshots", "/{id}"),
    ("/api/discovery/validation-sprints", "sprint", "sprints", "/{id}"),
    ("/api/discovery/validation-scorecards", "sprint", "scorecards", "/{id}"),
    ("/api/governance/proposals", "governance", "proposals", "/{id}"),
    ("/api/governance/reports", "report", "reports", "/{id}"),
    ("/api/governance/portfolio-reports", "report", "portfolio_reports", "/{id}"),
    ("/api/operations/plans", "operations", "plans", "/{id}"),
    ("/api/operations/tasks", "operations", "tasks", "/{id}"),
    ("/api/operations/task-packets", "operations", "packets", "/{id}"),
    ("/api/operations/calendars", "operations", "calendars", "/{id}"),
    ("/api/operations/calendars", "operations", "calendars", "/{id}/ics"),
    ("/api/operations/review-cadences", "operations", "cadences", "/{id}"),
    ("/api/operations/progress-snapshots", "operations", "progress_snapshots", "/{id}"),
    ("/api/optimization/action-sets", "optimization", "action_sets", "/{id}"),
    ("/api/optimization/plans", "optimization", "plans", "/{id}"),
    ("/api/deliverables/packages", "deliverable", "packages", "/{id}"),
    ("/api/deliverables/packages", "deliverable", "packages", "/{id}/markdown"),
    ("/api/deliverables/packages", "deliverable", "packages", "/{id}/html"),
]


class Record:
    """One synthetic record. Its title is in every rendering, so a leak is visible in any response."""

    score, priority_score, sequence_order, status, created_at, name = 1.0, 1.0, 1, "completed", 1.0, "record"

    def __init__(self, record_id: str, workspace_id: str, **fields) -> None:
        self.workspace_id, self.title, self.source_name = workspace_id, f"title-{record_id}", record_id
        self.plan_id = self.report_id = self.portfolio_report_id = self.package_id = self.opportunity_id = record_id
        self.snapshot_id = self.transition_id = self.proposal_id = self.import_id = record_id
        self.metadata = self.provenance = {"workspace_id": workspace_id}
        vars(self).update(fields)

    def to_dict(self) -> dict:
        return {"title": self.title}

    def to_markdown(self) -> str:
        return self.title

    to_html_fragment = to_ics_text = to_markdown


@pytest.fixture
def stores(monkeypatch, tmp_path):
    made = {}
    for name, (module, cls) in REGISTRIES.items():
        module = importlib.import_module(module)
        made[name] = getattr(module, cls)(tmp_path / f"{name}.json")
        monkeypatch.setattr(module, "_singleton", made[name])
    monkeypatch.setenv("OBSIDIAN_VAULT_PATH", str(tmp_path / "vault"))
    return made


@pytest.fixture
def client(sign_in_operator, stores):
    sign_in_operator(app)
    return TestClient(app)


def _seed(stores, store, collection, record_id, workspace, **fields):
    record = Record(record_id, workspace, **fields)
    getattr(stores[store], collection)[record_id] = record
    return record


def test_every_route_is_bound_to_a_workspace_or_listed_as_static():
    def bound(route):
        return any(str(a).split(".")[-1].rstrip("'>") == "WorkspaceAccess" for a in route.endpoint.__annotations__.values())

    assert {r.path for r in ROUTES if not bound(r)} == STATIC


@pytest.mark.parametrize("path", FILTERED)
def test_a_foreign_workspace_filter_is_refused(client, path):
    assert client.get(path, params={"workspace_id": OTHER}).status_code == 403
    assert client.get(path, params={"workspace_id": OWN}).status_code == 200


WRITES = [
    "/api/discovery/source-calibration", "/api/discovery/acquisition-plans/from-import-plan", "/api/discovery/refinement-cycle",
    "/api/discovery/import-refine-compare", "/api/discovery/import-evidence", "/api/discovery/import-and-run",
    "/api/discovery/market-discovery", "/api/discovery/opportunity-pipeline/refresh", "/api/governance/portfolio-report",
    "/api/governance/run-loop", "/api/operations/plans", "/api/optimization/actions/generate", "/api/optimization/portfolio",
    "/api/optimization/scenario", "/api/deliverables/product-validation-sprint",
]


@pytest.mark.parametrize("path", WRITES)
def test_a_write_for_a_foreign_workspace_is_refused_and_stores_nothing(client, stores, path):
    assert client.post(path, json={"workspace_id": OTHER}).status_code == 403
    assert not any(store.path.exists() for store in stores.values())


@pytest.mark.parametrize("workspace", [OTHER, {"workspace_id": OTHER}])
def test_the_governance_loop_refuses_a_foreign_workspace_in_either_form(client, stores, workspace):
    assert client.post("/api/governance/run-loop", json={"workspace": workspace}).status_code == 403
    assert stores["governance"].proposals == {}


@pytest.mark.parametrize(("path", "store", "collection", "detail"), RECORDS)
def test_reads_return_only_the_callers_records(client, stores, path, store, collection, detail):
    _seed(stores, store, collection, "mine", OWN)
    _seed(stores, store, collection, "theirs", OTHER)

    listed = client.get(path)
    assert listed.status_code == 200
    assert "title-mine" in listed.text and "title-theirs" not in listed.text
    # The limit counts the caller's records only.
    assert "title-mine" in client.get(path, params={"limit": 1}).text

    if detail:
        def read(record_id):
            answer = client.get(path + detail.format(id=record_id))
            return answer.status_code, answer.text.replace(record_id, "ID")

        assert "title-ID" in read("mine")[1]
        assert read("theirs") == read("nobody")


def test_children_without_a_workspace_follow_their_parent(client, stores):
    for owner, workspace in (("mine", OWN), ("theirs", OTHER)):
        _seed(stores, "deliverable", "packages", owner, workspace)
        stores["deliverable"].artifacts[owner] = {"package_id": owner, "artifact": Record(owner, workspace, artifact_type="html")}
        _seed(stores, "governance", "proposals", owner, workspace)
        _seed(stores, "governance", "decisions", owner, workspace)
        _seed(stores, "opportunity", "transitions", owner, workspace)
    stores["deliverable"].artifacts["orphan"] = {"package_id": "gone", "artifact": Record("orphan", "", artifact_type="html")}

    assert client.get("/api/deliverables/artifacts").json() == {"artifacts": [{"title": "title-mine"}], "count": 1}
    assert client.get("/api/deliverables/artifacts", params={"package_id": "theirs"}).json()["count"] == 0
    for path in ("/api/governance/proposals/{}/decisions", "/api/discovery/opportunities/{}/transitions"):
        assert "title-mine" in client.get(path.format("mine")).text
        assert "title-theirs" not in client.get(path.format("theirs")).text


@pytest.mark.parametrize(("path", "store", "collection", "body"), [
    ("/api/operations/tasks/{}/status", "operations", "tasks", {"status": "completed"}),
    ("/api/operations/progress-review", "operations", "plans", {"plan_id": "{}"}),
    ("/api/governance/proposals/{}/transition", "governance", "proposals", {"status": "approved"}),
    ("/api/discovery/acquisition-plans/{}/status", "acquisition", "plans", {"status": "completed"}),
    ("/api/discovery/acquisition-plans/from-import-plan", "refinement", "import_plans", {"import_plan_id": "{}"}),
    ("/api/discovery/opportunities/{}/evaluate-gates", "opportunity", "opportunities", {}),
    ("/api/optimization/scenario", "optimization", "action_sets", {"action_set_id": "{}"}),
])
def test_a_write_to_a_foreign_record_answers_as_unknown_and_changes_nothing(client, stores, path, store, collection, body):
    record = _seed(stores, store, collection, "theirs", OTHER)
    before = dict(vars(record))

    def write(record_id):
        answer = client.post(path.format(record_id), json={k: v.replace("{}", record_id) for k, v in body.items()})
        return answer.status_code, answer.text.replace(record_id, "ID")

    assert write("theirs") == write("nobody")
    assert vars(record) == before
    assert not stores[store].path.exists()


def test_engines_treat_a_foreign_reference_as_unknown(client, stores):
    foreign = {
        "discovery_id": ("discovery", "categories"), "hypothesis_run_id": ("discovery", "hypotheses"),
        "optimization_id": ("optimization", "plans"), "sprint_id": ("sprint", "sprints"), "snapshot_id": ("opportunity", "snapshots"),
    }
    for store, collection in foreign.values():
        # Reading any field of these beyond the workspace would fail: Record has none of them.
        _seed(stores, store, collection, "theirs", OTHER)

    ids = dict.fromkeys(foreign, "theirs")
    refreshed = client.post("/api/discovery/opportunity-pipeline/refresh", json=ids).json()
    assert refreshed["status"] == "completed" and refreshed["opportunities"] == []
    assert client.post("/api/discovery/refinement-cycle", json={**ids, "create_templates": False}).json()["gap_analysis"]["workspace_id"] == OWN
    plan = client.post("/api/operations/plans", json=ids).json()["plan"]
    assert plan["workspace_id"] == OWN and "theirs" not in str(plan)
    package = client.post("/api/deliverables/product-validation-sprint", json=ids).json()
    assert package["status"] == "blocked" and "theirs" not in str(package)


def test_two_workspaces_importing_the_same_file_keep_separate_evidence(stores):
    from backend.discovery.market_discovery_runner import run_market_discovery

    path = "tests/fixtures/evidence_imports/supplier_catalog_sample.csv"
    for workspace in (OWN, OTHER, OWN):
        run_market_discovery(workspace, import_paths=[path], parser_type_by_path={path: "supplier_catalog_csv"}, source_name_by_path={path: "catalog"}, import_only=True)

    for name in ("discovery", "import"):  # the same after a restart
        stores[name] = type(stores[name])(stores[name].path)
    assert stores["import"].load_error is None

    def evidence(workspace):
        return {r.evidence_id for r in stores["discovery"].list_evidence(workspace_id=workspace, include_unlabelled=False)}

    assert evidence(OWN) and evidence(OWN) == evidence(OTHER)
    for workspace in (OWN, OTHER):
        assert stores["import"].get_source_quality("catalog", workspace).metadata["workspace_id"] == workspace


def test_market_discovery_reads_and_labels_only_its_own_evidence(stores):
    from backend.discovery.market_discovery_runner import run_market_discovery

    seed = "tests/fixtures/market_evidence_seed.json"
    run_market_discovery(OTHER, dataset_paths=[seed], run_validation_services=False, refresh_pipeline=False)
    assert {r.provenance["workspace_id"] for r in stores["discovery"].evidence.values()} == {OTHER}

    blocked = run_market_discovery(OWN, run_validation_services=False, refresh_pipeline=False)
    assert blocked["status"] == "blocked" and "no_local_or_persisted_evidence" in blocked["warnings"]
    again = run_market_discovery(OTHER, run_validation_services=False, refresh_pipeline=False)
    assert again["status"] == "completed"

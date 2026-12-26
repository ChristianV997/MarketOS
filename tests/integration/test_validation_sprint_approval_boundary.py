"""The offline approval ledger cannot authorize the stateful sprint runner."""

import pytest

from backend.discovery import validation_sprint_runner as runner


@pytest.mark.parametrize("claim", [False, True, 1, "approved", {"status": "approved"}])
def test_caller_claim_cannot_authorize_execution(monkeypatch, claim):
    def forbidden(*args, **kwargs):
        pytest.fail("blocked sprint reached execution or registry access")

    monkeypatch.setattr(runner, "select_validation_targets", forbidden)
    monkeypatch.setattr(runner, "get_validation_sprint_registry", forbidden)
    monkeypatch.setattr(runner, "run_planner_executor_reviewer", forbidden)
    result = runner.run_validation_sprint("workspace-test", authorized=claim)
    assert result["status"] == "blocked"
    assert result["execution_authorized"] is False
    assert result["blocked_reasons"] == ["execution_not_authorized"]
    assert result["sprint"] is None


def test_offline_ledger_simulation_cannot_enable_execution(monkeypatch):
    from evaluation.companyos import approval_ledger

    def forbidden(*args, **kwargs):
        pytest.fail("offline simulation reached execution")

    simulation = approval_ledger.simulate_action("workflow_resume")
    assert simulation.request.status == "simulated"
    assert simulation.can_be_approved_now is False
    monkeypatch.setattr(runner, "select_validation_targets", forbidden)
    result = runner.run_validation_sprint("workspace-test", authorized=simulation)
    assert result["status"] == "blocked"
    assert result["execution_authorized"] is False


def test_api_cannot_supply_execution_authority(monkeypatch):
    from api.routes import discovery

    def forbidden(*args, **kwargs):
        pytest.fail("API request reached execution")

    monkeypatch.setattr(runner, "select_validation_targets", forbidden)
    result = discovery.validation_sprints_create({
        "workspace_id": "workspace-test", "authorized": True,
        "approval_id": "synthetic", "opportunity_ids": ["candidate-test"],
    })
    assert result["status"] == "blocked"
    assert result["execution_authorized"] is False


def test_cockpit_does_not_report_a_blocked_sprint_as_completed(monkeypatch, tmp_path):
    """An approved cockpit action cannot turn the blocked runner into a success."""
    from backend.execution_cockpit import approval, executor
    from backend.execution_cockpit.cockpit_models import CockpitAction
    from backend.execution_cockpit.cockpit_registry import CockpitRegistry
    from backend.operations import operations_runner

    registry = CockpitRegistry(tmp_path / "cockpit.json")
    monkeypatch.setattr(executor, "get_cockpit_registry", lambda: registry)
    monkeypatch.setattr(approval, "get_cockpit_registry", lambda: registry)
    task_updates = []
    monkeypatch.setattr(operations_runner, "update_task_status", lambda *a, **k: task_updates.append(a))
    action = CockpitAction(
        "sprint-action", "workspace-test", "run_validation_sprint", "Sprint", "dry run",
        source_task_id="task-test", safe_payload={"workspace_id": "workspace-test"},
    )
    registry.register_action(action)
    pending = approval.create_pending_approval(action)
    approval.decide_approval(pending.approval_id, "approved", "ok")

    result = executor.execute_cockpit_action("sprint-action", pending.approval_id)

    assert result["status"] == "blocked"
    assert result["execution"]["blocked_reasons"] == ["execution_not_authorized"]
    assert result["action"]["status"] == "blocked"
    assert task_updates == []

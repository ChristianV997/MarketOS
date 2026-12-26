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

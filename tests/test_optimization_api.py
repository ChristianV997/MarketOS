from api.routes.optimization import generate, latest, portfolio, scenario
from backend.identity.workspaces import WorkspaceAccess

OPERATOR = WorkspaceAccess("https://issuer.test", "synthetic-operator", "optimization-api-test", "internal", "synthetic", "internal_operator")


def test_optimization_api_returns_safe_json_structures():
    generated = generate({"workspace_id": "optimization-api-test", "max_actions": 5}, OPERATOR)
    assert generated["simulated_only"] is True
    assert len(generated["action_set"]["actions"]) <= 5
    plan = portfolio({"workspace_id": "optimization-api-test", "constraints": [{"constraint_id": "c", "budget": 0, "hours": 2, "max_actions": 2, "objective": "maximize_information_gain"}]}, OPERATOR)
    assert plan["simulated_only"] is True
    assert scenario({"workspace_id": "optimization-api-test", "constraint": {"constraint_id": "c2", "budget": 0, "hours": 1, "max_actions": 1}}, OPERATOR)["simulated_only"] is True
    assert latest(None, OPERATOR)["plan"]

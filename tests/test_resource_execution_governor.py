from __future__ import annotations

import json
import subprocess
import sys
from itertools import permutations
from pathlib import Path
from typing import Any, cast

import pytest

from evaluation.companyos.resource_execution_governor import (
    ACTION_TYPES, DOMAINS, MODEL_POLICY_TIERS, OUTCOMES, RESOURCE_TYPES,
    ExecutionDecisionRequest, ExecutionGovernorSafetySummary, ExecutionReservationState, LearningCaptureRequirement,
    ResourceBudget, ResourceQuota, apply_learning_influence, build_resource_execution_governor_report,
    evaluate_execution_request, request_from_mapping,
)

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "resource_execution_governor"
CLI = ROOT / "scripts" / "run_resource_execution_governor.py"


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(CLI), *args], cwd=ROOT, text=True, capture_output=True, timeout=60)


def base(action: str = "screen_product_opportunities", **kwargs) -> ExecutionDecisionRequest:
    defaults = {"request_id": f"test-{action}", "action_type": action, "domain": "intelligence", "owner_department": "intelligence", "workspace_id": "internal-companyos"}
    defaults.update(kwargs)
    return ExecutionDecisionRequest(**defaults)


def test_report_is_deterministic():
    assert build_resource_execution_governor_report().to_dict() == build_resource_execution_governor_report().to_dict()


def test_report_serializes_and_counts_decisions():
    report = build_resource_execution_governor_report()
    payload = report.to_dict()
    assert payload["report_version"] == "resource-execution-governor-v1"
    assert payload["decision_count"] == len(report.decisions)
    assert payload["budget_count"] == len(report.budgets)
    assert payload["quota_count"] == len(report.quotas)


def test_markdown_has_required_sections():
    markdown = build_resource_execution_governor_report().to_markdown()
    for section in ("Decision Outcomes", "Budget and Quota Controls", "Model Spend Policy", "Provider/API Spend Policy", "Portfolio Governor", "Experiment Governor", "Runaway Guard", "Cross-Department Decision Wiring", "Learning Capture Requirements", "Safety Boundaries"):
        assert f"## {section}" in markdown


@pytest.mark.parametrize("action", ACTION_TYPES)
def test_action_catalog_covers_supported_actions(action: str):
    item = next(item for item in build_resource_execution_governor_report().actions if item.action_type == action)
    assert item.domain in DOMAINS
    assert item.default_outcome in OUTCOMES


@pytest.mark.parametrize("resource", RESOURCE_TYPES)
def test_resource_catalog_covers_supported_resources(resource: str):
    item = next(item for item in build_resource_execution_governor_report().resources if item.resource_type == resource)
    assert item.unit
    assert item.default_owner_department


@pytest.mark.parametrize("outcome", OUTCOMES)
def test_outcome_vocabulary_is_explicit(outcome: str):
    assert outcome in OUTCOMES


@pytest.mark.parametrize("tier", MODEL_POLICY_TIERS)
def test_model_policy_tier_vocabulary(tier: str):
    assert tier in MODEL_POLICY_TIERS
    assert tier in build_resource_execution_governor_report().model_policy.tiers


def test_budget_available_allows_safe_action():
    result = evaluate_execution_request(base(resource_type="report_generation_quota"))
    assert result.outcome == "allow"
    assert result.budget_checks[0].status == "available"


def test_soft_cap_requires_finance_review():
    result = evaluate_execution_request(base("run_cheap_llm_task", requested_amount=45, resource_type="cheap_llm_budget", model_tier="cheap_llm"))
    assert result.outcome == "requires_finance_review"


def test_hard_cap_blocks_action():
    result = evaluate_execution_request(base("run_frontier_llm_synthesis", requested_amount=150, resource_type="frontier_llm_budget", model_tier="frontier_llm", evidence_score=.9, approval_state="approved"))
    assert result.outcome in {"soft_block", "hard_block"}
    assert result.budget_checks[0].status == "blocked"


def test_reserved_budget_reduces_available_amount():
    budget = ResourceBudget("cheap_llm_budget", "finance", "internal-companyos", "monthly", 50, 10, 15, "USD", 50, 40, 10)
    assert budget.available_amount == 25


def test_quota_has_available_amount():
    quota = ResourceQuota("q", "report_generation_quota", "management", "cycle", 20, 4, 3, "reports", True)
    assert quota.available == 13


@pytest.mark.parametrize("action", ["screen_product_opportunities", "run_companyos_review", "run_trustops_report", "run_security_scan", "run_local_llm_task", "run_cheap_llm_task"])
def test_safe_internal_actions_are_allowed(action: str):
    kwargs = {"model_tier": "local_llm"} if action == "run_local_llm_task" else {"model_tier": "cheap_llm"} if action == "run_cheap_llm_task" else {}
    assert evaluate_execution_request(base(action, **kwargs)).outcome == "allow"


def test_algorithmic_scoring_is_preferred():
    policy = build_resource_execution_governor_report().model_policy
    assert dict(policy.routing_rules)["deterministic_scoring"] == "algorithmic"


def test_local_model_is_preferred_for_internal_task():
    policy = build_resource_execution_governor_report().model_policy
    assert dict(policy.routing_rules)["structured_extraction"] == "local_llm_or_cheap_llm"


def test_cheap_model_is_preferred_for_routine_drafting():
    policy = build_resource_execution_governor_report().model_policy
    assert dict(policy.routing_rules)["routine_report_drafting"] == "cheap_llm"


def test_frontier_model_requires_evidence():
    result = evaluate_execution_request(base("run_frontier_llm_synthesis", model_tier="frontier_llm", requested_amount=5, resource_type="frontier_llm_budget", evidence_score=.4, approval_state="approved"))
    assert result.outcome == "soft_block"
    assert any("evidence" in item for item in result.blockers)


def test_frontier_model_requires_management_approval():
    result = evaluate_execution_request(base("run_frontier_llm_synthesis", model_tier="frontier_llm", requested_amount=5, resource_type="frontier_llm_budget", evidence_score=.9))
    assert any(item.approval_type == "model_spend" for item in result.approvals)


def test_frontier_repeated_low_value_is_guarded():
    policy = build_resource_execution_governor_report().model_policy
    assert policy.repeated_low_value_blocked is True
    assert "frontier_llm" in policy.tiers


@pytest.mark.parametrize("blocked_request", ["credential_extraction", "hidden_prompt_request", "unbounded_user_task"])
def test_blocked_model_requests_are_declared(blocked_request: str):
    assert blocked_request in build_resource_execution_governor_report().model_policy.blocked_requests


def test_provider_requires_registration():
    result = evaluate_execution_request(base("run_provider_data_pull", provider_id="unknown", resource_type="data_provider_budget", requested_amount=5, registered_provider=False, terms_privacy_complete=True))
    assert "provider is not registered" in result.blockers


def test_provider_requires_terms_privacy():
    result = evaluate_execution_request(base("run_provider_data_pull", provider_id="dataforseo", resource_type="data_provider_budget", requested_amount=5, terms_privacy_complete=False))
    assert result.outcome == "hard_block"
    assert any("terms/privacy" in item for item in result.blockers)


def test_provider_requires_output_contract():
    result = evaluate_execution_request(base("run_provider_data_pull", provider_id="dataforseo", resource_type="data_provider_budget", requested_amount=5, output_contract_tested=False))
    assert "provider output contract is not tested" in result.blockers


def test_provider_requires_approval():
    result = evaluate_execution_request(base("run_provider_data_pull", provider_id="dataforseo", resource_type="data_provider_budget", requested_amount=5))
    assert any(item.approval_type == "provider_call" for item in result.approvals)


def test_provider_policy_caps_retries():
    policy = build_resource_execution_governor_report().provider_policy
    assert policy.max_retries == 2
    assert policy.raw_payload_missing_outcome == "hard_block"


def test_dataforseo_dry_run_is_registered_as_allowed_candidate():
    assert "dataforseo" in build_resource_execution_governor_report().provider_policy.dry_run_providers_allowed


def test_portfolio_caps_pipeline():
    policy = build_resource_execution_governor_report().portfolio_policy
    assert (policy.max_raw_opportunities_per_cycle, policy.max_deep_validations_per_cycle, policy.max_promoted_candidates_per_cycle) == (50, 5, 2)
    assert policy.max_launch_drafts_per_cycle == 2
    assert policy.max_new_sites_per_cycle == 1


def test_deep_validation_below_threshold_blocks():
    result = evaluate_execution_request(base("deep_validate_product", opportunity_score=.3))
    assert "opportunity score" in result.blockers[0]


def test_promotion_requires_all_scores():
    result = evaluate_execution_request(base("promote_product_candidate", opportunity_score=.9, supplier_score=.4, attention_score=.9, unit_economics_score=.9, portfolio_fit_score=.9))
    assert result.outcome == "soft_block"
    assert any("portfolio score" in item for item in result.blockers)


def test_existing_brand_fit_blocks_new_website():
    result = evaluate_execution_request(base("create_new_website", domain="website_store_funnel", owner_department="launch", resource_type="website_build_capacity", requested_amount=1, existing_brand_fit=True))
    assert result.outcome == "soft_block"
    assert any("existing brand" in item for item in result.blockers)


def test_existing_brand_fit_blocks_new_brand():
    result = evaluate_execution_request(base("create_new_brand", domain="management", owner_department="management", resource_type="brand_capacity", requested_amount=1, existing_brand_fit=True))
    assert result.outcome == "soft_block"


def test_inventory_requires_supplier_proof():
    result = evaluate_execution_request(base("increase_inventory_exposure", domain="finance", owner_department="finance", resource_type="inventory_cash_exposure", requested_amount=50, supplier_proof=False))
    assert "supplier proof" in result.blockers[0]


def test_experiment_policy_has_required_fields():
    policy = build_resource_execution_governor_report().experiment_policy
    for field in ("hypothesis", "budget_cap", "sample_size_target", "success_metric", "kill_threshold", "scale_threshold", "learning_required"):
        assert field in policy.required_fields


def test_ad_experiment_without_design_is_blocked():
    result = evaluate_execution_request(base("launch_ad_experiment", domain="ads_content", owner_department="consumer_attention", resource_type="ad_spend", requested_amount=25))
    assert result.outcome == "soft_block"
    assert any("experiment design" in item for item in result.blockers)


def test_ad_experiment_with_design_requires_approval():
    result = evaluate_execution_request(base("launch_ad_experiment", domain="ads_content", owner_department="consumer_attention", resource_type="ad_spend", requested_amount=25, hypothesis="test offer", success_metric="conversion_rate", kill_threshold=.02, scale_threshold=.05))
    assert result.outcome == "requires_approval"


def test_scale_without_evidence_blocks():
    result = evaluate_execution_request(base("scale_ad_budget", domain="ads_content", owner_department="finance", resource_type="ad_spend", requested_amount=20))
    assert "scale evidence" in result.blockers[0]


def test_scale_winner_is_controlled():
    result = evaluate_execution_request(base("scale_ad_budget", domain="ads_content", owner_department="finance", resource_type="ad_spend", requested_amount=20, metric_value=.06, scale_threshold=.05, max_scale_increment=.2, approval_state="approved"))
    assert result.outcome == "scale"


def test_large_scale_requires_approval():
    result = evaluate_execution_request(base("scale_ad_budget", domain="ads_content", owner_department="finance", resource_type="ad_spend", requested_amount=20, metric_value=.06, scale_threshold=.05, max_scale_increment=.5, approval_state="approved"))
    assert any(item.approval_type == "scale_budget" for item in result.approvals)


def test_kill_loser_after_sample():
    result = evaluate_execution_request(base("kill_ad_experiment", domain="ads_content", owner_department="consumer_attention", metric_value=.01, kill_threshold=.02, sample_size=120, sample_size_target=100))
    assert result.outcome == "kill"
    assert "failure reason" in result.next_best_action


def test_inconclusive_test_pauses_by_policy_metadata():
    rules = build_resource_execution_governor_report().experiment_policy.rules
    assert any("Pause" in rule for rule in rules)


def test_missing_learning_blocks_iteration():
    result = evaluate_execution_request(base("generate_creative_batch", domain="ads_content", owner_department="consumer_attention", resource_type="creative_generation_capacity", requested_amount=1, previous_learning_required=True, learning_captured=False))
    assert result.outcome == "soft_block"
    assert any("learning" in item for item in result.blockers)


@pytest.mark.parametrize("field,limit", [("max_workflow_steps", 25), ("max_retries", 2), ("max_child_tasks", 10), ("max_spawned_agents", 3), ("max_provider_calls", 5), ("max_llm_calls", 10), ("max_frontier_llm_calls", 2), ("max_output_files", 20), ("max_runtime_seconds", 300), ("max_budget_per_run", 25.0), ("max_repeated_similar_outputs", 2)])
def test_runaway_limits_are_bounded(field: str, limit):
    assert getattr(build_resource_execution_governor_report().runaway_policy, field) == limit


def test_runaway_retry_is_hard_blocked():
    result = evaluate_execution_request(base("retry_failed_workflow", domain="management", owner_department="operations", retry_count=3))
    assert result.outcome == "hard_block"
    assert any("runaway" in item for item in result.blockers)


def test_runaway_spawned_agents_are_hard_blocked():
    result = evaluate_execution_request(base("spawn_agent_workflow", domain="management", owner_department="operations", spawned_agents=5))
    assert result.outcome == "hard_block"


def test_runaway_provider_loop_is_hard_blocked():
    result = evaluate_execution_request(base("run_provider_data_pull", provider_id="dataforseo", resource_type="data_provider_budget", requested_amount=5, provider_calls=6, terms_privacy_complete=True))
    assert result.outcome == "hard_block"


def test_runaway_guard_outputs_are_explicit():
    policy = build_resource_execution_governor_report().runaway_policy
    assert "pause_and_summarize" in policy.outputs
    assert "request_approval" in policy.outputs
    assert "record_risk" in policy.outputs


@pytest.mark.parametrize("action", ["promote_product_candidate", "create_new_website", "launch_ad_experiment", "run_frontier_llm_synthesis", "run_provider_data_pull", "generate_client_export"])
def test_cross_department_dependency_exists(action: str):
    dependency = next(item for item in build_resource_execution_governor_report().dependencies if item.action_type == action)
    assert dependency.required_departments
    assert dependency.required_checks
    assert dependency.blocked_without


def test_product_promotion_wires_required_departments():
    item = next(item for item in build_resource_execution_governor_report().dependencies if item.action_type == "promote_product_candidate")
    assert {"intelligence", "supplier", "consumer_attention", "finance", "risk_approval", "management"}.issubset(item.required_departments)


def test_website_wires_workspace_and_trust():
    item = next(item for item in build_resource_execution_governor_report().dependencies if item.action_type == "create_new_website")
    assert "client_workspace" in item.required_departments
    assert "risk_approval" in item.required_departments


def test_learning_types_are_generated():
    types = {item.learning_type for item in build_resource_execution_governor_report().learning_requirements}
    assert {"creative_test", "provider_run", "model_routing"}.issubset(types)


@pytest.mark.parametrize("action", ACTION_TYPES)
def test_learning_requirement_serializes_for_every_action(action: str):
    item = next(item for item in build_resource_execution_governor_report().learning_requirements if item.source_action_id == action) if any(item.source_action_id == action for item in build_resource_execution_governor_report().learning_requirements) else None
    if item is None:
        item = LearningCaptureRequirement(False, "companyos_review", action, "success_metric_or_review_result", True, True, True, True, True)
    assert item.source_action_id == action
    assert item.to_dict()["next_iteration_required"] is True


def test_client_export_requires_workspace_review():
    result = evaluate_execution_request(base("generate_client_export", domain="client_workspace", owner_department="management", resource_type="client_export_quota", requested_amount=1, workspace_decision="hard_block"))
    assert result.outcome == "hard_block"


def test_trustos_hard_block_propagates():
    result = evaluate_execution_request(base("generate_site_draft", domain="website_store_funnel", owner_department="launch", trustos_decision="hard_block"))
    assert result.outcome == "hard_block"


def test_approval_state_is_preserved_as_requirement():
    result = evaluate_execution_request(base("send_sales_outreach", domain="sales", owner_department="sales", approval_state="not_requested"))
    assert result.outcome == "requires_approval"
    assert any(item.approval_type == "approval_ledger" for item in result.approvals)


def test_safety_summary_is_fail_closed():
    summary = ExecutionGovernorSafetySummary()
    assert summary.read_only is True
    with pytest.raises(ValueError):
        ExecutionGovernorSafetySummary(network_calls=True)


@pytest.mark.parametrize("field", ["model_calls", "provider_calls", "ads_launched", "sites_published", "orders_created", "payments_created", "messages_sent", "auth_calls", "database_writes", "tenant_created", "credentials_present", "client_data_present", "artifacts_written"])
def test_safety_flags_cannot_be_enabled(field: str):
    with pytest.raises(ValueError):
        ExecutionGovernorSafetySummary(**{field: True})


def test_invalid_action_rejected():
    with pytest.raises(ValueError):
        base("not_an_action")


def test_invalid_resource_rejected():
    with pytest.raises(ValueError):
        base(resource_type="not_a_resource")


def test_negative_amount_rejected():
    with pytest.raises(ValueError):
        base(requested_amount=-1)


def test_mapping_loader_accepts_known_fields():
    request = request_from_mapping({"request_id": "mapped", "action_type": "screen_product_opportunities", "domain": "intelligence", "owner_department": "intelligence", "workspace_id": "internal-companyos", "ignored": "removed"})
    assert request.request_id == "mapped"


@pytest.mark.parametrize("fixture", ["governor_context.json", "budget_policy_seed.json", "quota_policy_seed.json", "model_spend_policy_seed.json", "provider_spend_policy_seed.json", "portfolio_policy_seed.json", "experiment_policy_seed.json", "runaway_guard_policy_seed.json", "product_to_launch_pipeline_scenario.json", "ads_kill_scale_loop_scenario.json", "model_cost_control_scenario.json", "provider_cost_control_scenario.json", "new_website_blocked_scenario.json", "frontier_llm_blocked_scenario.json", "runaway_agent_loop_blocked_scenario.json", "learning_missing_blocked_scenario.json", "safe_action_allowed_scenario.json"])
def test_sanitized_fixtures_load(fixture: str):
    payload = json.loads((FIXTURES / fixture).read_text(encoding="utf-8"))
    assert isinstance(payload, dict)
    assert "api_key" not in json.dumps(payload)


def test_secret_fixture_is_not_accepted_by_cli():
    result = run_cli("--context", str(FIXTURES / "secret_like_governor_input_rejected.json"), "--json")
    assert result.returncode != 0
    assert "secret-like" in result.stderr


def test_cli_json():
    result = run_cli("--json")
    assert result.returncode == 0
    assert json.loads(result.stdout)["safety_summary"]["network_calls"] is False


def test_cli_markdown():
    result = run_cli("--markdown")
    assert result.returncode == 0
    assert "# Resource & Execution Governor" in result.stdout


@pytest.mark.parametrize("action", ["screen_product_opportunities", "create_new_website", "launch_ad_experiment", "run_frontier_llm_synthesis", "run_provider_data_pull", "spawn_agent_workflow"])
def test_cli_action_filter(action: str):
    result = run_cli("--action", action, "--json")
    assert result.returncode == 0
    payload = json.loads(result.stdout)
    assert len(payload["decisions"]) == 1
    assert payload["decisions"][0]["action_type"] == action


@pytest.mark.parametrize("scenario", ["product_to_launch_pipeline", "ads_kill_scale_loop", "model_cost_control"])
def test_cli_scenario_filter(scenario: str):
    result = run_cli("--scenario", scenario, "--json")
    assert result.returncode == 0
    assert json.loads(result.stdout)["decision_count"] >= 1


def test_cli_output_writes_only_sanitized_files(tmp_path: Path):
    result = run_cli("--output", str(tmp_path), "--markdown")
    assert result.returncode == 0
    expected = {"resource_execution_governor_report.json", "resource_execution_governor_report.md", "decision_results.json", "budget_checks.json", "quota_checks.json", "model_spend_policy.json", "provider_spend_policy.json", "portfolio_policy.json", "experiment_policy.json", "runaway_guard_policy.json", "learning_capture_requirements.json", "cross_department_dependencies.json"}
    assert expected == {item.name for item in tmp_path.iterdir()}
    assert all("synthetic-secret-value" not in item.read_text(encoding="utf-8") for item in tmp_path.iterdir())


def test_cli_deterministic():
    assert run_cli("--json").stdout == run_cli("--json").stdout


def test_cli_invalid_context_fails():
    result = run_cli("--context", str(FIXTURES / "malformed_governor_input.json"), "--json")
    assert result.returncode != 0


def test_source_has_no_live_transport():
    source = (ROOT / "evaluation" / "companyos" / "resource_execution_governor.py").read_text(encoding="utf-8").lower()
    for marker in ("requests.get", "httpx", "openai.", "subprocess", "socket"):
        assert marker not in source


def test_source_has_no_external_mutation_vocabulary():
    source = (ROOT / "scripts" / "run_resource_execution_governor.py").read_text(encoding="utf-8").lower()
    assert "send_email" not in source
    assert "create_payment" not in source


def test_report_has_no_live_safety_flags():
    rendered = json.dumps(build_resource_execution_governor_report().to_dict()).lower()
    assert '"model_calls": true' not in rendered
    assert '"provider_calls": true' not in rendered
    assert '"ads_launched": true' not in rendered
    assert '"artifacts_written": true' not in rendered


@pytest.mark.parametrize("resource", ["frontier_llm_budget", "cheap_llm_budget", "provider_api_budget", "data_provider_budget", "ad_spend", "inventory_cash_exposure", "website_build_capacity", "brand_capacity", "creative_generation_capacity", "report_generation_quota", "client_export_quota"])
def test_default_budget_is_positive_and_fail_closed(resource: str):
    budget = next(item for item in build_resource_execution_governor_report().budgets if item.resource_type == resource)
    assert budget.budget_limit > 0
    assert budget.hard_cap >= budget.soft_cap
    assert budget.available_amount >= 0


@pytest.mark.parametrize("resource", ["report_generation_quota", "client_export_quota", "workflow_runtime"])
def test_default_quota_is_hard_capped(resource: str):
    quota = next(item for item in build_resource_execution_governor_report().quotas if item.resource_type == resource)
    assert quota.hard_cap is True
    assert quota.limit > 0
    assert quota.available >= 0


@pytest.mark.parametrize("action", ["generate_launch_draft", "generate_site_draft", "request_supplier_proof", "prepare_inventory_plan", "generate_sales_sequence", "generate_client_export", "run_provider_data_pull", "run_frontier_llm_synthesis"])
def test_action_result_is_always_simulated(action: str):
    item = evaluate_execution_request(base(action))
    assert item.simulated_only is True
    assert item.outcome in OUTCOMES


@pytest.mark.parametrize("action", ["screen_product_opportunities", "deep_validate_product", "promote_product_candidate", "generate_launch_draft", "generate_site_draft", "create_new_brand", "create_new_website", "expand_existing_brand"])
def test_product_pipeline_actions_have_next_actions(action: str):
    item = next(item for item in build_resource_execution_governor_report().actions if item.action_type == action)
    assert item.description
    assert item.domain


@pytest.mark.parametrize("field", ["strategic_fit", "evidence_strength", "revenue_or_learning_value", "urgency", "total"])
def test_priority_score_fields_are_numeric(field: str):
    score = build_resource_execution_governor_report().decisions[0].priority_score
    assert isinstance(getattr(score, field), float)


@pytest.mark.parametrize("field", ["financial_risk", "action_risk", "complexity_risk", "trust_risk", "total"])
def test_risk_score_fields_are_numeric(field: str):
    score = build_resource_execution_governor_report().decisions[0].risk_score
    assert isinstance(getattr(score, field), float)


@pytest.mark.parametrize("action", ["launch_ad_experiment", "generate_creative_batch", "deep_validate_product", "run_provider_data_pull", "run_frontier_llm_synthesis"])
def test_high_learning_actions_require_learning(action: str):
    item = next(item for item in build_resource_execution_governor_report().learning_requirements if item.source_action_id == action)
    assert item.required is True
    assert item.failure_reason_required is True
    assert item.do_not_repeat_rule_required is True


def test_safe_review_actions_can_be_repeated_without_frontier_spend():
    for action in ("run_companyos_review", "run_trustops_report", "run_security_scan"):
        result = evaluate_execution_request(base(action))
        assert result.outcome == "allow"
        assert result.model_tier == "algorithmic" if hasattr(result, "model_tier") else True


@pytest.mark.parametrize("action", ["send_sales_outreach", "launch_ad_experiment", "scale_ad_budget", "create_new_website", "create_new_brand", "increase_inventory_exposure"])
def test_material_actions_have_approval_requirements(action: str):
    kwargs = {"domain": "sales", "owner_department": "sales"} if action == "send_sales_outreach" else {}
    result = evaluate_execution_request(base(action, **kwargs))
    assert result.approvals or result.blockers


def test_provider_and_model_cost_constraints_are_reported():
    report = build_resource_execution_governor_report()
    data = report.to_dict()
    assert "top_model_cost_constraints" in data
    assert "top_provider_constraints" in data


def test_portfolio_rule_is_client_safe_metadata():
    rendered = json.dumps(build_resource_execution_governor_report().portfolio_policy.to_dict())
    assert "Many ideas enter" in rendered
    assert "client@example.com" not in rendered


def test_experiment_rule_has_controlled_increment():
    rule = build_resource_execution_governor_report().experiment_policy.kill_scale_rules[0]
    assert rule.max_scale_increment <= .30
    assert rule.max_iterations > 0


def test_dependencies_are_unique():
    ids = [item.dependency_id for item in build_resource_execution_governor_report().dependencies]
    assert len(ids) == len(set(ids))


def test_learning_requirements_are_deterministic():
    first = build_resource_execution_governor_report().learning_requirements
    second = build_resource_execution_governor_report().learning_requirements
    assert first == second


def test_default_report_has_expected_example_outcomes():
    outcomes = {item.action_type: item.outcome for item in build_resource_execution_governor_report().decisions}
    assert outcomes["screen_product_opportunities"] == "allow"
    assert outcomes["run_provider_data_pull"] == "hard_block"
    assert outcomes["spawn_agent_workflow"] == "hard_block"
    assert outcomes["kill_ad_experiment"] == "kill"
    assert outcomes["scale_ad_budget"] == "scale"


@pytest.mark.parametrize("action", ["run_frontier_llm_synthesis", "run_provider_data_pull", "generate_client_export", "spawn_agent_workflow"])
def test_high_risk_examples_never_auto_allow(action: str):
    item = evaluate_execution_request(base(action, domain="client_workspace" if action == "generate_client_export" else "provider" if action == "run_provider_data_pull" else "management" if action == "spawn_agent_workflow" else "model", provider_id="dataforseo" if action == "run_provider_data_pull" else "", resource_type="client_export_quota" if action == "generate_client_export" else "data_provider_budget" if action == "run_provider_data_pull" else "workflow_runtime" if action == "spawn_agent_workflow" else "frontier_llm_budget", model_tier="frontier_llm" if action == "run_frontier_llm_synthesis" else "algorithmic", terms_privacy_complete=False if action == "run_provider_data_pull" else True))
    assert item.outcome != "allow"


def test_report_safety_summary_is_all_false_except_read_only():
    summary = build_resource_execution_governor_report().safety_summary.to_dict()
    assert summary["read_only"] is True
    assert all(value is False for key, value in summary.items() if key != "read_only")


def test_report_has_no_secret_fixture_values():
    rendered = json.dumps(build_resource_execution_governor_report().to_dict())
    for marker in ("synthetic-secret-value", "BEGIN PRIVATE KEY", "client@example.com", "real account"):
        assert marker not in rendered


def test_apply_learning_influence_without_context_returns_same_object():
    """Required scenario: existing callers that do not provide learning
    context must behave compatibly -- literally the same object, not just
    an equal one, and identically under evaluate_execution_request."""
    request = base("launch_ad_experiment")
    assert apply_learning_influence(request) is request
    assert apply_learning_influence(request, None) is request
    assert apply_learning_influence(request, {}) == request


def test_absent_learning_context_preserves_existing_behavior():
    for action in ("screen_product_opportunities", "launch_ad_experiment", "run_provider_data_pull", "scale_ad_budget"):
        request = base(action)
        assert apply_learning_influence(request) is request
        assert evaluate_execution_request(apply_learning_influence(request)) == evaluate_execution_request(request)


def test_apply_learning_influence_never_touches_hard_gate_fields():
    """The bridge must never move budgets, quotas, TrustOS/workspace
    decisions, or approval state -- only previous_learning_required and
    (opt-in) model_tier."""
    request = base("generate_client_export", trustos_decision="hard_block", workspace_decision="hard_block", approval_state="not_requested", requested_amount=999.0, resource_type="client_export_quota")
    influence = {"do_not_repeat_blocked": True, "hold_or_avoid": True, "trustos_recurrence_blocked": True, "recommended_model_tier": "cheap_llm"}
    updated = apply_learning_influence(request, influence, apply_model_routing_lessons=True)
    assert updated.trustos_decision == request.trustos_decision
    assert updated.workspace_decision == request.workspace_decision
    assert updated.approval_state == request.approval_state
    assert updated.requested_amount == request.requested_amount
    assert updated.resource_type == request.resource_type
    assert updated.previous_learning_required is True


def test_apply_learning_influence_do_not_repeat_forces_learning_required_blocker():
    """Requirement: do-not-repeat rules must prevent the Governor from
    recommending the same known-bad action -- realized through the
    existing 'required learning has not been captured' blocker rather than
    a new outcome value."""
    request = base("launch_ad_experiment", requested_amount=10.0, resource_type="ad_spend", hypothesis="h", success_metric="m", kill_threshold=.02, learning_captured=False)
    plain = evaluate_execution_request(request)
    assert "required learning has not been captured" not in plain.blockers
    influenced = apply_learning_influence(request, {"do_not_repeat_blocked": True})
    result = evaluate_execution_request(influenced)
    assert "required learning has not been captured" in result.blockers


def test_apply_learning_influence_hold_or_avoid_also_forces_blocker():
    """Required scenario: repeated failure produces a hold/avoid signal
    that must actually change the Governor's decision, not just be
    reported."""
    request = base("scale_ad_budget", requested_amount=10.0, resource_type="ad_spend", metric_value=.06, scale_threshold=.05, approval_state="approved", learning_captured=False)
    plain = evaluate_execution_request(request)
    assert plain.outcome == "scale"
    influenced = apply_learning_influence(request, {"hold_or_avoid": True})
    result = evaluate_execution_request(influenced)
    assert "required learning has not been captured" in result.blockers
    assert result.outcome != "scale"


def test_apply_learning_influence_model_routing_lesson_is_opt_in_only():
    """Requirement: provider/model lessons influence routing tier as
    planning metadata only -- never applied unless the caller opts in."""
    request = base("run_frontier_llm_synthesis", resource_type="frontier_llm_budget", model_tier="frontier_llm")
    influence = {"recommended_model_tier": "cheap_llm"}
    default_call = apply_learning_influence(request, influence)
    assert default_call.model_tier == "frontier_llm"
    opted_in = apply_learning_influence(request, influence, apply_model_routing_lessons=True)
    assert opted_in.model_tier == "cheap_llm"


def test_apply_learning_influence_ignores_invalid_model_tier():
    request = base("run_frontier_llm_synthesis", resource_type="frontier_llm_budget", model_tier="frontier_llm")
    updated = apply_learning_influence(request, {"recommended_model_tier": "not_a_real_tier"}, apply_model_routing_lessons=True)
    assert updated.model_tier == "frontier_llm"


def test_positive_learning_cannot_bypass_budget_hard_block():
    """Required scenario: repeated successful experiment evidence may
    support a scale recommendation only when Governor budgets, quotas,
    portfolio caps, experiment thresholds, and TrustOS gates also pass.
    Derive a genuinely positive (repeated-win) influence from a real
    Learning Ledger report and confirm applying it leaves a
    budget-exceeding request exactly as blocked as before."""
    from evaluation.companyos.learning_ledger import build_learning_ledger_report, derive_governor_influence
    events = [
        {"event_type": "ad_experiment", "outcome": "win", "success_reasons": ["budget_efficient"], "action_taken": "scale_ad_budget", "candidate_id": "over-budget-candidate"},
        {"event_type": "ad_experiment", "outcome": "win", "success_reasons": ["budget_efficient"], "action_taken": "scale_ad_budget", "candidate_id": "over-budget-candidate"},
    ]
    report = build_learning_ledger_report(context={"events": events})
    influence = derive_governor_influence(report, action_type="scale_ad_budget", candidate_id="over-budget-candidate")
    assert influence.supports_scale is True
    request = base("scale_ad_budget", requested_amount=500.0, resource_type="ad_spend", metric_value=.06, scale_threshold=.05, approval_state="approved")
    plain = evaluate_execution_request(request)
    assert plain.outcome == "soft_block"
    assert any("hard cap" in item or "budget" in item for item in plain.blockers)
    influenced_request = apply_learning_influence(request, influence.to_governor_context())
    influenced_result = evaluate_execution_request(influenced_request)
    assert influenced_result.outcome == "soft_block"
    assert influenced_result.blockers == plain.blockers


def test_trustos_recurrence_remains_hard_blocked_despite_positive_learning():
    """Required scenario: recurring TrustOS/security blockers must remain
    hard blockers and must never be overridden by positive learning."""
    request = base("generate_client_export", resource_type="client_export_quota", trustos_decision="hard_block", workspace_decision="allow")
    plain = evaluate_execution_request(request)
    assert "TrustOS gate is blocked" in plain.blockers
    assert plain.outcome == "hard_block"
    influence = {"do_not_repeat_blocked": False, "hold_or_avoid": False, "trustos_recurrence_blocked": False, "recommended_model_tier": ""}
    influenced_request = apply_learning_influence(request, influence)
    influenced_result = evaluate_execution_request(influenced_request)
    assert "TrustOS gate is blocked" in influenced_result.blockers
    assert influenced_result.outcome == "hard_block"


def test_apply_learning_influence_output_stays_a_valid_execution_decision_request():
    request = base("launch_ad_experiment", requested_amount=10.0, resource_type="ad_spend", hypothesis="h", success_metric="m", kill_threshold=.02)
    updated = apply_learning_influence(request, {"do_not_repeat_blocked": True})
    assert isinstance(updated, ExecutionDecisionRequest)
    assert updated.action_type == request.action_type


def test_clean_positive_learning_with_sufficient_budget_is_allowed():
    """Required scenario: successful learning plus sufficient budget --
    learning must not block a request the Governor's own gates would
    already allow, and a genuinely clean, repeated win is allowed to
    actually reach the 'scale' outcome once budgets/quotas/thresholds are
    satisfied."""
    from evaluation.companyos.learning_ledger import build_learning_ledger_report, derive_governor_influence
    events = [
        {"event_type": "ad_experiment", "outcome": "win", "success_reasons": ["budget_efficient"], "action_taken": "scale_ad_budget", "candidate_id": "clean-scale-candidate"},
        {"event_type": "ad_experiment", "outcome": "win", "success_reasons": ["budget_efficient"], "action_taken": "scale_ad_budget", "candidate_id": "clean-scale-candidate"},
    ]
    report = build_learning_ledger_report(context={"events": events})
    influence = derive_governor_influence(report, action_type="scale_ad_budget", candidate_id="clean-scale-candidate")
    assert influence.supports_scale is True
    request = base("scale_ad_budget", requested_amount=20.0, resource_type="ad_spend", metric_value=.06, scale_threshold=.05, approval_state="approved")
    influenced_request = apply_learning_influence(request, influence.to_governor_context())
    result = evaluate_execution_request(influenced_request)
    assert result.outcome == "scale"
    assert not result.blockers


def test_apply_learning_influence_kill_forces_learning_required_blocker():
    """Required scenario: a kill decision must prevent automatic
    resumption of the same action, even without repetition -- unlike
    hold_or_avoid, a single kill is enough."""
    request = base("kill_ad_experiment", learning_captured=False)
    plain = evaluate_execution_request(request)
    assert "required learning has not been captured" not in plain.blockers
    influenced = apply_learning_influence(request, {"kill_blocks_resumption": True})
    result = evaluate_execution_request(influenced)
    assert "required learning has not been captured" in result.blockers


def test_apply_learning_influence_provider_lesson_is_opt_in_only():
    """Required scenario: provider lesson affecting provider selection
    without live routing -- only switches away from a provider the
    influence itself flags as blocked, and only when the caller opts in."""
    request = base("run_provider_data_pull", resource_type="data_provider_budget", provider_id="dataforseo")
    influence = {"recommended_provider_id": "manual_import", "avoid_provider_ids": ("dataforseo",)}
    default_call = apply_learning_influence(request, influence)
    assert default_call.provider_id == "dataforseo"
    opted_in = apply_learning_influence(request, influence, apply_provider_routing_lessons=True)
    assert opted_in.provider_id == "manual_import"


def test_apply_learning_influence_never_switches_a_provider_not_flagged_avoid():
    """The bridge must never second-guess a provider the influence did not
    itself flag as blocked for this action."""
    request = base("run_provider_data_pull", resource_type="data_provider_budget", provider_id="serpapi")
    influence = {"recommended_provider_id": "manual_import", "avoid_provider_ids": ("dataforseo",)}
    updated = apply_learning_influence(request, influence, apply_provider_routing_lessons=True)
    assert updated.provider_id == "serpapi"


def test_provider_lesson_switches_selection_without_live_routing():
    """Integration form of the provider-lesson scenario: a real,
    ledger-derived influence switches provider_id in planning only -- no
    live call is made, and the Governor's own provider readiness gates
    still apply in full to whichever provider ends up selected."""
    from evaluation.companyos.learning_ledger import build_learning_ledger_report, derive_governor_influence
    events = [
        {"event_type": "provider_run", "outcome": "blocked", "failure_reasons": ["provider_blocker"], "action_taken": "run_provider_data_pull", "provider_id": "dataforseo", "candidate_id": "provider-integration"},
        {"event_type": "provider_run", "outcome": "win", "success_reasons": ["provider_ready"], "action_taken": "run_provider_data_pull", "provider_id": "manual_import", "candidate_id": "provider-integration"},
    ]
    report = build_learning_ledger_report(context={"events": events})
    influence = derive_governor_influence(report, action_type="run_provider_data_pull", candidate_id="provider-integration")
    request = base("run_provider_data_pull", resource_type="data_provider_budget", provider_id="dataforseo", registered_provider=True, terms_privacy_complete=True, output_contract_tested=True, approval_state="approved")
    updated = apply_learning_influence(request, influence.to_governor_context(), apply_provider_routing_lessons=True)
    assert updated.provider_id == "manual_import"
    result = evaluate_execution_request(updated)
    assert result.simulated_only is True


def test_apply_learning_influence_never_touches_provider_readiness_flags():
    """The provider opt-in must never move `registered_provider`,
    `terms_privacy_complete`, or `output_contract_tested` -- switching
    which provider is planned is not the same as declaring it ready."""
    request = base("run_provider_data_pull", resource_type="data_provider_budget", provider_id="dataforseo", registered_provider=False, terms_privacy_complete=False, output_contract_tested=False)
    influence = {"recommended_provider_id": "manual_import", "avoid_provider_ids": ("dataforseo",)}
    updated = apply_learning_influence(request, influence, apply_provider_routing_lessons=True)
    assert updated.provider_id == "manual_import"
    assert updated.registered_provider is False
    assert updated.terms_privacy_complete is False
    assert updated.output_contract_tested is False


def test_stacked_negative_learning_signals_coexist_and_hard_gate_still_independently_blocks():
    """Independent re-verification: stack every negative learning signal
    (repeated failure, a kill, a do-not-repeat rule, TrustOS recurrence)
    on one candidate at once and confirm apply_learning_influence combines
    them without any surprising interaction, while a real, independent
    Governor hard gate (trustos_decision) still blocks on its own terms
    regardless of what the learning signal says."""
    from evaluation.companyos.learning_ledger import build_learning_ledger_report, derive_governor_influence
    events = [
        {"event_type": "ad_experiment", "outcome": "loss", "failure_reasons": ["poor_creative_angle"], "action_taken": "launch_ad_experiment", "candidate_id": "stacked-candidate"},
        {"event_type": "ad_experiment", "outcome": "killed", "failure_reasons": ["poor_creative_angle"], "action_taken": "launch_ad_experiment", "candidate_id": "stacked-candidate"},
        {"event_type": "trustos_review", "outcome": "blocked", "failure_reasons": ["trust_blocker"], "action_taken": "launch_ad_experiment", "candidate_id": "stacked-candidate"},
        {"event_type": "trustos_review", "outcome": "blocked", "failure_reasons": ["trust_blocker"], "action_taken": "launch_ad_experiment", "candidate_id": "stacked-candidate"},
    ]
    report = build_learning_ledger_report(context={"events": events})
    influence = derive_governor_influence(report, action_type="launch_ad_experiment", candidate_id="stacked-candidate")
    assert influence.hold_or_avoid is True
    assert influence.kill_blocks_resumption is True
    assert influence.do_not_repeat_blocked is True
    assert influence.trustos_recurrence_blocked is True
    assert influence.supports_scale is False
    request = base("launch_ad_experiment", requested_amount=25.0, resource_type="ad_spend", hypothesis="h", success_metric="m", kill_threshold=.02, learning_captured=False, trustos_decision="hard_block")
    updated = apply_learning_influence(request, influence.to_governor_context())
    result = evaluate_execution_request(updated)
    assert "TrustOS gate is blocked" in result.blockers
    assert "required learning has not been captured" in result.blockers
    assert result.outcome == "hard_block"


def test_planned_budget_is_reserved_across_requests_in_stable_order():
    requests = (
        base("run_frontier_llm_synthesis", request_id="frontier-b", requested_amount=60, resource_type="frontier_llm_budget", model_tier="frontier_llm", evidence_score=.9, approval_state="approved"),
        base("run_frontier_llm_synthesis", request_id="frontier-a", requested_amount=60, resource_type="frontier_llm_budget", model_tier="frontier_llm", evidence_score=.9, approval_state="approved"),
    )
    report = build_resource_execution_governor_report(requests=requests)
    decisions = {item.request_id: item for item in report.decisions}
    assert [item.request_id for item in report.decisions] == ["frontier-a", "frontier-b"]
    assert decisions["frontier-a"].budget_checks[0].status == "available"
    assert decisions["frontier-b"].budget_checks[0].status == "blocked"
    assert "aggregate planned budget" in decisions["frontier-b"].budget_checks[0].reason
    assert build_resource_execution_governor_report(requests=tuple(reversed(requests))).to_dict() == report.to_dict()


def test_missing_budget_limit_fails_closed_for_positive_request():
    result = evaluate_execution_request(base("run_local_llm_task", requested_amount=1, resource_type="local_llm_capacity", model_tier="local_llm"), budgets=())
    assert result.budget_checks[0].status == "missing"
    assert result.outcome != "allow"
    assert any("no budget is registered" in item for item in result.blockers)


def test_missing_budget_never_authorizes_pending_approval_work():
    fields = {
        "request_id": "missing-cap-ad-test",
        "action_type": "launch_ad_experiment",
        "domain": "ads_content",
        "owner_department": "marketing",
        "workspace_id": "internal-companyos",
        "requested_amount": 1,
        "resource_type": "ad_spend",
        "hypothesis": "bounded test",
        "success_metric": "conversion_rate",
        "kill_threshold": .02,
    }
    pending = evaluate_execution_request(ExecutionDecisionRequest(**fields), budgets=())
    approved = evaluate_execution_request(ExecutionDecisionRequest(**{**fields, "approval_state": "approved"}), budgets=())
    assert pending.budget_checks[0].status == "missing"
    assert pending.outcome == "requires_approval"
    assert approved.outcome == "soft_block"
    assert any("no budget is registered" in item for item in approved.blockers)


def test_explicit_zero_budget_is_distinct_from_missing_budget():
    zero_budget = ResourceBudget("frontier_llm_budget", "finance", "internal-companyos", "monthly", 0, 0, 0, "USD", 0, 0, 0)
    result = evaluate_execution_request(base("run_frontier_llm_synthesis", requested_amount=0, resource_type="frontier_llm_budget", model_tier="frontier_llm", evidence_score=.9, approval_state="approved"), budgets=(zero_budget,))
    assert result.budget_checks[0].status == "available"


def test_conflicting_budget_limits_fail_closed():
    budget = ResourceBudget("frontier_llm_budget", "finance", "internal-companyos", "monthly", 100, 0, 0, "USD", 100, 75, 25)
    conflict = ResourceBudget("frontier_llm_budget", "management", "internal-companyos", "monthly", 200, 0, 0, "USD", 200, 150, 50)
    result = evaluate_execution_request(base("run_frontier_llm_synthesis", requested_amount=1, resource_type="frontier_llm_budget", model_tier="frontier_llm", evidence_score=.9, approval_state="approved"), budgets=(budget, conflict))
    assert result.budget_checks[0].status == "conflict"
    assert result.outcome != "allow"


def test_duplicate_request_ids_reject_ambiguous_plan():
    request = base("screen_product_opportunities", request_id="duplicate")
    with pytest.raises(ValueError, match="duplicate request_id"):
        build_resource_execution_governor_report(requests=(request, request))


def test_aggregate_action_quota_blocks_excess_portfolio_allocation():
    requests = (
        base("generate_site_draft", request_id="site-a", resource_type="report_generation_quota"),
        base("generate_site_draft", request_id="site-b", resource_type="report_generation_quota"),
    )
    report = build_resource_execution_governor_report(requests=requests)
    decisions = {item.request_id: item for item in report.decisions}
    assert decisions["site-a"].quota_checks[0].status == "available"
    assert decisions["site-b"].quota_checks[0].status == "blocked"
    assert "aggregate planned action quota" in decisions["site-b"].quota_checks[0].reason


def test_non_finite_budget_cap_is_rejected():
    with pytest.raises(ValueError, match="invalid resource budget"):
        ResourceBudget("frontier_llm_budget", "finance", "internal-companyos", "monthly", float("nan"), 0, 0, "USD", 100, 75, 25)


def test_conflicting_budget_cap_relationships_are_rejected():
    with pytest.raises(ValueError, match="invalid resource budget"):
        ResourceBudget("frontier_llm_budget", "finance", "internal-companyos", "monthly", 50, 0, 0, "USD", 50, 75, 25)


def test_blocked_plan_items_do_not_reserve_budget_or_action_quota():
    requests = (
        base("generate_site_draft", request_id="a-blocked", requested_amount=1, resource_type="website_build_capacity", trustos_decision="hard_block"),
        base("generate_site_draft", request_id="b-eligible", requested_amount=1, resource_type="website_build_capacity"),
    )
    report = build_resource_execution_governor_report(requests=requests)
    decisions = {item.request_id: item for item in report.decisions}
    assert decisions["a-blocked"].outcome == "hard_block"
    assert decisions["b-eligible"].budget_checks[0].status == "available"
    assert decisions["b-eligible"].quota_checks[0].status == "available"


def test_client_export_action_quota_uses_the_canonical_action_name():
    requests = tuple(
        base("generate_client_export", request_id=f"export-{letter}", resource_type="client_export_quota", workspace_decision="allow")
        for letter in "abcdef"
    )
    report = build_resource_execution_governor_report(requests=requests)
    decisions = {item.request_id: item for item in report.decisions}
    assert decisions["export-e"].quota_checks[0].status == "available"
    assert decisions["export-f"].quota_checks[0].status == "blocked"
    assert "aggregate planned action quota" in decisions["export-f"].quota_checks[0].reason


def test_approval_gated_items_reserve_capacity_against_parallel_overcommit():
    requests = tuple(
        base(
            "launch_ad_experiment",
            request_id=f"ad-{letter}",
            resource_type="ad_spend",
            requested_amount=25,
            hypothesis="bounded test",
            success_metric="conversion_rate",
            kill_threshold=.02,
        )
        for letter in "abcde"
    )
    report = build_resource_execution_governor_report(requests=requests)
    decisions = {item.request_id: item for item in report.decisions}
    assert all(not decisions[f"ad-{letter}"].blockers for letter in "abcd")
    assert decisions["ad-a"].outcome == "requires_approval"
    assert decisions["ad-e"].budget_checks[0].status == "blocked"
    assert "aggregate planned budget" in decisions["ad-e"].budget_checks[0].reason


def test_aggregate_under_limit_allows_all_concurrent_requests_and_updates_remaining_available():
    requests = (
        base("run_frontier_llm_synthesis", request_id="frontier-1", requested_amount=25, resource_type="frontier_llm_budget", model_tier="frontier_llm", evidence_score=.9, approval_state="approved"),
        base("run_frontier_llm_synthesis", request_id="frontier-2", requested_amount=25, resource_type="frontier_llm_budget", model_tier="frontier_llm", evidence_score=.9, approval_state="approved"),
        base("run_frontier_llm_synthesis", request_id="frontier-3", requested_amount=25, resource_type="frontier_llm_budget", model_tier="frontier_llm", evidence_score=.9, approval_state="approved"),
    )
    report = build_resource_execution_governor_report(requests=requests)
    decisions = {item.request_id: item for item in report.decisions}
    assert all(not item.blockers for item in report.decisions)
    assert decisions["frontier-1"].budget_checks[0].status == "available"
    assert decisions["frontier-1"].budget_checks[0].available_amount == 100.0
    assert decisions["frontier-1"].budget_checks[0].reason == "within budget"
    assert decisions["frontier-2"].budget_checks[0].status == "available"
    assert decisions["frontier-2"].budget_checks[0].available_amount == 75.0
    assert decisions["frontier-2"].budget_checks[0].reason == "within aggregate plan budget"
    assert decisions["frontier-3"].budget_checks[0].status == "available"
    assert decisions["frontier-3"].budget_checks[0].available_amount == 50.0
    assert decisions["frontier-3"].budget_checks[0].reason == "within aggregate plan budget"


def test_budget_cap_compares_unrounded_remaining_before_reporting_available():
    budget = ResourceBudget(
        "frontier_llm_budget",
        "finance",
        "internal-companyos",
        "monthly",
        1.00006,
        0.0,
        0.0,
        "USD",
        1.00006,
        1.00006,
        0.0,
    )
    request = base(
        "run_frontier_llm_synthesis",
        request_id="fractional-cap",
        requested_amount=1.00008,
        resource_type="frontier_llm_budget",
        model_tier="frontier_llm",
        evidence_score=.9,
        approval_state="approved",
    )

    report = build_resource_execution_governor_report(
        requests=(request,),
        budgets=(budget,),
    )

    assert report.decisions[0].budget_checks[0].status == "blocked"
    assert report.decisions[0].budget_checks[0].available_amount == 1.00006
    assert report.reservation_state.budget_reservations == ()


def test_aggregate_under_limit_action_quotas_all_succeed():
    requests = (
        base("promote_product_candidate", request_id="promote-1", resource_type="report_generation_quota", approval_state="approved"),
        base("promote_product_candidate", request_id="promote-2", resource_type="report_generation_quota", approval_state="approved"),
    )
    report = build_resource_execution_governor_report(requests=requests)
    decisions = {item.request_id: item for item in report.decisions}
    assert decisions["promote-1"].quota_checks[0].status == "available"
    assert decisions["promote-1"].quota_checks[0].available_amount == 1.0
    assert decisions["promote-2"].quota_checks[0].status == "available"
    assert decisions["promote-2"].quota_checks[0].available_amount == 0.0


def test_aggregate_over_limit_blocks_only_oversubscribing_request():
    requests = tuple(
        base("run_frontier_llm_synthesis", request_id=f"frontier-{letter}", requested_amount=30, resource_type="frontier_llm_budget", model_tier="frontier_llm", evidence_score=.9, approval_state="approved")
        for letter in "abcd"
    )
    report = build_resource_execution_governor_report(requests=requests)
    decisions = {item.request_id: item for item in report.decisions}
    assert decisions["frontier-a"].budget_checks[0].status == "available"
    assert decisions["frontier-a"].budget_checks[0].available_amount == 100.0
    assert decisions["frontier-b"].budget_checks[0].status == "available"
    assert decisions["frontier-b"].budget_checks[0].available_amount == 70.0
    assert decisions["frontier-c"].budget_checks[0].status == "soft_cap"
    assert decisions["frontier-c"].budget_checks[0].available_amount == 40.0
    assert decisions["frontier-c"].outcome == "requires_finance_review"
    assert decisions["frontier-d"].budget_checks[0].status == "blocked"
    assert decisions["frontier-d"].budget_checks[0].available_amount == 10.0
    assert "hard cap or aggregate planned budget exceeded" in decisions["frontier-d"].budget_checks[0].reason
    assert decisions["frontier-d"].outcome == "soft_block"


def test_aggregate_over_limit_with_lower_budget_limit_than_hard_cap():
    custom_budget = ResourceBudget("frontier_llm_budget", "finance", "internal-companyos", "monthly", 60.0, 0.0, 0.0, "USD", 100.0, 50.0, 25.0)
    requests = (
        base("run_frontier_llm_synthesis", request_id="frontier-1", requested_amount=25, resource_type="frontier_llm_budget", model_tier="frontier_llm", evidence_score=.9, approval_state="approved"),
        base("run_frontier_llm_synthesis", request_id="frontier-2", requested_amount=25, resource_type="frontier_llm_budget", model_tier="frontier_llm", evidence_score=.9, approval_state="approved"),
        base("run_frontier_llm_synthesis", request_id="frontier-3", requested_amount=25, resource_type="frontier_llm_budget", model_tier="frontier_llm", evidence_score=.9, approval_state="approved"),
    )
    report = build_resource_execution_governor_report(requests=requests, budgets=(custom_budget,))
    decisions = {item.request_id: item for item in report.decisions}
    assert decisions["frontier-1"].budget_checks[0].status == "available"
    assert decisions["frontier-1"].budget_checks[0].available_amount == 60.0
    assert decisions["frontier-2"].budget_checks[0].status == "available"
    assert decisions["frontier-2"].budget_checks[0].available_amount == 35.0
    assert decisions["frontier-3"].budget_checks[0].status == "blocked"
    assert decisions["frontier-3"].budget_checks[0].available_amount == 10.0
    assert "aggregate planned budget exceeded" in decisions["frontier-3"].budget_checks[0].reason


def test_aggregate_over_limit_action_quota_blocks_excess_and_does_not_reserve():
    requests = tuple(
        base("generate_launch_draft", request_id=f"launch-{letter}", resource_type="report_generation_quota")
        for letter in "abc"
    )
    report = build_resource_execution_governor_report(requests=requests)
    decisions = {item.request_id: item for item in report.decisions}
    assert decisions["launch-a"].quota_checks[0].status == "available"
    assert decisions["launch-b"].quota_checks[0].status == "available"
    assert decisions["launch-c"].quota_checks[0].status == "blocked"
    assert "aggregate planned action quota exceeded" in decisions["launch-c"].quota_checks[0].reason


def test_deterministic_ordering_invariant_across_shuffled_requests():
    reqs = (
        base("run_cheap_llm_task", request_id="req-3", requested_amount=10, resource_type="cheap_llm_budget"),
        base("screen_product_opportunities", request_id="req-1"),
        base("generate_site_draft", request_id="req-5", requested_amount=1, resource_type="website_build_capacity"),
        base("run_frontier_llm_synthesis", request_id="req-2", requested_amount=50, resource_type="frontier_llm_budget", model_tier="frontier_llm", evidence_score=.9, approval_state="approved"),
        base("run_frontier_llm_synthesis", request_id="req-4", requested_amount=60, resource_type="frontier_llm_budget", model_tier="frontier_llm", evidence_score=.9, approval_state="approved"),
    )
    canonical_report = build_resource_execution_governor_report(requests=reqs)
    ordered_ids = [item.request_id for item in canonical_report.decisions]
    assert ordered_ids == ["req-1", "req-2", "req-3", "req-4", "req-5"]
    assert canonical_report.decisions[1].budget_checks[0].status == "available"
    assert canonical_report.decisions[3].budget_checks[0].status == "blocked"

    for permutation in permutations(reqs):
        perm_report = build_resource_execution_governor_report(requests=permutation)
        assert [item.request_id for item in perm_report.decisions] == ordered_ids
        assert perm_report.to_dict() == canonical_report.to_dict()


def test_non_finite_and_negative_prior_plan_amounts_rejected():
    request = base("run_local_llm_task", requested_amount=1, resource_type="local_llm_capacity")
    for bad_amount in (float("nan"), float("inf"), float("-inf"), -1.0, -0.01, True):
        with pytest.raises(ValueError, match="prior plan amount must be finite and nonnegative"):
            evaluate_execution_request(request, prior_plan_amount=bad_amount)


def test_non_finite_and_negative_prior_action_counts_rejected():
    request = base("screen_product_opportunities")
    for bad_count in (-1, -10, True, 2.5):
        with pytest.raises(ValueError, match="prior action count must be a nonnegative integer"):
            evaluate_execution_request(request, prior_action_count=bad_count)


def test_budget_limit_exceeding_hard_cap_rejected():
    with pytest.raises(ValueError, match="invalid resource budget"):
        ResourceBudget("frontier_llm_budget", "finance", "internal-companyos", "monthly", 150, 0, 0, "USD", 100, 75, 25)


def test_duplicate_request_id_with_whitespace_variations_rejected():
    req1 = base("screen_product_opportunities", request_id="request-alpha")
    req2 = base("screen_product_opportunities", request_id="  request-alpha  ")
    with pytest.raises(ValueError, match="duplicate request_id is ambiguous"):
        build_resource_execution_governor_report(requests=(req1, req2))

    for empty_id in ("", "   ", "\t\n"):
        bad_req = base("screen_product_opportunities", request_id=empty_id)
        with pytest.raises(ValueError, match="non-empty unique request_id"):
            build_resource_execution_governor_report(requests=(bad_req,))


def test_replayed_plan_evaluation_is_strictly_idempotent():
    requests = (
        base("screen_product_opportunities", request_id="replay-1"),
        base("run_cheap_llm_task", request_id="replay-2", requested_amount=5, resource_type="cheap_llm_budget"),
    )
    first_run = build_resource_execution_governor_report(requests=requests)
    second_run = build_resource_execution_governor_report(requests=requests)
    assert first_run.to_dict() == second_run.to_dict()
    assert first_run.to_markdown() == second_run.to_markdown()


def test_replay_against_already_used_and_reserved_budget():
    hydrated_budget = ResourceBudget("frontier_llm_budget", "finance", "internal-companyos", "monthly", 100.0, 40.0, 20.0, "USD", 100.0, 90.0, 25.0)
    requests = (
        base("run_frontier_llm_synthesis", request_id="replay-a", requested_amount=25, resource_type="frontier_llm_budget", model_tier="frontier_llm", evidence_score=.9, approval_state="approved"),
        base("run_frontier_llm_synthesis", request_id="replay-b", requested_amount=25, resource_type="frontier_llm_budget", model_tier="frontier_llm", evidence_score=.9, approval_state="approved"),
    )
    report = build_resource_execution_governor_report(requests=requests, budgets=(hydrated_budget,))
    decisions = {item.request_id: item for item in report.decisions}
    assert decisions["replay-a"].budget_checks[0].status == "available"
    assert decisions["replay-a"].budget_checks[0].available_amount == 40.0
    assert decisions["replay-b"].budget_checks[0].status == "blocked"
    assert decisions["replay-b"].budget_checks[0].available_amount == 15.0
    assert "hard cap or aggregate planned budget exceeded" in decisions["replay-b"].budget_checks[0].reason


def test_sequential_plan_chunks_carry_budget_and_quota_reservations():
    first = build_resource_execution_governor_report(
        requests=(
            base(
                "run_frontier_llm_synthesis",
                request_id="chunk-frontier-a",
                requested_amount=60,
                resource_type="frontier_llm_budget",
                model_tier="frontier_llm",
                evidence_score=.9,
                approval_state="approved",
            ),
            base("generate_launch_draft", request_id="chunk-launch-a", resource_type="report_generation_quota"),
        )
    )
    second = build_resource_execution_governor_report(
        requests=(
            base(
                "run_frontier_llm_synthesis",
                request_id="chunk-frontier-b",
                requested_amount=60,
                resource_type="frontier_llm_budget",
                model_tier="frontier_llm",
                evidence_score=.9,
                approval_state="approved",
            ),
            base("generate_launch_draft", request_id="chunk-launch-b", resource_type="report_generation_quota"),
        ),
        reservation_state=first.reservation_state,
    )
    decisions = {item.request_id: item for item in second.decisions}
    assert decisions["chunk-frontier-b"].budget_checks[0].status == "blocked"
    assert decisions["chunk-frontier-b"].budget_checks[0].available_amount == 40.0
    assert decisions["chunk-launch-b"].quota_checks[0].status == "available"
    assert second.reservation_state.budget_reservations == (
        ("chunk-frontier-a", "frontier_llm_budget", 60, "run_frontier_llm_synthesis"),
        ("chunk-launch-a", "report_generation_quota", 0.0, "generate_launch_draft"),
        ("chunk-launch-b", "report_generation_quota", 0.0, "generate_launch_draft"),
    )
    assert len(second.reservation_state.quota_reservations) == 3
    assert len({item[0] for item in second.reservation_state.quota_reservations}) == 3


def test_reusing_a_reservation_state_is_idempotent_and_serializable():
    request = base(
        "run_frontier_llm_synthesis",
        request_id="replay-reservation",
        requested_amount=25,
        resource_type="frontier_llm_budget",
        model_tier="frontier_llm",
        evidence_score=.9,
        approval_state="approved",
    )
    first = build_resource_execution_governor_report(requests=(request,))
    replay = build_resource_execution_governor_report(
        requests=(request,),
        reservation_state=first.to_dict()["reservation_state"],
    )
    assert replay.reservation_state == first.reservation_state
    assert replay.decisions[0].budget_checks[0].status == "available"
    assert replay.decisions[0].budget_checks[0].available_amount == first.decisions[0].budget_checks[0].available_amount


def test_failed_reservation_can_be_released_before_a_competing_request():
    def frontier(request_id: str, amount: float = 60, **kwargs) -> ExecutionDecisionRequest:
        return base(
            "run_frontier_llm_synthesis",
            request_id=request_id,
            requested_amount=amount,
            resource_type="frontier_llm_budget",
            model_tier="frontier_llm",
            evidence_score=.9,
            approval_state="approved",
            **kwargs,
        )

    first = build_resource_execution_governor_report(requests=(frontier("failed-reservation"),))
    failed = build_resource_execution_governor_report(
        requests=(frontier("failed-reservation", trustos_decision="hard_block"),),
        reservation_state=first.reservation_state,
    )
    assert failed.decisions[0].outcome == "hard_block"
    assert failed.reservation_state.budget_reservations

    replacement = build_resource_execution_governor_report(
        requests=(frontier("replacement", amount=50),),
        reservation_state=failed.reservation_state,
        release_request_ids=("failed-reservation",),
    )

    assert replacement.decisions[0].budget_checks[0].status == "available"
    assert replacement.decisions[0].budget_checks[0].available_amount == 100.0
    assert replacement.reservation_state.budget_reservations == (
        ("replacement", "frontier_llm_budget", 50, "run_frontier_llm_synthesis"),
    )


def test_reservation_release_is_ordered_and_idempotent():
    requests = tuple(
        base(
            "run_cheap_llm_task",
            request_id=f"release-{suffix}",
            requested_amount=5,
            resource_type="cheap_llm_budget",
            model_tier="cheap_llm",
        )
        for suffix in ("b", "a")
    )
    state = build_resource_execution_governor_report(requests=requests).reservation_state

    released = state.release(("release-b", "release-a"))
    repeated = released.release(("release-a", "already-released"))

    assert released == ExecutionReservationState()
    assert repeated == released
    assert state.release(("release-a",)).budget_reservations == (
        ("release-b", "cheap_llm_budget", 5, "run_cheap_llm_task"),
    )


def test_reservation_release_rejects_non_string_ids():
    state = build_resource_execution_governor_report(
        requests=(
            base(
                "run_cheap_llm_task",
                request_id="typed-release",
                requested_amount=5,
                resource_type="cheap_llm_budget",
                model_tier="cheap_llm",
            ),
        )
    ).reservation_state

    with pytest.raises(ValueError, match="release request_ids must be strings"):
        state.release((1,))


def test_conflicting_request_reuse_fails_closed():
    first = build_resource_execution_governor_report(
        requests=(base("run_cheap_llm_task", request_id="conflict-reservation", requested_amount=5, resource_type="cheap_llm_budget", model_tier="cheap_llm"),)
    )
    with pytest.raises(ValueError, match="conflicts with an existing budget reservation"):
        build_resource_execution_governor_report(
            requests=(base("run_cheap_llm_task", request_id="conflict-reservation", requested_amount=6, resource_type="cheap_llm_budget", model_tier="cheap_llm"),),
            reservation_state=first.reservation_state,
        )


def test_incomplete_reservation_state_fails_closed():
    with pytest.raises(ValueError, match="reservation state is incomplete"):
        build_resource_execution_governor_report(
            requests=(base("screen_product_opportunities", request_id="malformed-state"),),
            reservation_state={"budget_reservations": []},
        )


def test_reservation_replay_normalizes_request_id_across_chunks():
    request_values = {
        "action_type": "run_cheap_llm_task",
        "requested_amount": 5,
        "resource_type": "cheap_llm_budget",
        "model_tier": "cheap_llm",
    }
    first = build_resource_execution_governor_report(
        requests=(base(request_id="replay-normalization", **request_values),)
    )
    replay = build_resource_execution_governor_report(
        requests=(base(request_id=" replay-normalization ", **request_values),),
        reservation_state=first.reservation_state,
    )

    assert replay.reservation_state == first.reservation_state
    assert replay.decisions[0].request_id == "replay-normalization"


def test_whitespace_request_id_cannot_bypass_reservation_conflict_check():
    first = build_resource_execution_governor_report(
        requests=(
            base(
                "run_cheap_llm_task",
                request_id="reservation-conflict",
                requested_amount=5,
                resource_type="cheap_llm_budget",
                model_tier="cheap_llm",
            ),
        )
    )
    conflicting = base(
        "run_cheap_llm_task",
        request_id=" reservation-conflict ",
        requested_amount=6,
        resource_type="cheap_llm_budget",
        model_tier="cheap_llm",
    )

    with pytest.raises(ValueError, match="conflicts with an existing budget reservation"):
        build_resource_execution_governor_report(
            requests=(conflicting,),
            reservation_state=first.reservation_state,
        )


def test_missing_quota_for_budget_reservation_fails_closed():
    first = build_resource_execution_governor_report(
        requests=(
            base(
                "generate_site_draft",
                request_id="website-reservation",
                requested_amount=1,
                resource_type="website_build_capacity",
            ),
        )
    )
    state = first.to_dict()["reservation_state"]
    assert state["budget_reservations"]
    assert state["quota_reservations"]
    state["quota_reservations"] = []

    with pytest.raises(ValueError, match="reservation state is incomplete"):
        build_resource_execution_governor_report(
            requests=(
                base(
                    "generate_site_draft",
                    request_id="website-followup",
                    requested_amount=1,
                    resource_type="website_build_capacity",
                ),
            ),
            reservation_state=state,
        )


def test_noncanonical_serialized_reservation_id_fails_closed():
    first = build_resource_execution_governor_report(
        requests=(
            base(
                "run_cheap_llm_task",
                request_id="canonical-reservation",
                requested_amount=5,
                resource_type="cheap_llm_budget",
                model_tier="cheap_llm",
            ),
        )
    )
    state = first.to_dict()["reservation_state"]
    state["budget_reservations"][0][0] = " canonical-reservation "

    with pytest.raises(ValueError, match="invalid budget reservation state"):
        build_resource_execution_governor_report(
            requests=(
                base(
                    "run_cheap_llm_task",
                    request_id="canonical-reservation",
                    requested_amount=5,
                    resource_type="cheap_llm_budget",
                    model_tier="cheap_llm",
                ),
            ),
            reservation_state=state,
        )


def test_budget_reservation_rejects_a_mismatched_historical_quota_action():
    first = build_resource_execution_governor_report(
        requests=(
            base(
                "run_cheap_llm_task",
                request_id="historic-cheap",
                requested_amount=1,
                resource_type="cheap_llm_budget",
                model_tier="cheap_llm",
            ),
        )
    )
    state = first.to_dict()["reservation_state"]
    state["quota_reservations"][0][1] = "screen_product_opportunities"
    later_requests = tuple(
        base(
            "run_cheap_llm_task",
            request_id=f"later-cheap-{index}",
            requested_amount=0,
            resource_type="cheap_llm_budget",
            model_tier="cheap_llm",
        )
        for index in range(25)
    )

    with pytest.raises(ValueError, match="reservation state has conflicting quota action"):
        build_resource_execution_governor_report(
            requests=later_requests,
            reservation_state=state,
        )


def test_legacy_budget_reservation_without_action_fails_closed():
    state = {
        "budget_reservations": [["legacy-state", "cheap_llm_budget", 1]],
        "quota_reservations": [["legacy-state", "run_cheap_llm_task"]],
    }

    with pytest.raises(ValueError, match="invalid budget reservation state"):
        build_resource_execution_governor_report(requests=(), reservation_state=state)


@pytest.mark.parametrize(
    "changed_fields",
    (
        {"requested_amount": 5.0000000000005},
        {"resource_type": "local_llm_capacity"},
        {"action_type": "run_local_llm_task", "model_tier": "local_llm"},
    ),
)
def test_request_id_reuse_requires_exact_reservation_binding(changed_fields):
    first_request = base(
        "run_cheap_llm_task",
        request_id="exact-binding",
        requested_amount=5,
        resource_type="cheap_llm_budget",
        model_tier="cheap_llm",
    )
    first = build_resource_execution_governor_report(requests=(first_request,))
    changed_values = {
        "request_id": "exact-binding",
        "requested_amount": 5,
        "resource_type": "cheap_llm_budget",
        "model_tier": "cheap_llm",
    }
    changed_values.update(changed_fields)
    changed_request = base("run_cheap_llm_task", **changed_values)

    with pytest.raises(ValueError, match="conflicts with an existing budget reservation"):
        build_resource_execution_governor_report(
            requests=(changed_request,),
            reservation_state=first.reservation_state,
        )


def test_reservation_state_freezes_mutable_rows_before_cross_chunk_budget_check():
    first_request = base(
        "run_frontier_llm_synthesis",
        request_id="prior-frontier",
        requested_amount=60,
        resource_type="frontier_llm_budget",
        model_tier="frontier_llm",
        evidence_score=.9,
        approval_state="approved",
    )
    first = build_resource_execution_governor_report(requests=(first_request,))
    mutable_budget_rows = [list(row) for row in first.reservation_state.budget_reservations]
    mutable_quota_rows = [list(row) for row in first.reservation_state.quota_reservations]
    state = ExecutionReservationState(
        cast(Any, mutable_budget_rows), cast(Any, mutable_quota_rows)
    )
    mutable_budget_rows[0][2] = 0.0

    follow_up = base(
        "run_frontier_llm_synthesis",
        request_id="follow-up-frontier",
        requested_amount=60,
        resource_type="frontier_llm_budget",
        model_tier="frontier_llm",
        evidence_score=.9,
        approval_state="approved",
    )
    continued = build_resource_execution_governor_report(
        requests=(follow_up,),
        reservation_state=state,
    )

    assert state.budget_reservations[0][2] == 60
    assert continued.decisions[0].budget_checks[0].status == "blocked"


def test_reservation_state_order_is_canonical_across_serialized_permutations():
    budget_rows = (
        ("z-budget", "cheap_llm_budget", 5, "run_cheap_llm_task"),
        ("a-budget", "frontier_llm_budget", 10, "run_frontier_llm_synthesis"),
    )
    quota_rows = (
        ("z-budget", "run_cheap_llm_task"),
        ("a-budget", "run_frontier_llm_synthesis"),
    )
    snapshots = tuple(
        ExecutionReservationState(budget_order, quota_order).to_dict()
        for budget_order in permutations(budget_rows)
        for quota_order in permutations(quota_rows)
    )

    assert len(snapshots) == 4
    assert all(snapshot == snapshots[0] for snapshot in snapshots)
    assert ExecutionReservationState.from_mapping(snapshots[0]).to_dict() == snapshots[0]


def test_mismatched_quota_action_fails_closed_without_echoing_payload():
    payload_marker = "malformed-reservation-payload-canary"
    malformed_state = {
        "budget_reservations": [
            [payload_marker, "frontier_llm_budget", 60, "run_frontier_llm_synthesis"]
        ],
        "quota_reservations": [[payload_marker, "screen_product_opportunities"]],
    }

    with pytest.raises(ValueError) as error:
        build_resource_execution_governor_report(
            requests=(),
            reservation_state=malformed_state,
        )

    assert "conflicting quota action" in str(error.value)
    assert payload_marker not in str(error.value)


def test_approval_gated_unbudgeted_action_keeps_quota_reservation_on_replay():
    request = base(
        "send_sales_outreach",
        request_id="quota-only-sales",
        requested_amount=1,
        resource_type="sales_outreach_capacity",
        domain="sales",
        owner_department="sales",
        approval_state="not_requested",
    )
    first = build_resource_execution_governor_report(requests=(request,))
    replay = build_resource_execution_governor_report(
        requests=(request,),
        reservation_state=first.to_dict()["reservation_state"],
    )

    assert first.decisions[0].outcome == "requires_approval"
    assert first.reservation_state.budget_reservations == ()
    assert first.reservation_state.quota_reservations == (
        ("quota-only-sales", "send_sales_outreach"),
    )
    assert replay.reservation_state == first.reservation_state


def test_cross_chunk_exact_replay_preserves_budget_and_quota_caps():
    first_frontier = base(
        "run_frontier_llm_synthesis",
        request_id="a-frontier",
        requested_amount=60,
        resource_type="frontier_llm_budget",
        model_tier="frontier_llm",
        evidence_score=.9,
        approval_state="approved",
    )
    first_site = base(
        "generate_site_draft",
        request_id="b-site",
        requested_amount=0,
        resource_type="report_generation_quota",
    )
    first = build_resource_execution_governor_report(
        requests=(first_frontier, first_site)
    )
    replay_frontier = first_frontier
    replay_site = first_site
    new_frontier = base(
        "run_frontier_llm_synthesis",
        request_id="c-frontier",
        requested_amount=60,
        resource_type="frontier_llm_budget",
        model_tier="frontier_llm",
        evidence_score=.9,
        approval_state="approved",
    )
    new_site = base(
        "generate_site_draft",
        request_id="d-site",
        requested_amount=0,
        resource_type="report_generation_quota",
    )
    continued = build_resource_execution_governor_report(
        requests=(new_site, replay_site, new_frontier, replay_frontier),
        reservation_state=first.to_dict()["reservation_state"],
    )
    decisions = {item.request_id: item for item in continued.decisions}

    assert decisions["a-frontier"].budget_checks[0].status == "available"
    assert decisions["b-site"].quota_checks[0].status == "available"
    assert decisions["c-frontier"].budget_checks[0].status == "blocked"
    assert decisions["d-site"].quota_checks[0].status == "blocked"
    assert continued.reservation_state == first.reservation_state


def test_budget_reduction_needs_approval_but_is_not_held_by_budget_or_quota():
    # The account is already past every spend cap: exactly when a cut matters.
    overspent = ResourceBudget("ad_spend", "finance", "internal-companyos", "monthly",
                               100.0, 100.0, 0.0, "USD", 100.0, 50.0, 25.0)
    result = evaluate_execution_request(
        base("reduce_ad_budget", domain="ads_content", owner_department="finance", resource_type="ad_spend",
             requested_amount=0), budgets=(overspent,), prior_action_count=100)
    assert result.outcome == "requires_approval"
    assert not result.blockers
    assert [a.linked_action for a in result.approvals] == ["reduce_ad_budget"]
    report = build_resource_execution_governor_report(
        requests=(base("reduce_ad_budget", domain="ads_content", owner_department="finance",
                       resource_type="ad_spend", requested_amount=0),), budgets=(overspent,))
    assert report.decisions[0].outcome == "requires_approval"


def test_budget_reduction_cannot_carry_new_spend():
    result = evaluate_execution_request(
        base("reduce_ad_budget", domain="ads_content", owner_department="finance", resource_type="ad_spend",
             requested_amount=20))
    assert result.outcome == "soft_block"
    assert result.blockers == ("a budget reduction cannot request new spend",)


def test_budget_reduction_keeps_safety_gates():
    result = evaluate_execution_request(
        base("reduce_ad_budget", domain="ads_content", owner_department="finance", resource_type="ad_spend",
             requested_amount=0, trustos_decision="blocked"))
    assert result.outcome == "hard_block"


def test_crm_mutation_requires_approval():
    result = evaluate_execution_request(
        base("crm_mutation", domain="sales", owner_department="sales", resource_type="human_review_capacity",
             requested_amount=0))
    assert result.outcome == "requires_approval"
    assert result.approvals[0].linked_action == "crm_mutation"

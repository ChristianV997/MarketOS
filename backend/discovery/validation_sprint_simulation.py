"""Offline projection of the existing advisory validation plan.

Accepts supplied domain records only. No registry loader or execution entry point
is called. Results are previews, not evidence of completed service work or
permission to execute. The stateful runner remains separately fail-closed.
"""
from collections.abc import Mapping
from copy import deepcopy

from .validation_sprint_runner import PLAN_OBJECTIVE, plan_validation_sprint


def simulate_validation_sprint(
    candidates, *, service_plan_snapshot, evidence_records=(), workspace_id="default", requested_ids=None,
    title="Opportunity Validation Sprint", objective=PLAN_OBJECTIVE, limit=10,
    learning_context=None, acknowledged_learning_for=(), budgets=None,
    portfolio=None, runaway=None,
):
    """Return a detached, non-executable projection of the canonical plan.

    The service snapshot maps opportunity IDs to previously recorded service
    names. It is unverified: no service implementations are imported or probed.
    Missing entries fail closed. Policy and learning inputs are fixtures, not approvals. No
    ``authorized`` or transition switch is accepted. The plan ID identifies the
    advisory plan; it is not a run binding or approval token.
    """
    if not isinstance(service_plan_snapshot, Mapping):
        raise ValueError("service_plan_snapshot must be a mapping")
    # Preserve repeated-object identity for the planner's duplicate checks.
    snapshot = deepcopy((
        tuple(candidates), tuple(evidence_records),
        None if requested_ids is None else tuple(requested_ids),
        learning_context, tuple(acknowledged_learning_for),
        None if budgets is None else tuple(budgets), portfolio, runaway, service_plan_snapshot,
    ))
    (candidates, evidence, requested, learning, acknowledged, budgets,
     portfolio, runaway, service_plan_snapshot) = snapshot
    plan = plan_validation_sprint(
        candidates, workspace_id=workspace_id, requested_ids=requested,
        title=title, objective=objective, limit=limit, evidence_records=evidence,
        learning_context=learning, acknowledged_learning_for=acknowledged,
        budgets=budgets, portfolio=portfolio, runaway=runaway,
        _offline_service_plan_snapshot=service_plan_snapshot,
    ).to_dict()
    # The planner's advisory handoff describes a stateful callable. Do not
    # expose that payload in the simulation interface.
    plan.pop("execution_handoff", None)
    return {
        "simulation_only": True,
        "execution_authorized": False,
        "service_contracts_verified": False,
        "plan": plan,
        "effects": {
            "stateful_runner_invoked": False,
            "service_executor_invocations": 0,
            "registry_writes": 0,
            "opportunity_stage_transitions": 0,
            "obsidian_writes": 0,
            "provider_calls": False,
            "network_calls": False,
        },
    }

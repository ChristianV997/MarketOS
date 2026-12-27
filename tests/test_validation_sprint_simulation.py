"""Offline-only regression tests; also runnable with unittest discovery."""
import builtins
import importlib
import io
import json
import os
import socket
import unittest
from contextlib import ExitStack
from copy import deepcopy
from unittest.mock import patch

from backend.discovery import validation_sprint_runner as runner
from backend.discovery import validation_service_plan
from backend.discovery.opportunity_pipeline import Opportunity
from backend.discovery.opportunity_registry import OpportunityRegistry
from backend.discovery.discovery_registry import DiscoveryRegistry
from backend.discovery.validation_sprint_registry import ValidationSprintRegistry
from backend.discovery.validation_sprint_simulation import simulate_validation_sprint
from backend.organization.report_registry import ReportRegistry
from backend.organization.service_contract import ServiceContractRegistry


class Evidence:
    evidence_id = "ev-1"
    provenance = {"not_real_market_data": True}


def opportunity(oid="a", workspace="default", stage="validation_ready"):
    return Opportunity(oid, workspace, "product_hypothesis", "Desk lamp", "Desk",
                       stage=stage, score=80, confidence=0.8, evidence_ids=["ev-1"],
                       metadata={"price": 40, "product": {"sku": "fixture"}, "offer": {"price": 40}})


def forbidden(*args, **kwargs):
    raise AssertionError("offline simulation reached a forbidden operation")


def simulate(candidates, **kwargs):
    candidates = list(candidates)
    kwargs.setdefault("service_plan_snapshot", {
        x.opportunity_id: ["product_research", "customer_intelligence", "profit_stack_advisor"]
        for x in candidates
    })
    return simulate_validation_sprint(candidates, **kwargs)


def read_only_open(original):
    def guarded(file, mode="r", *args, **kwargs):
        if any(flag in mode for flag in "wax+"):
            forbidden()
        return original(file, mode, *args, **kwargs)
    return guarded


def no_execution_imports(original):
    def guarded(name, *args, **kwargs):
        if name.startswith(("backend.obsidian", "backend.organization.planner_executor_reviewer",
                            "backend.organization.service_adapters", "services.")):
            forbidden()
        return original(name, *args, **kwargs)
    return guarded


class SimulationTests(unittest.TestCase):
    def test_projection_is_deterministic_and_does_not_mutate_inputs(self):
        candidates = [opportunity("a"), opportunity("b")]
        before = deepcopy([x.to_dict() for x in candidates])
        first = simulate(candidates, evidence_records=[Evidence()])
        second = simulate(reversed(candidates), evidence_records=[Evidence()])
        self.assertEqual(first, second)
        self.assertEqual(before, [x.to_dict() for x in candidates])
        self.assertTrue(first["simulation_only"])
        self.assertFalse(first["execution_authorized"])
        self.assertFalse(first["service_contracts_verified"])
        self.assertNotIn("execution_handoff", first["plan"])
        self.assertTrue(first["plan"]["targets"])
        self.assertTrue(all(not t["scorecard_preview"]["metadata"]["registered"]
                            for t in first["plan"]["targets"]))
        json.dumps(first)

    def test_forbidden_effects_with_mixed_and_missing_inputs(self):
        candidates = [opportunity(), opportunity("foreign", workspace="other"),
                      opportunity("early", stage="discovered")]
        with ExitStack() as stack:
            for name in ("run_validation_sprint", "run_planner_executor_reviewer",
                         "get_opportunity_registry", "get_discovery_registry",
                         "get_validation_sprint_registry", "get_report_registry", "build_validation_service_plan"):
                stack.enter_context(patch.object(runner, name, forbidden))
            stack.enter_context(patch.object(validation_service_plan, "get_service_contract_registry", forbidden))
            stack.enter_context(patch.object(ServiceContractRegistry, "register", forbidden))
            for cls, names in ((OpportunityRegistry, ("register_opportunity", "update_opportunity", "register_transition", "save")),
                               (DiscoveryRegistry, ("register_evidence", "save")),
                               (ValidationSprintRegistry, ("register_sprint", "update_sprint", "register_scorecard", "save")),
                               (ReportRegistry, ("register", "register_portfolio_report", "save"))):
                for name in names:
                    stack.enter_context(patch.object(cls, name, forbidden))
            stack.enter_context(patch.object(socket, "create_connection", forbidden))
            stack.enter_context(patch.object(socket.socket, "connect", forbidden))
            stack.enter_context(patch.object(os, "mkdir", forbidden))
            stack.enter_context(patch.object(os, "replace", forbidden))
            stack.enter_context(patch.object(builtins, "__import__", no_execution_imports(builtins.__import__)))
            stack.enter_context(patch.object(importlib, "import_module", no_execution_imports(importlib.import_module)))
            stack.enter_context(patch.object(builtins, "open", read_only_open(builtins.open)))
            stack.enter_context(patch.object(io, "open", read_only_open(io.open)))
            result = simulate(candidates, evidence_records=[Evidence()],
                              requested_ids=["a", "foreign", "early", "missing"])
        targets = {t["opportunity_id"]: t for t in result["plan"]["targets"]}
        self.assertEqual(targets["foreign"]["reasons"], ["workspace_mismatch"])
        self.assertEqual(targets["missing"]["reasons"], ["opportunity_not_found"])
        self.assertEqual(targets["early"]["status"], "ineligible")
        self.assertEqual(result["effects"]["registry_writes"], 0)

    def test_no_authorization_switch_and_stateful_runner_always_blocks(self):
        class TruthBomb:
            def __bool__(self):
                raise AssertionError("caller authorization must not be evaluated")

        with patch.object(runner, "select_validation_targets", forbidden), \
             patch.object(runner, "get_validation_sprint_registry", forbidden), \
             patch.object(runner, "run_planner_executor_reviewer", forbidden):
            for authorized in (False, True, TruthBomb()):
                for transitions in (False, True):
                    result = runner.run_validation_sprint(authorized=authorized, apply_transitions=transitions)
                    self.assertEqual(result["blocked_reasons"], ["execution_not_authorized"])
                    self.assertFalse(result["execution_authorized"])
        with self.assertRaises(TypeError):
            simulate_validation_sprint([], service_plan_snapshot={}, authorized=True)
        with self.assertRaises(TypeError):
            simulate_validation_sprint([], service_plan_snapshot={}, apply_transitions=True)

    def test_missing_evidence_and_duplicate_records_remain_ineligible(self):
        result = simulate([opportunity("a"), opportunity("dup"), opportunity("dup")])
        targets = {t["opportunity_id"]: t for t in result["plan"]["targets"]}
        self.assertEqual(targets["a"]["status"], "ineligible")
        self.assertEqual(targets["dup"]["reasons"], ["duplicate_opportunity_records"])

    def test_snapshot_is_required_unverified_and_cannot_invent_services(self):
        with self.assertRaises(ValueError):
            simulate_validation_sprint([opportunity()], service_plan_snapshot=None)
        with self.assertRaises(ValueError):
            simulate_validation_sprint([opportunity()], service_plan_snapshot={"a": ["unknown"]})
        result = simulate_validation_sprint([opportunity()], evidence_records=[Evidence()], service_plan_snapshot={})
        self.assertEqual(result["plan"]["targets"][0]["status"], "ineligible")
        self.assertIn("offline_service_contract_snapshot_unverified", result["plan"]["warnings"])

    def test_snapshot_cannot_override_budget_governance(self):
        from evaluation.companyos.resource_execution_governor import ResourceBudget

        budget = ResourceBudget("report_generation_quota", "finance", "internal-companyos", "monthly",
                                3.0, 0.0, 0.0, "reports", 3.0, 3.0, 3.0)
        result = simulate([opportunity("a"), opportunity("b")], evidence_records=[Evidence()], budgets=[budget])
        targets = {t["opportunity_id"]: t for t in result["plan"]["targets"]}
        self.assertEqual(targets["a"]["status"], "planned")
        self.assertEqual(targets["b"]["status"], "blocked")
        self.assertIn("hard cap or aggregate planned budget exceeded", targets["b"]["reasons"])
        self.assertFalse(result["execution_authorized"])


if __name__ == "__main__":
    unittest.main()

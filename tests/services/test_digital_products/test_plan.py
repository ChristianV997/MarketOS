"""Tests for services.digital_products.plan.build_digital_product_plan."""
import json

import backend.core.persistence as pers
import pytest
from backend.workspaces.artifact_store import ArtifactStore
from backend.workspaces.registry import get_workspace_registry
from services.digital_products.plan import build_digital_product_plan
from services.digital_products.schemas import DigitalProductPlan


@pytest.fixture(autouse=True)
def _isolated(monkeypatch, tmp_path):
    monkeypatch.setattr(pers, "STATE_DIR", str(tmp_path))


def test_returns_plan_and_completed_envelope():
    plan, envelope = build_digital_product_plan(
        "My Playbook", target_customer="marketers", price=99.0, target_buyers=5, has_existing_audience=True,
    )
    assert isinstance(plan, DigitalProductPlan)
    assert plan.offer["offer_name"] == "My Playbook"
    assert plan.validation["verdict"] == "strong"
    assert plan.launch_checklist
    assert plan.margin
    assert plan.margin["retail_price"] == 99.0
    assert envelope.service_name == "digital_products"
    assert envelope.status == "completed"


def test_saved_to_artifact_store():
    plan, envelope = build_digital_product_plan("Thing", price=99.0)
    workspace = get_workspace_registry().get(envelope.workspace_id)
    assert workspace is not None
    saved = ArtifactStore(workspace).load(envelope.experiment_id, "result.json")
    assert saved == plan.to_dict()


def test_decision_criteria_present():
    plan, _ = build_digital_product_plan("Thing", price=99.0)
    assert {"kill", "iterate", "scale"} <= plan.decision_criteria.keys()


def test_invalid_conversion_rate_blocks_paid_traffic_checklist_and_persists_unknown():
    plan, envelope = build_digital_product_plan("Thing", price=99.0, assumed_conversion_rate_pct=0)
    assert plan.validation["verdict"] == "unsafe"
    assert plan.validation["required_traffic_estimate"] is None
    assert plan.validation["traffic_estimate_status"] == "unavailable"
    assert not next(item for item in plan.launch_checklist if "paid traffic" in item["item"])["done"]
    assert not next(item for item in plan.launch_checklist if "scenario calculated" in item["item"])["done"]
    workspace = get_workspace_registry().get(envelope.workspace_id)
    saved = ArtifactStore(workspace).load(envelope.experiment_id, "result.json")
    assert saved["validation"] == plan.validation


@pytest.mark.parametrize("price", [float("inf"), float("-inf"), float("nan")])
def test_non_finite_price_is_treated_as_unset(price):
    plan, envelope = build_digital_product_plan("Thing", target_customer="x", price=price)
    assert plan.offer["price"] == 0.0
    assert {"item": "price is set", "done": False} in plan.launch_checklist
    assert plan.validation["verdict"] == "unsafe"
    json.dumps(plan.to_dict(), allow_nan=False)
    json.dumps(envelope.inputs, allow_nan=False)

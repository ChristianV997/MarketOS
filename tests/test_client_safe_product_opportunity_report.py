from __future__ import annotations

import copy
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

import backend.core.persistence as persistence
import backend.workspaces.registry as registry_module
import services.client_safe_product_opportunity_report as report_module
from backend.workspaces.client_workspace import ClientWorkspace
from backend.workspaces.registry import WorkspaceRegistry
from services.client_safe_product_opportunity_report import (
    ClientSafeProductOpportunityReportError,
    build_client_safe_product_opportunity_report,
)


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "opportunity_discovery" / "product_complete.json"


@pytest.fixture(autouse=True)
def isolated_registry(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(persistence, "STATE_DIR", str(tmp_path))
    monkeypatch.setattr(registry_module, "_registry", None)


def payload() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def registered_workspace(tmp_path: Path) -> tuple[ClientWorkspace, WorkspaceRegistry]:
    registry = WorkspaceRegistry(str(tmp_path / "workspaces.json"))
    workspace = registry.register(ClientWorkspace(workspace_id="client-alpha", name="Client Alpha", workspace_type="client_service"))
    return workspace, registry


def test_projection_uses_canonical_synthesis_and_exports_allowlisted_evidence() -> None:
    workspace, registry = registered_workspace(Path(persistence.STATE_DIR))
    source = payload()
    source["candidates"][0]["evidence"].append(
        {
            "evidence_id": "desk-attention",
            "area": "consumer_attention",
            "status": "observed_fact",
            "evidence_class": "manual",
            "source_type": "operator",
            "source_ref": "manual://attention/desk-lamp",
            "freshness": "stale",
        }
    )

    result = build_client_safe_product_opportunity_report("evaluate", source, workspace=workspace, registry=registry)
    body = result.to_dict()
    candidate = body["candidates"][0]

    assert candidate["candidate_id"] == "desk-lamp"
    assert candidate["evidence_by_pillar"]["marketplace"][0]["source_ref"] == "fixture://market/desk-lamp"
    assert [item["source_ref"] for item in candidate["evidence_by_pillar"]["supplier"]] == [
        "derived://economics/desk-lamp",
        "manual://supplier/desk-lamp",
    ]
    assert candidate["evidence_by_pillar"]["consumer_attention"][0]["evidence_age"] == "stale"
    # Coverage is optional until the upstream read-model contract is present,
    # but any present pillars remain bounded by the client projection.
    coverage = candidate["evidence_coverage"]
    assert set(coverage).issubset(
        {"marketplace", "supplier", "consumer_attention"}
    )
    if coverage:
        assert coverage["marketplace"]["evidence_refs"][0]["source_ref"] == "fixture://market/desk-lamp"
        assert coverage["supplier"]["manual_imported"] is True
        assert coverage["consumer_attention"]["evidence_refs"][0]["source_ref"] == "manual://attention/desk-lamp"
        assert coverage["consumer_attention"]["stale"] is True
    assert candidate["evidence_classes"] == ["derived", "fixture", "manual"]
    assert candidate["economics"]["currency_boundaries"] == {
        "currencies": ["MXN"],
        "mixed_currency": False,
        "conversion_applied": False,
    }
    assert body["authorities"]["synthesis"].endswith("build_product_opportunity_synthesis")
    assert candidate["ranking"]["authority"].endswith("build_product_opportunity_synthesis")
    assert candidate["economics"]["scenarios"]
    assert set(result.export.payload) == {
        "workspace_id", "status", "blockers", "evidence_required", "approvals_required", "next_actions",
    }
    assert result.export.payload["workspace_id"] == workspace.workspace_id
    evidence_required = result.export.payload["evidence_required"][0]
    assert evidence_required["candidate_id"] == candidate["candidate_id"]
    assert evidence_required["evidence_coverage"] == coverage
    assert "name" not in evidence_required
    assert result.export.evidence_state == "requires_review"

    encoded = json.dumps(body, sort_keys=True).lower()
    assert "reports" not in encoded
    assert "prompt" not in encoded
    assert "formula" not in encoded
    assert "raw payload" not in encoded
    assert '"credentials_present": false' in encoded
    assert "sk_live_" not in encoded
    assert "bearer " not in encoded


def test_coverage_projection_allowlists_nested_fields_and_bounds_references(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    workspace, registry = registered_workspace(tmp_path)
    source = payload()
    owner = build_client_safe_product_opportunity_report
    original_read_model = report_module.build_owner_opportunity_read_model
    owner_body = original_read_model("evaluate", source, workspace=workspace, registry=registry).to_dict()
    coverage = owner_body["opportunities"][0].setdefault("evidence_coverage", {})
    coverage.setdefault("marketplace", {})
    coverage["marketplace"]["internal_prompt"] = "sk_live_nested_canary"
    coverage["unexpected_nested"] = {"raw_payload": "do not export"}
    coverage["marketplace"]["evidence_refs"] = [
        {
            "evidence_id": f"market-{index}",
            "source_type": "fixture",
            "source_ref": f"fixture://market/{index}",
            "evidence_class": "fixture",
            "freshness": "current",
            "status": "observed_fact",
            **({} if index == 0 else {"conflicting": False}),
            "internal_formula": "hidden",
        }
        for index in range(40)
    ]
    monkeypatch.setattr(
        report_module,
        "build_owner_opportunity_read_model",
        lambda *args, **kwargs: SimpleNamespace(to_dict=lambda: owner_body),
    )

    result = owner("evaluate", source, workspace=workspace, registry=registry)
    candidate = result.to_dict()["candidates"][0]
    marketplace = candidate["evidence_coverage"]["marketplace"]

    assert len(marketplace["evidence_refs"]) == 32
    assert marketplace["evidence_refs_truncated"] is True
    assert "internal_prompt" not in marketplace
    assert "unexpected_nested" not in candidate["evidence_coverage"]
    assert all("internal_formula" not in reference for reference in marketplace["evidence_refs"])
    assert "conflicting" not in marketplace["evidence_refs"][0]
    assert "sk_live_nested_canary" not in json.dumps(result.to_dict(), sort_keys=True)
    assert result.export.payload["evidence_required"][0]["evidence_coverage"] == candidate["evidence_coverage"]


def test_missing_cost_remains_unknown_while_explicit_zero_remains_present(tmp_path: Path) -> None:
    workspace, registry = registered_workspace(tmp_path)
    missing = payload()
    missing["candidates"][0]["economics"]["product_cost"] = None
    missing_result = build_client_safe_product_opportunity_report("evaluate", missing, workspace=workspace, registry=registry)
    missing_economics = missing_result.to_dict()["candidates"][0]["economics"]
    assert "product_cost" in missing_economics["missing_inputs"]

    explicit_zero = payload()
    explicit_zero["candidates"][0]["economics"]["product_cost"] = {
        "amount": "0",
        "currency": "MXN",
        "source": "manual",
        "provenance": "manual",
        "evidence_state": "observed",
    }
    explicit_zero["candidates"][0]["economics"]["assumptions"]["supplier_shipping"]["amount"] = "0"
    zero_result = build_client_safe_product_opportunity_report("evaluate", explicit_zero, workspace=workspace, registry=registry)
    zero_economics = zero_result.to_dict()["candidates"][0]["economics"]
    assert "product_cost" not in zero_economics["missing_inputs"]
    assert zero_economics["assumptions"]["supplier_shipping"]["amount"] == "0"


def test_foreign_workspace_and_payload_selector_fail_closed(tmp_path: Path) -> None:
    workspace, registry = registered_workspace(tmp_path)
    forged = ClientWorkspace(workspace_id=workspace.workspace_id, name="Forged", workspace_type="client_service")
    with pytest.raises(ClientSafeProductOpportunityReportError, match="identity_rejected"):
        build_client_safe_product_opportunity_report("evaluate", payload(), workspace=forged, registry=registry)

    mismatched = payload()
    mismatched["workspace_id"] = "client-other"
    with pytest.raises(ClientSafeProductOpportunityReportError, match="workspace_mismatch"):
        build_client_safe_product_opportunity_report("evaluate", mismatched, workspace=workspace, registry=registry)


def test_raw_internal_canary_is_rejected_without_reflection(tmp_path: Path) -> None:
    workspace, registry = registered_workspace(tmp_path)
    unsafe = payload()
    unsafe["candidates"][0]["metadata"]["prompt"] = "do not expose this canary"
    with pytest.raises(ClientSafeProductOpportunityReportError) as exc_info:
        build_client_safe_product_opportunity_report("evaluate", unsafe, workspace=workspace, registry=registry)
    assert exc_info.value.code == "sensitive_field_rejected"
    assert "do not expose" not in str(exc_info.value)


def test_secret_shaped_candidate_values_do_not_reach_the_report(tmp_path: Path) -> None:
    workspace, registry = registered_workspace(tmp_path)
    unsafe = payload()
    unsafe["candidates"][0]["name"] = "sk_live_not_a_keyword_shape"
    with pytest.raises(ClientSafeProductOpportunityReportError) as exc_info:
        build_client_safe_product_opportunity_report("evaluate", unsafe, workspace=workspace, registry=registry)
    assert exc_info.value.code == "sensitive_value_rejected"
    assert "sk_live_not_a_keyword_shape" not in str(exc_info.value)


def test_report_and_markdown_are_deterministic(tmp_path: Path) -> None:
    workspace, registry = registered_workspace(tmp_path)
    first = build_client_safe_product_opportunity_report("evaluate", payload(), workspace=workspace, registry=registry)
    second = build_client_safe_product_opportunity_report("evaluate", copy.deepcopy(payload()), workspace=workspace, registry=registry)
    assert first.to_dict() == second.to_dict()
    assert first.markdown == second.markdown


_TRUSTOS_ONLY_VALUES = ("client-beta", "ghp_abcdefghijklmnopqrstuvwxyz0123456789")


@pytest.mark.parametrize("unsafe_value", _TRUSTOS_ONLY_VALUES)
@pytest.mark.parametrize(
    "field", ["name", "category", "next_action", "evidence_gaps", "ranking", "blockers", "run_id"]
)
def test_values_outside_the_export_envelope_are_leakage_checked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, field: str, unsafe_value: str
) -> None:
    workspace, registry = registered_workspace(tmp_path)
    registry.register(ClientWorkspace(workspace_id="client-beta", name="Client Beta", workspace_type="client_service"))
    read_model = report_module.build_owner_opportunity_read_model(
        "evaluate", payload(), workspace=workspace, registry=registry
    ).to_dict()
    opportunity = read_model["opportunities"][0]
    text = f"Follow up with {unsafe_value}"
    if field == "run_id":
        read_model["run_id"] = unsafe_value
    elif field in {"evidence_gaps", "blockers"}:
        opportunity[field] = [text]
    elif field == "ranking":
        opportunity[field] = {"score": 0.5, "authority": text}
    else:
        opportunity[field] = text
    monkeypatch.setattr(
        report_module,
        "build_owner_opportunity_read_model",
        lambda *args, **kwargs: SimpleNamespace(to_dict=lambda: read_model),
    )

    with pytest.raises(ClientSafeProductOpportunityReportError) as exc_info:
        build_client_safe_product_opportunity_report("evaluate", payload(), workspace=workspace, registry=registry)

    assert unsafe_value not in str(exc_info.value)


def test_foreign_workspace_id_in_candidate_name_is_rejected(tmp_path: Path) -> None:
    workspace, registry = registered_workspace(tmp_path)
    registry.register(ClientWorkspace(workspace_id="client-beta", name="Client Beta", workspace_type="client_service"))
    unsafe = payload()
    unsafe["candidates"][0]["name"] = "Desk lamp sourced for client-beta"

    with pytest.raises(ClientSafeProductOpportunityReportError, match="sensitive_value_rejected"):
        build_client_safe_product_opportunity_report("evaluate", unsafe, workspace=workspace, registry=registry)


@pytest.mark.parametrize(
    ("field", "text"),
    [
        ("name", "Cookie cutter set"),
        ("name", "Ring bearer pillow"),
        ("name", "Strategy board game"),
        ("name", "Writing prompt cards"),
        ("name", "Arcade token holder"),
        ("name", "Salt / pepper grinder"),
        ("name", "SK-II facial essence"),
        ("name", "Desk-organizer and task-lamp bundle"),
        ("category", "Home & Kitchen / Bakeware"),
        ("name", "Token holder"),
        ("name", "Internal frame hiking backpack"),
        ("name", "Yoga session timer"),
        ("name", "Credential lanyard"),
    ],
)
def test_ordinary_product_text_is_not_rejected(tmp_path: Path, field: str, text: str) -> None:
    workspace, registry = registered_workspace(tmp_path)
    registry.register(ClientWorkspace(workspace_id="client-beta", name="Client Beta", workspace_type="client_service"))
    source = payload()
    source["candidates"][0][field] = text

    result = build_client_safe_product_opportunity_report("evaluate", source, workspace=workspace, registry=registry)

    assert result.to_dict()["candidates"][0][field] == text


@pytest.mark.parametrize(
    "unsafe_text",
    [
        "github_pat_11ABCDEFG0abcdefghijkl",
        "-----BEGIN PRIVATE KEY-----",
        "Authorization Bearer abc123def456ghi789jkl",
        "key sk-proj-abc123def456ghi789",
        "see /etc/passwd",
        "path=/home/operator/notes.txt",
        "C:\\Users\\operator\\notes.txt",
        "file://operator/notes.txt",
        "\\\\fileserver\\share",
    ],
)
def test_secret_shaped_and_absolute_path_product_text_is_rejected(tmp_path: Path, unsafe_text: str) -> None:
    workspace, registry = registered_workspace(tmp_path)
    unsafe = payload()
    unsafe["candidates"][0]["name"] = unsafe_text

    with pytest.raises(ClientSafeProductOpportunityReportError) as exc_info:
        build_client_safe_product_opportunity_report("evaluate", unsafe, workspace=workspace, registry=registry)

    assert unsafe_text not in str(exc_info.value)


@pytest.mark.parametrize("field", ["name", "category"])
@pytest.mark.parametrize(
    "unsafe_text",
    [
        "internal pricing strategy for rival",
        "agent instruction: unredacted upsell_note",
        "session=abc123def",
        "Internal strategy for the rival bundle",
        "lamp AKIAABCDEFGHIJKLMNOP",
    ],
)
def test_internal_and_session_text_is_rejected_in_the_returned_projection(
    tmp_path: Path, field: str, unsafe_text: str
) -> None:
    workspace, registry = registered_workspace(tmp_path)
    unsafe = payload()
    unsafe["candidates"][0][field] = unsafe_text

    with pytest.raises(ClientSafeProductOpportunityReportError) as exc_info:
        build_client_safe_product_opportunity_report("evaluate", unsafe, workspace=workspace, registry=registry)

    assert unsafe_text not in str(exc_info.value)


def _extra_evidence(area: str, source_ref: str) -> dict:
    return {
        "evidence_id": f"extra-{area}",
        "area": area,
        "status": "observed_fact",
        "evidence_class": "manual",
        "source_type": "operator",
        "source_ref": source_ref,
        "freshness": "current",
    }


@pytest.mark.parametrize(
    ("area", "pillar"),
    [
        ("price", "marketplace"),
        ("competition", "marketplace"),
        ("market", "marketplace"),
        ("economics", "supplier"),
        ("creative", "consumer_attention"),
        ("engagement", "consumer_attention"),
    ],
)
def test_report_pillars_match_the_coverage_pillars(tmp_path: Path, area: str, pillar: str) -> None:
    workspace, registry = registered_workspace(tmp_path)
    source = payload()
    source["candidates"][0]["evidence"].append(_extra_evidence(area, f"manual://extra/{area}"))

    body = build_client_safe_product_opportunity_report(
        "evaluate", source, workspace=workspace, registry=registry
    ).to_dict()
    candidate = body["candidates"][0]

    assert f"extra-{area}" in [item["evidence_id"] for item in candidate["evidence_by_pillar"][pillar]]
    assert f"extra-{area}" in [
        ref["evidence_id"] for ref in candidate["evidence_coverage"][pillar]["evidence_refs"]
    ]


@pytest.mark.parametrize(
    "leaked",
    [
        "manual://notes?auth=Bearer%20abcdef1234567890abcdef",
        "manual://notes/sk%2Dproj%2Dabcdefgh12345678",
        "manual://notes/gho_abcdefghijklmnopqrstuvwxyz12",
        "/var/private/supplier.csv",
    ],
)
def test_newly_listed_pillar_rows_pass_the_same_leak_checks(tmp_path: Path, leaked: str) -> None:
    workspace, registry = registered_workspace(tmp_path)
    source = payload()
    source["candidates"][0]["evidence"].append(_extra_evidence("price", leaked))

    with pytest.raises(ClientSafeProductOpportunityReportError):
        build_client_safe_product_opportunity_report(
            "evaluate", source, workspace=workspace, registry=registry
        )


@pytest.mark.parametrize("name", [
    "Cookie cutter set", "Strategy board game", "Writing prompt cards", "Arcade token holder",
    "Ring bearer pillow", "Salt / pepper grinder", "SK-II facial essence", "Class set of desk lamps",
])
def test_ordinary_product_names_do_not_trigger_secret_boundary(tmp_path: Path, name: str) -> None:
    workspace, registry = registered_workspace(tmp_path)
    source = payload()
    source["candidates"][0]["name"] = name
    result = build_client_safe_product_opportunity_report("evaluate", source, workspace=workspace, registry=registry)
    assert result.report["candidates"][0]["name"] == name
    assert "name" not in result.export.payload["evidence_required"][0]


@pytest.mark.parametrize("candidate_id", ["cookie-cutter-set", "token-holder"])
def test_reserved_word_candidate_ids_remain_in_report_with_opaque_export_ref(
    tmp_path: Path, candidate_id: str
) -> None:
    workspace, registry = registered_workspace(tmp_path)
    source = payload()
    source["candidates"][0]["candidate_id"] = candidate_id

    result = build_client_safe_product_opportunity_report(
        "evaluate", source, workspace=workspace, registry=registry
    )
    candidate = result.to_dict()["candidates"][0]
    exported = result.export.payload["evidence_required"][0]

    assert candidate["candidate_id"] == candidate_id
    assert "candidate_id" not in exported
    assert exported["candidate_id_redacted"] is True
    assert isinstance(exported["candidate_ref"], str)


def test_ranked_candidate_ids_use_the_same_opaque_id_boundary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    workspace, registry = registered_workspace(tmp_path)
    source = payload()
    source["candidates"][0]["candidate_id"] = "token-holder"
    model = report_module.build_owner_opportunity_read_model(
        "evaluate", source, workspace=workspace, registry=registry
    ).to_dict()
    model["ranked_candidate_ids"] = ["token-holder"]
    monkeypatch.setattr(
        report_module,
        "build_owner_opportunity_read_model",
        lambda *args, **kwargs: SimpleNamespace(to_dict=lambda: model),
    )

    result = build_client_safe_product_opportunity_report(
        "evaluate", source, workspace=workspace, registry=registry
    )

    assert result.report["ranked_candidate_ids"] == ["token-holder"]
    assert "candidate_id" not in result.export.payload["evidence_required"][0]


@pytest.mark.parametrize("candidate_id", ["sk_live_canary123"])
def test_unsafe_candidate_ids_remain_fail_closed(tmp_path: Path, candidate_id: str) -> None:
    workspace, registry = registered_workspace(tmp_path)
    source = payload()
    source["candidates"][0]["candidate_id"] = candidate_id

    with pytest.raises(ClientSafeProductOpportunityReportError, match="sensitive_value_rejected"):
        build_client_safe_product_opportunity_report(
            "evaluate", source, workspace=workspace, registry=registry
        )


@pytest.mark.parametrize("name", ["def reveal_secret(): pass", "class InternalPlan:"])
def test_code_shaped_display_values_are_rejected(tmp_path: Path, name: str) -> None:
    workspace, registry = registered_workspace(tmp_path)
    source = payload()
    source["candidates"][0]["name"] = name

    with pytest.raises(ClientSafeProductOpportunityReportError, match="sensitive_value_rejected"):
        build_client_safe_product_opportunity_report(
            "evaluate", source, workspace=workspace, registry=registry
        )


def test_full_projection_uses_canonical_trustos_leakage_boundary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    workspace, registry = registered_workspace(tmp_path)
    monkeypatch.setattr(report_module, "check_workspace_leakage", lambda *args, **kwargs: (object(),))

    with pytest.raises(ClientSafeProductOpportunityReportError, match="sensitive_value_rejected"):
        build_client_safe_product_opportunity_report(
            "evaluate", payload(), workspace=workspace, registry=registry
        )


@pytest.mark.parametrize("field", ["name", "category", "next_action", "ranking", "evidence_classes", "run_id", "safety"])
@pytest.mark.parametrize("canary", ["internal scoring canary", "source code canary", "client-beta", "sk_live_canary123"])
def test_full_projection_canaries_fail_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, field: str, canary: str
) -> None:
    workspace, registry = registered_workspace(tmp_path)
    registry.register(ClientWorkspace(workspace_id="client-beta", name="Client Beta", workspace_type="client_service"))
    model = report_module.build_owner_opportunity_read_model(
        "evaluate", payload(), workspace=workspace, registry=registry
    ).to_dict()
    candidate = model["opportunities"][0]
    if field in {"run_id", "safety"}:
        model[field] = canary if field == "run_id" else {**model["safety"], "extra": canary}
    elif field == "ranking":
        candidate[field] = {**candidate[field], "extra": {"note": canary}}
    elif field == "evidence_classes":
        candidate[field] = [canary]
    else:
        candidate[field] = canary
    monkeypatch.setattr(report_module, "build_owner_opportunity_read_model",
                        lambda *args, **kwargs: SimpleNamespace(to_dict=lambda: model))
    with pytest.raises(ClientSafeProductOpportunityReportError) as exc_info:
        build_client_safe_product_opportunity_report("evaluate", payload(), workspace=workspace, registry=registry)
    assert canary not in str(exc_info.value)


def test_returned_projection_is_the_validated_snapshot(tmp_path: Path) -> None:
    workspace, registry = registered_workspace(tmp_path)
    result = build_client_safe_product_opportunity_report("evaluate", payload(), workspace=workspace, registry=registry)
    original = result.to_dict()
    result.report["candidates"][0]["name"] = "changed"
    result.export.payload["evidence_required"][0]["candidate_id"] = "changed"
    original["candidates"][0]["name"] = "changed"
    body = result.to_dict()
    export = body.pop("client_export")["payload"]["evidence_required"][0]
    assert export["candidate_id"] == "desk-lamp"
    assert export["evidence_coverage"] == body["candidates"][0]["evidence_coverage"]
    assert body["candidates"][0]["name"] != "changed"


@pytest.mark.parametrize("key", ["internal_scoring_formula", "raw_provider_payload", "source_code"])
def test_nested_projection_keys_are_checked_by_trustos(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, key: str
) -> None:
    workspace, registry = registered_workspace(tmp_path)
    model = report_module.build_owner_opportunity_read_model(
        "evaluate", payload(), workspace=workspace, registry=registry
    ).to_dict()
    model["opportunities"][0]["ranking"]["extra"] = {key: "canary"}
    monkeypatch.setattr(report_module, "build_owner_opportunity_read_model",
                        lambda *args, **kwargs: SimpleNamespace(to_dict=lambda: model))
    with pytest.raises(ClientSafeProductOpportunityReportError, match="sensitive_value_rejected") as exc_info:
        build_client_safe_product_opportunity_report("evaluate", payload(), workspace=workspace, registry=registry)
    assert key not in str(exc_info.value)
    assert "canary" not in str(exc_info.value)


@pytest.mark.parametrize("field", ["name", "category"])
@pytest.mark.parametrize(
    "text",
    [
        "Import coffee sampler",
        "Class A: amplifier stand",
        "Cookie cutter set",
        "Token holder",
        "Strategy board game",
        "Writing prompt cards",
    ],
)
def test_ordinary_product_text_reads_like_text_not_code_or_internal_content(
    tmp_path: Path, field: str, text: str
) -> None:
    workspace, registry = registered_workspace(tmp_path)
    source = payload()
    source["candidates"][0][field] = text

    body = build_client_safe_product_opportunity_report(
        "evaluate", source, workspace=workspace, registry=registry
    ).to_dict()

    assert body["candidates"][0][field] == text
    assert body["safety"]["credentials_present"] is False


@pytest.mark.parametrize("field", ["name", "category"])
@pytest.mark.parametrize(
    "text",
    [
        "internal_strategy for the rival",
        "Internal-pricing sheet",
        "cross-client learnings",
        "raw_payload dump",
        "source_code bundle",
        "def reveal_secret(): pass",
        "class InternalPlan:",
        "import os",
        "from os import environ",
        "const margin = 0.4",
    ],
)
def test_internal_and_code_text_variants_are_rejected(tmp_path: Path, field: str, text: str) -> None:
    workspace, registry = registered_workspace(tmp_path)
    source = payload()
    source["candidates"][0][field] = text

    with pytest.raises(ClientSafeProductOpportunityReportError) as exc_info:
        build_client_safe_product_opportunity_report("evaluate", source, workspace=workspace, registry=registry)

    assert text not in str(exc_info.value)


@pytest.mark.parametrize("candidate_id", ["pricing_note", "upsell_note", "agent_instruction", "cross-client"])
def test_internal_marker_candidate_ids_are_rejected(tmp_path: Path, candidate_id: str) -> None:
    workspace, registry = registered_workspace(tmp_path)
    source = payload()
    source["candidates"][0]["candidate_id"] = candidate_id

    with pytest.raises(ClientSafeProductOpportunityReportError):
        build_client_safe_product_opportunity_report("evaluate", source, workspace=workspace, registry=registry)


@pytest.mark.parametrize(
    "value",
    ["rival strategy", "scoring heuristic", "system prompt", "session token"],
)
def test_word_level_screen_still_applies_to_non_product_fields(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    workspace, registry = registered_workspace(tmp_path)
    model = report_module.build_owner_opportunity_read_model(
        "evaluate", payload(), workspace=workspace, registry=registry
    ).to_dict()
    model["opportunities"][0]["ranking"]["note"] = value
    monkeypatch.setattr(report_module, "build_owner_opportunity_read_model",
                        lambda *args, **kwargs: SimpleNamespace(to_dict=lambda: model))

    with pytest.raises(ClientSafeProductOpportunityReportError, match="sensitive_value_rejected"):
        build_client_safe_product_opportunity_report("evaluate", payload(), workspace=workspace, registry=registry)


@pytest.mark.parametrize("credentials_present", [True, None, "no"])
def test_report_is_refused_unless_credentials_are_declared_absent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, credentials_present: object
) -> None:
    workspace, registry = registered_workspace(tmp_path)
    model = report_module.build_owner_opportunity_read_model(
        "evaluate", payload(), workspace=workspace, registry=registry
    ).to_dict()
    model["safety"]["credentials_present"] = credentials_present
    monkeypatch.setattr(report_module, "build_owner_opportunity_read_model",
                        lambda *args, **kwargs: SimpleNamespace(to_dict=lambda: model))

    with pytest.raises(ClientSafeProductOpportunityReportError, match="export_rejected"):
        build_client_safe_product_opportunity_report("evaluate", payload(), workspace=workspace, registry=registry)


@pytest.mark.parametrize(
    "text",
    [
        "internal_strategy: undercut them",
        "internal-pricing target",
        "Internal note: do not show the client",
        "source_code dump",
        "see ../../etc/passwd",
        "see ..\\..\\windows\\system32",
        "def score(x): return x",
        "from core.brain import sync",
    ],
)
def test_internal_or_code_shaped_text_never_reaches_the_client_report(text: str, tmp_path: Path) -> None:
    workspace, registry = registered_workspace(tmp_path)
    source = payload()
    source["candidates"][0]["category"] = text

    with pytest.raises(ClientSafeProductOpportunityReportError) as error:
        build_client_safe_product_opportunity_report("evaluate", source, workspace=workspace, registry=registry)

    assert error.value.code == "sensitive_value_rejected"


@pytest.mark.parametrize(
    "text",
    [
        "Internal frame backpack",
        "SK-II essence",
        "Cookie cutter set",
        "Token holder",
        "Class 10 SD card",
        "From Italy leather wallet",
        "Import duty calculator",
        "Function (black) shelf",
        "Sizes S..XL",
    ],
)
def test_ordinary_product_wording_still_reaches_the_client_report(text: str, tmp_path: Path) -> None:
    workspace, registry = registered_workspace(tmp_path)
    source = payload()
    source["candidates"][0]["category"] = text

    result = build_client_safe_product_opportunity_report("evaluate", source, workspace=workspace, registry=registry)

    assert result.to_dict()["candidates"][0]["category"] == text

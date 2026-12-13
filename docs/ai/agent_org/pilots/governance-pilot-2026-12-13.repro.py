"""Reproduce the behaviour behind the findings recorded in governance-pilot-2026-12-13.json.

Read-only: loads repository modules by file path and prints what they do as JSON. It changes nothing.

    python3 -I -B docs/ai/agent_org/pilots/governance-pilot-2026-12-13.repro.py

The `evaluation` package imports scipy in its __init__, so modules are loaded by file path
under empty stub parent packages. That runs the module code as written; only package
__init__ files are skipped.
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
import types
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO))


def load(name: str, rel: str):
    parts = name.split(".")
    for i in range(1, len(parts)):
        pkg = ".".join(parts[:i])
        if pkg not in sys.modules:
            stub = types.ModuleType(pkg)
            stub.__path__ = [str(REPO.joinpath(*parts[:i]))]
            sys.modules[pkg] = stub
    spec = importlib.util.spec_from_file_location(name, REPO / rel)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


observed: dict[str, object] = {}


def record(key: str, fn) -> None:
    try:
        observed[key] = fn()
    except Exception as exc:  # report, never hide
        observed[key] = {"error": f"{type(exc).__name__}: {exc}"}


ledger = load("evaluation.companyos.approval_ledger", "evaluation/companyos/approval_ledger.py")
gov = load("evaluation.companyos.resource_execution_governor", "evaluation/companyos/resource_execution_governor.py")
policy = load("backend.governance.approval_policy", "backend/governance/approval_policy.py")
proposal = load("backend.governance.proposal", "backend/governance/proposal.py")
decision = load("backend.governance.decision", "backend/governance/decision.py")
markers = load("evaluation.secret_markers", "evaluation/secret_markers.py")
risk = load("core.risk_rules", "core/risk_rules.py")


# W1-F1: caller-supplied status 'approved' on a live action type.
def w1_f1():
    req = ledger.make_request(approval_id="x", request_type="email_send", requested_by_agent="agent-x", status="approved")
    return {"status": req.status, "live_type": req.request_type in ledger.LIVE_ACTION_TYPES}


record("W1-F1", w1_f1)


# W1-F4: a decision for another proposal and workspace, with 'finance' in a free-text id, clears the gate.
def w1_f4():
    class Role:
        active = True
        role_type = "manager"
        max_budget_authority = 10.0
        requires_review_above = 1000.0

    p = proposal.Proposal(workspace_id="ws-a", requested_budget=5.0)
    foreign = decision.GovernanceDecision(proposal_id="other", workspace_id="ws-b", decided_by_agent_id="sales-agent-finance-risk-human", decision="approved")
    return {
        "no_decisions_allowed": policy.evaluate_proposal_approval(p, Role(), "ws-a")["allowed"],
        "foreign_decision_allowed": policy.evaluate_proposal_approval(p, Role(), "ws-a", prior_decisions=[foreign])["allowed"],
    }


record("W1-F4", w1_f4)


# W1-F6: serialized proposal restores straight into 'executing'.
record("W1-F6", lambda: {"from_dict_status": proposal.Proposal.from_dict({"workspace_id": "w", "status": "executing"}).status})


def _request(**kw):
    base = dict(request_id="g", action_type="launch_ad_experiment", domain="ads_content", owner_department="consumer_attention",
                workspace_id="internal-companyos", requested_amount=45, resource_type="ad_spend", hypothesis="h",
                success_metric="s", kill_threshold=0.01)
    base.update(kw)
    return gov.ExecutionDecisionRequest(**base)


# W3-F1: free-text approval_state counts as human approval.
record("W3-F1", lambda: {
    "not_requested": gov.evaluate_execution_request(_request()).outcome,
    "approved_text": gov.evaluate_execution_request(_request(approval_state="approved")).outcome,
})

# W3-F2: TrustOS gate is a denylist; TrustOS's own non-allow verdicts pass.
record("W3-F2", lambda: {v: gov.evaluate_execution_request(_request(approval_state="approved", trustos_decision=v)).outcome
                         for v in ("hard_block", "soft_block", "needs_professional_review", "deny")})


# W3-F3: NaN scale increment skips the finance approval.
def w3_f3():
    def scale(inc):
        r = _request(action_type="scale_ad_budget", metric_value=0.06, scale_threshold=0.05, approval_state="approved", max_scale_increment=inc)
        return gov.evaluate_execution_request(r).outcome
    return {"0.9": scale(0.9), "nan": scale(float("nan")), "-5": scale(-5.0)}


record("W3-F3", w3_f3)


# W3-F4: budget approval_required flag is computed but not used.
def w3_f4():
    res = gov.evaluate_execution_request(_request(requested_amount=30, approval_state="approved"))
    return {"outcome": res.outcome, "budget_approval_required": [b.approval_required for b in res.budget_checks]}


record("W3-F4", w3_f4)


# W3-F6: NaN ROAS falls through to elite_winner.
def w3_f6():
    d = risk.RiskRules().decide(float("nan"), 100.0, {"utm_campaign": "x", "orders_clean": True, "spend": 100, "clicks": 100})
    return {"action": d.action, "reason": d.reason, "new_budget": d.new_budget}


record("W3-F6", w3_f6)


# W1-F7, W2-F5, W3-F8: secret detectors miss common shapes.
def secrets():
    src = (REPO / "backend/workspaces/artifact_store.py").read_text()
    match = re.search(r"_SECRET_SHAPED_VALUE = re\.compile\((.*?)\n\)", src, re.S)
    artifact = eval("re.compile(" + match.group(1) + ")") if match else None  # literal pattern from source
    samples = {
        "sk-plain": "sk-" + "a" * 30, "sk-proj": "sk-proj-" + "a" * 30, "sk_live": "sk_live_" + "a" * 24,
        "ghp": "ghp_" + "a" * 36, "AKIA": "AKIAIOSFODNN7EXAMPLE", "xoxb": "xoxb-1234-5678-abcdefgh",
    }
    out = {}
    for key, value in samples.items():
        out[key] = {
            "ledger_W1-F7": bool(ledger._SENSITIVE_TEXT.search(value)),
            "artifact_store_W2-F5": bool(artifact.search(value)) if artifact else None,
            "secret_markers_W3-F8": markers.contains_boundary_prefixed_sk_token(value),
        }
    return out


record("secrets", secrets)

print(json.dumps(observed, indent=2, default=str))

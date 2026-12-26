"""Review-only budget decisions from the unreconciled legacy campaign log.

The legacy log cannot establish verified campaign/workspace/currency/period
contribution economics. Production holds current budgets for review. Fixed
ROAS bands survive solely as explicit simulations, never execution authority.
"""
from __future__ import annotations

import json
import logging
import math
import time
from pathlib import Path
from typing import Any, Mapping

from backend.core.persistence import load_json, state_path
from backend.optimization.campaign_budget_review import CampaignBudgetReviewRequest, review_campaign_budget

_log = logging.getLogger(__name__)

_DECISIONS_PATH = Path(state_path("scaling_decisions.jsonl"))

# Rule thresholds (env-tunable later if needed)
_SCALE_UP_ROAS = 2.0
_BREAKEVEN_ROAS = 1.0
_KILL_ROAS = 0.5
_SCALE_UP_MULT = 1.2
_SCALE_DOWN_MULT = 0.5
_MAX_GROWTH_MULT = 2.0
_MAX_DAILY_BUDGET = 500.0
_MIN_SPEND_FOR_DECISION = 20.0

# Simulated supplier reliability is explicitly passed, never provider-fetched.
_RELIABILITY_KILL_THRESHOLD = 0.5


def _finite(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _current_budgets() -> dict[str, float]:
    """campaign_id → daily budget.

    Merges the dropship launch snapshot with the orchestrator's in-process
    campaign registry (_campaign_artifacts) — campaigns launched via the
    playbook path (orchestrator._run_scaling) or AJO never appear in
    dropship.json, so without this merge their scaling decisions ran
    against a fabricated fallback baseline (spend / lookback_days) instead
    of the campaign's real tracked budget.
    """
    snapshot = load_json(state_path("dropship.json"), default={}) or {}
    budgets: dict[str, float] = {}
    for launch in snapshot.get("launches", []):
        for c in launch.get("campaigns", []):
            cid = c.get("campaign_id", "")
            if cid:
                budgets[cid] = float(c.get("budget", 0.0))

    try:
        from orchestrator.main import _campaign_artifacts
        for cid, artifact in _campaign_artifacts.items():
            if cid not in budgets:
                budgets[cid] = float(artifact.budget)
    except Exception:
        pass

    return budgets


def _adgroup_ids() -> dict[str, str]:
    """campaign_id -> Meta ad-set id, from the orchestrator's in-process
    campaign registry — needed by the live actuator since Meta's budget
    lives on the ad set, not the campaign. Lazy/guarded import so this
    module has no hard dependency on the orchestrator entrypoint (e.g.
    when used standalone or in isolated tests)."""
    try:
        from orchestrator.main import _campaign_artifacts
        return {cid: artifact.adgroup_id for cid, artifact in _campaign_artifacts.items()}
    except Exception:
        return {}


def compute_scaling_decisions(
    lookback_days: int = 3,
    min_spend_threshold: float = _MIN_SPEND_FOR_DECISION,
    *,
    shadow_simulation: bool = False,
    simulated_supplier_reliability: Mapping[str, float] | None = None,
    reviewed_campaign: CampaignBudgetReviewRequest | None = None,
) -> list[dict[str, Any]]:
    """Return review packets or explicitly requested historical simulations.

    Preserve raw diagnostic spend, revenue and ROAS, but never infer
    permission to alter a campaign from these unscoped metrics. Simulation
    supplier observations are keyed by campaign ID and never fetched.
    """
    if reviewed_campaign is not None:
        if shadow_simulation:
            raise ValueError("campaign review cannot be mixed with legacy shadow simulation")
        return [review_campaign_budget(reviewed_campaign)]

    from backend.metrics.campaign_metrics import campaign_performance

    budgets = _current_budgets()
    decisions: list[dict[str, Any]] = []
    for perf in campaign_performance(lookback_days=lookback_days):
        spend = perf["spend"]
        if not _finite(spend) or spend <= 0 or spend < min_spend_threshold:
            continue

        cid = perf["campaign_id"]
        roas, revenue = perf["roas"], perf["revenue"]
        current = budgets.get(cid)
        budget_source = "tracked"
        if not _finite(current) or current < 0:
            current = spend / max(lookback_days, 1)
            budget_source = "estimated_from_spend"

        action, new_budget = "maintain", current
        reason = "review required: verified scoped campaign contribution economics unavailable"
        mode = "review_required"
        if shadow_simulation and _finite(roas):
            mode = "shadow_simulation"
            if roas > _SCALE_UP_ROAS:
                action, new_budget = "scale_up", current * _SCALE_UP_MULT
                reason = f"simulation: ROAS {roas:.2f} > {_SCALE_UP_ROAS}"
            elif roas >= _BREAKEVEN_ROAS:
                reason = f"simulation: ROAS {roas:.2f} at/above legacy threshold"
            elif roas >= _KILL_ROAS:
                action, new_budget = "scale_down", current * _SCALE_DOWN_MULT
                reason = f"simulation: ROAS {roas:.2f} below legacy threshold"
            else:
                action, new_budget = "kill", 0.0
                reason = f"simulation: ROAS {roas:.2f} critical"

            reliability = (simulated_supplier_reliability or {}).get(cid)
            if (_finite(reliability) and 0 <= reliability < _RELIABILITY_KILL_THRESHOLD
                    and action != "kill"):
                action, new_budget = "kill", 0.0
                reason = f"{reason}; simulated supplier reliability {reliability:.2f}"
            if action != "maintain":
                new_budget = min(new_budget, current * _MAX_GROWTH_MULT, _MAX_DAILY_BUDGET)

        decisions.append({
            "campaign_id": cid,
            "platform": perf["platform"],
            "product": perf["product"],
            "action": action,
            "reason": reason,
            "decision_mode": mode,
            "execution_authorized": False,
            "economics_evidence": "unreconciled_legacy_metrics",
            "profit": None,
            "roas": roas if _finite(roas) else None,
            "spend": spend,
            "revenue": revenue if _finite(revenue) else None,
            "revenue_minus_ad_spend_estimate": perf["profit"] if _finite(perf["profit"]) else None,
            "current_budget_source": budget_source,
            "current_budget": round(current, 2),
            "new_budget": round(new_budget, 2),
            "timestamp": time.time(),
        })
        _log.info("scaling_review campaign=%s mode=%s action=%s", cid, mode, action)

    return sorted(decisions, key=lambda d: d["roas"] if d["roas"] is not None else -math.inf,
                  reverse=True)


def _journal_budget_apply(decision: dict, live: bool) -> None:
    try:
        from backend.orchestration.event_store import event_store, new_workflow_id
        event_store.append(
            new_workflow_id("budgetapply"), "shadow_budget_apply",
            workflow="budget_scaling", step="apply",
            data={"campaign_id": decision.get("campaign_id", ""),
                 "platform": decision.get("platform", ""),
                 "action": decision.get("action", ""),
                 "current_budget": decision.get("current_budget", 0.0),
                 "new_budget": decision.get("new_budget", 0.0),
                 "decision_mode": decision.get("decision_mode", "unscoped_legacy"),
                 "execution_authorized": False,
                 "live": live},
        )
    except Exception:
        _log.warning("budget_apply_journal_failed campaign=%s",
                    decision.get("campaign_id", ""), exc_info=True)


def apply_scaling_decisions(decisions: list[dict]) -> dict[str, Any]:
    """Record proposals, never treat a legacy record as execution authority."""
    if not decisions:
        return {"status": "ok", "applied": 0, "total_old_budget": 0.0,
                "total_new_budget": 0.0, "budget_change": 0.0}

    scoped_count = sum(
        1 for d in decisions if "measurement_scope" in d
        or d.get("decision_mode") == "reviewed_campaign_advisory"
    )
    decisions = [d for d in decisions if "measurement_scope" not in d
                 and d.get("decision_mode") != "reviewed_campaign_advisory"]
    if not decisions:
        return {"status": "ok", "applied": 0, "recorded": 0,
                "scoped_advisory_not_recorded": scoped_count,
                "live": False, "actuated": 0, "budget_change_basis": "proposal_only"}

    applied = 0
    old_total = new_total = 0.0
    try:
        _DECISIONS_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(_DECISIONS_PATH, "a") as f:
            for d in decisions:
                f.write(json.dumps({**d, "execution_authorized": False}) + "\n")
                applied += 1
                old_total += d.get("current_budget", 0.0)
                new_total += d.get("new_budget", 0.0)
    except Exception as exc:
        _log.error("scaling_decisions_write_failed error=%s", exc)
        return {"status": "error", "error": str(exc), "applied": applied}

    from backend.optimization.budget_actuator import live as _actuator_live, apply_decisions_live
    live_requested = _actuator_live()
    for d in decisions:
        _journal_budget_apply(d, live=False)

    actuated = blocked = errors = 0
    not_actuated: list[str] = []
    if live_requested:
        actuation = apply_decisions_live(decisions, adgroup_ids=_adgroup_ids())
        actuated, blocked, errors = actuation["applied"], actuation["blocked"], actuation["errors"]
        not_actuated = [r["campaign_id"] for r in actuation.get("results", [])
                        if r["status"] in ("error", "blocked")]

    return {
        "status": "ok",
        "applied": applied,  # legacy key: recorded proposals, not provider actions
        "recorded": applied,
        "scoped_advisory_not_recorded": scoped_count,
        "total_old_budget": round(old_total, 2),
        "total_new_budget": round(new_total, 2),
        "budget_change": round(new_total - old_total, 2),
        "budget_change_basis": "proposal_only",
        "live": actuated > 0,
        "live_requested": live_requested,
        "actuated": actuated,
        "actuation_errors": errors,
        "actuation_blocked": blocked,
        "not_actuated": not_actuated,
    }


def scaling_summary(lookback_days: int = 7) -> dict[str, Any]:
    """Aggregate budget proposals, not realized external budget changes."""
    since = time.time() - lookback_days * 86400
    by_action: dict[str, dict] = {}
    total_change = 0.0
    total = 0

    if _DECISIONS_PATH.exists():
        try:
            with open(_DECISIONS_PATH) as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        d = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if d.get("timestamp", 0) < since:
                        continue
                    a = by_action.setdefault(d.get("action", "unknown"),
                                             {"count": 0, "budget_change": 0.0})
                    change = d.get("new_budget", 0.0) - d.get("current_budget", 0.0)
                    a["count"] += 1
                    a["budget_change"] = round(a["budget_change"] + change, 2)
                    total_change += change
                    total += 1
        except Exception as exc:
            _log.error("scaling_summary_read_failed error=%s", exc)

    return {
        "period_days": lookback_days,
        "total_decisions": total,
        "by_action": by_action,
        "total_budget_change": round(total_change, 2),
        "budget_change_basis": "proposal_only",
    }


__all__ = ["compute_scaling_decisions", "apply_scaling_decisions", "scaling_summary"]

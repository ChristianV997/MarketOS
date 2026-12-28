"""backend.optimization.budget_scaling — budget decisions from the campaign log.

The legacy log cannot establish verified campaign/workspace/currency/period
contribution economics, so it can only be trusted in one direction. Its fixed
ROAS bands still pause and cut automatically, which only reduces spend. Where
they would raise a budget, the campaign is held for review; the increase is
available solely as an explicit simulation, never as execution authority.

    ROAS > 2.0            held for review (cut only if above the daily ceiling)
    1.0 <= ROAS <= 2.0    maintain
    0.5 <= ROAS < 1.0     scale_down  -50%
    ROAS < 0.5            kill        budget -> 0
"""
from __future__ import annotations

import json
import logging
import math
import os
import sys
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

# A supplier whose reliability craters after a product goes live wasn't
# feeding back into spend decisions at all (only into which supplier gets
# picked at validation time) — given fulfillment failures directly cause
# refunds (the single most expensive failure mode), a below-threshold
# supplier now nudges the decision to "kill" regardless of ROAS.
_RELIABILITY_KILL_THRESHOLD = float(os.getenv("SCALING_RELIABILITY_KILL_THRESHOLD", "0.5"))


def _supplier_reliability_for_product(product: str) -> float | None:
    """Best-effort: resolve *product* to its most likely supplier and
    return observed reliability. Returns None (never blocks the decision)
    if the product can't be resolved or no observations exist yet."""
    try:
        from backend.validation.suppliers import find_best_supplier
        from backend.economics.supplier_feedback import supplier_feedback

        quote = find_best_supplier(product)
        if quote is None:
            return None
        return supplier_feedback.reliability_for(quote.supplier, "general")
    except Exception as exc:
        _log.debug("scaling_reliability_lookup_failed product=%s error=%s", product, exc)
        return None


def _finite(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _orchestrator_campaigns() -> dict:
    """The running orchestrator's campaign registry. Under
    `python -m orchestrator.main` that module is __main__, and importing it by
    name would load a second copy that has no campaigns."""
    main = sys.modules.get("__main__")
    if getattr(getattr(main, "__spec__", None), "name", "") == "orchestrator.main":
        return main._campaign_artifacts
    from orchestrator.main import _campaign_artifacts
    return _campaign_artifacts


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
        for cid, artifact in _orchestrator_campaigns().items():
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
    out: dict[str, str] = {}
    # Dropship launches keep their ad set ids on disk, so a campaign launched
    # by an approved proposal (API process) or before a restart can still be
    # boosted.
    try:
        from backend.dropship.launch_policy import adgroup_ids
        out.update(adgroup_ids())
    except Exception:
        pass
    try:
        for cid, artifact in _orchestrator_campaigns().items():
            if artifact.adgroup_id:
                out.setdefault(cid, artifact.adgroup_id)
    except Exception:
        pass
    return out


def _fit_boosts_to_cap(decisions: list[dict]) -> None:
    """Hold winner boosts inside the profit-based daily cap, best-ranked
    winner first: a boost takes only the room left under the cap after the
    budgets already running, and waits (maintain) when there is none. The
    risk gate checks again when the boost is applied."""
    try:
        from backend.risk.profit_budget import daily_cap
        from backend.dropship.launch_policy import committed_daily_budget
        room = daily_cap() - committed_daily_budget()
    except Exception:
        return
    for d in sorted(decisions, key=lambda x: x.get("rank", 0)):
        if d.get("action") != "scale_up":
            continue
        extra = d["new_budget"] - d["current_budget"]
        if room <= 0.01:
            d["action"], d["new_budget"] = "maintain", d["current_budget"]
            d["reason"] += "; boost waits until profit raises the daily cap"
            continue
        if extra > room:
            d["new_budget"] = round(d["current_budget"] + room, 2)
            d["reason"] += f"; boost held to the daily cap (+${room:.2f})"
            extra = room
        room -= extra


def _hold_dropship_increase(decision: dict, shadow_simulation: bool) -> None:
    """Give a dropship trial decision the same execution rules as every
    other decision: kills and cuts are automatic reductions; a boost is kept
    as recommended_budget and held for review (maintain), never actuated."""
    action = decision.get("action", "maintain")
    if shadow_simulation:
        mode = "shadow_simulation"
    elif action in ("kill", "scale_down"):
        mode = "automatic_reduction"
    else:
        mode = "review_required"
        if action == "scale_up":
            decision["recommended_budget"] = decision["new_budget"]
            decision["action"] = "maintain"
            decision["new_budget"] = decision["current_budget"]
            decision["reason"] = f"review required: {decision['reason']}"
    decision["decision_mode"] = mode
    decision["execution_authorized"] = mode == "automatic_reduction"
    decision.setdefault("economics_evidence", "dropship_trial_metrics")


def compute_scaling_decisions(
    lookback_days: int = 3,
    min_spend_threshold: float = _MIN_SPEND_FOR_DECISION,
    *,
    shadow_simulation: bool = False,
    simulated_supplier_reliability: Mapping[str, float] | None = None,
    reviewed_campaign: CampaignBudgetReviewRequest | None = None,
) -> list[dict[str, Any]]:
    """Turn recent campaign performance into budget decisions.

    Kills and cuts are actionable. An increase is held for review, because
    these unscoped metrics cannot justify spending more. shadow_simulation
    returns the full legacy bands, increases included, for inspection only:
    nothing it produces is executed, and it takes supplier reliability from
    the caller (keyed by campaign ID) instead of looking it up.
    A reviewed_campaign request returns that scoped advisory instead.
    """
    if reviewed_campaign is not None:
        if shadow_simulation:
            raise ValueError("campaign review cannot be mixed with legacy shadow simulation")
        return [review_campaign_budget(reviewed_campaign)]

    from backend.metrics.campaign_metrics import campaign_performance

    budgets = _current_budgets()
    decisions: list[dict[str, Any]] = []

    # Dropship campaigns follow the trial rules (rank by results, kill
    # losers fast, flag winners) at any spend level; see campaign_ranking.
    # Kills are spend reductions and actionable; a winner's boost is a
    # recommendation held for review like every other increase.
    dropship_ids: set[str] = set()
    try:
        from backend.optimization.campaign_ranking import rank_dropship_decisions
        from backend.dropship.launch_policy import launch_history, trial_window_hours
        # Judge each campaign on everything since its launch, not just the
        # last few days, so an older campaign's early spend isn't forgotten.
        oldest = min((float(l.get("ts", 0) or 0) for l in launch_history()), default=time.time())
        since_launch_days = int((time.time() - oldest) // 86400) + 1
        trial_days = int(trial_window_hours() // 24) + 1
        dropship_decisions = rank_dropship_decisions(
            campaign_performance(lookback_days=max(lookback_days, trial_days, since_launch_days)),
            budgets)
        for d in dropship_decisions:
            d["new_budget"] = round(min(d["new_budget"],
                                        d["current_budget"] * _MAX_GROWTH_MULT,
                                        _MAX_DAILY_BUDGET), 2)
        # Recommended boosts stay inside the profit-based daily cap.
        _fit_boosts_to_cap(dropship_decisions)
        for d in dropship_decisions:
            _hold_dropship_increase(d, shadow_simulation)
        decisions.extend(dropship_decisions)
        dropship_ids = {d["campaign_id"] for d in dropship_decisions}
    except Exception as exc:
        _log.warning("dropship_ranking_failed error=%s", exc)

    for perf in campaign_performance(lookback_days=lookback_days):
        spend = perf["spend"]
        if perf["campaign_id"] in dropship_ids:
            continue
        if perf.get("ambiguous_id"):
            # Budgets and platform calls are keyed by bare campaign id; with
            # two campaigns behind one id, any action could hit the wrong one.
            _log.warning("scaling_skipped_ambiguous campaign=%s", perf["campaign_id"])
            continue
        if spend < min_spend_threshold:
            continue

        cid = perf["campaign_id"]
        roas, revenue = perf["roas"], perf["revenue"]
        current = budgets.get(cid)
        budget_source = "tracked"
        if not _finite(current) or current < 0:
            current = spend / max(lookback_days, 1)
            budget_source = "estimated_from_spend"

        if roas > _SCALE_UP_ROAS:
            action, new_budget = "scale_up", current * _SCALE_UP_MULT
            reason = f"ROAS {roas:.2f} > {_SCALE_UP_ROAS}"
        elif roas >= _BREAKEVEN_ROAS:
            action, new_budget = "maintain", current
            reason = f"ROAS {roas:.2f} at/above breakeven"
        elif roas >= _KILL_ROAS:
            action, new_budget = "scale_down", current * _SCALE_DOWN_MULT
            reason = f"ROAS {roas:.2f} below breakeven"
        else:
            action, new_budget = "kill", 0.0
            reason = f"ROAS {roas:.2f} critical"

        if shadow_simulation:
            reliability = (simulated_supplier_reliability or {}).get(cid)
            supplier_note = "simulated supplier reliability"
        else:
            reliability = _supplier_reliability_for_product(perf["product"])
            supplier_note = "supplier reliability"
        if (reliability is not None and reliability < _RELIABILITY_KILL_THRESHOLD
                and action != "kill"):
            action, new_budget = "kill", 0.0
            reason = (f"{reason}; {supplier_note} {reliability:.2f} "
                      f"below {_RELIABILITY_KILL_THRESHOLD}")

        # Safety rails
        if action != "maintain":
            new_budget = min(new_budget, current * _MAX_GROWTH_MULT, _MAX_DAILY_BUDGET)

        if shadow_simulation:
            mode, reason = "shadow_simulation", f"simulation: {reason}"
        elif action == "scale_up" and new_budget < current:
            # The daily ceiling is below what the campaign already has.
            mode, action = "automatic_reduction", "scale_down"
            reason = f"{reason}; budget above the {_MAX_DAILY_BUDGET:.0f} daily ceiling"
        elif action in ("kill", "scale_down"):
            mode = "automatic_reduction"
        else:
            mode = "review_required"
            if action == "scale_up":
                action, new_budget = "maintain", current
                reason = (f"review required: {reason}, but verified scoped campaign "
                          "contribution economics unavailable")

        decisions.append({
            "campaign_id": cid,
            "platform": perf["platform"],
            "product": perf["product"],
            "action": action,
            "reason": reason,
            "decision_mode": mode,
            "execution_authorized": mode == "automatic_reduction",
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

    # Dropship campaigns first, in rank order (best results first), then
    # everything else best-ROAS-first as before.
    return sorted(decisions, key=lambda d: (
        d.get("source") != "dropship_trial", d.get("rank", 0),
        -(d["roas"] if d.get("roas") is not None else -math.inf)))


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


def _save_dropship_outcomes(decisions: list[dict], results: list[dict]) -> None:
    """Record what actually happened to dropship campaigns: a paused campaign
    is killed for good (its budget stops counting against the daily cap),
    and a cut budget is saved as the campaign's budget."""
    try:
        from backend.dropship.launch_policy import update_campaign
    except Exception:
        return
    now = time.time()
    for d, r in zip(decisions, results):
        if d.get("source") != "dropship_trial" or r.get("status") != "ok":
            continue
        cid = d.get("campaign_id", "")
        if d.get("action") == "kill":
            update_campaign(cid, status="killed", budget=0.0, killed_ts=now,
                            kill_reason=d.get("reason", ""))
        elif d.get("action") in ("scale_up", "scale_down"):
            update_campaign(cid, budget=float(d.get("new_budget", 0.0)), budget_ts=now)


def apply_scaling_decisions(decisions: list[dict]) -> dict[str, Any]:
    """Persist and journal every decision and, when BUDGET_APPLY_LIVE=true,
    pause and cut through backend.optimization.budget_actuator. Increases and
    simulations are recorded but never executed. Idempotent per call.

    "not_actuated" lists the campaigns whose new_budget must not be treated as
    their budget: refused increases, simulations and failed platform calls.
    """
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
                f.write(json.dumps(d) + "\n")
                applied += 1
                old_total += d.get("current_budget", 0.0)
                new_total += d.get("new_budget", 0.0)
    except Exception as exc:
        _log.error("scaling_decisions_write_failed error=%s", exc)
        return {"status": "error", "error": str(exc), "applied": applied}

    from backend.optimization.budget_actuator import apply_decisions_live, live, refusal_reason
    is_live = live()
    refused = [d for d in decisions
               if d.get("action", "maintain") != "maintain" and refusal_reason(d)]
    for d in decisions:
        _journal_budget_apply(d, live=is_live and not refusal_reason(d))

    actuated = errors = 0
    not_actuated = [d.get("campaign_id", "") for d in refused]
    if is_live:
        actuation = apply_decisions_live(decisions, adgroup_ids=_adgroup_ids())
        actuated, errors = actuation["applied"], actuation["errors"]
        not_actuated += [r["campaign_id"] for r in actuation["results"] if r["status"] == "error"]
        _save_dropship_outcomes(decisions, actuation["results"])

    return {
        "status": "ok",
        "applied": applied,  # legacy key: recorded decisions, not provider actions
        "recorded": applied,
        "scoped_advisory_not_recorded": scoped_count,
        "total_old_budget": round(old_total, 2),
        "total_new_budget": round(new_total, 2),
        "budget_change": round(new_total - old_total, 2),
        "budget_change_basis": "proposal_only",
        "live": is_live,
        "actuated": actuated,
        "actuation_errors": errors,
        "actuation_blocked": len(refused),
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

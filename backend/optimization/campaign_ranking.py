"""backend.optimization.campaign_ranking — rank dropship campaigns by results,
boost winners, kill losers fast, and carry what won into the next launch.

Rules (set by the owner, Dec 2026; values are defaults, all env-tunable):

* Every product launched by the dropship cycle gets a trial of
  DROPSHIP_TRIAL_HOURS (72h).
* Kill fast: a campaign that has spent DROPSHIP_KILL_SPEND_NO_SALE ($15)
  without one sale is killed at once, even inside the trial. When the
  trial ends, a campaign below DROPSHIP_TRIAL_MIN_ROAS (1.0, breakeven)
  is killed.
* Winners prevail: ROAS >= DROPSHIP_WINNER_ROAS (1.5) with at least
  DROPSHIP_WINNER_MIN_SALES (2) sales gets its budget boosted by
  DROPSHIP_WINNER_BOOST (x1.3). Every boost still passes the risk gate,
  so total real spend never exceeds the profit-based daily cap.
* Learn: a winner's hook and angle are saved and put first in the ad copy
  of the next product's launch.

The ranking score is ROAS damped by sample size: roas x sales/(sales+2),
so one lucky sale doesn't outrank a steady performer.
"""
from __future__ import annotations

import logging
import os
import time
from typing import Any

from backend.core.persistence import load_json, save_json_atomic, state_path

_log = logging.getLogger(__name__)

_LEARNING = "dropship_learning.json"


def _f(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except ValueError:
        return default


def kill_spend_no_sale() -> float:
    return _f("DROPSHIP_KILL_SPEND_NO_SALE", 15.0)


def trial_min_roas() -> float:
    return _f("DROPSHIP_TRIAL_MIN_ROAS", 1.0)


def winner_roas() -> float:
    return _f("DROPSHIP_WINNER_ROAS", 1.5)


def winner_min_sales() -> int:
    return int(_f("DROPSHIP_WINNER_MIN_SALES", 2))


def winner_boost() -> float:
    return _f("DROPSHIP_WINNER_BOOST", 1.3)


def result_score(roas: float, sales: int) -> float:
    sales = max(0, int(sales or 0))
    return round(float(roas or 0.0) * sales / (sales + 2), 4)


def dropship_campaigns() -> dict[str, dict[str, Any]]:
    """campaign_id → {product, launched_ts, hook, angle, budget} for every
    campaign the dropship cycle launched."""
    from backend.dropship.launch_policy import launch_history
    out: dict[str, dict[str, Any]] = {}
    for launch in launch_history():
        for c in launch.get("campaigns", []) or []:
            cid = c.get("campaign_id")
            if cid:
                out[cid] = {"product": launch.get("product", ""),
                            "launched_ts": float(launch.get("ts", 0) or 0),
                            "hook": c.get("hook", ""), "angle": c.get("angle", ""),
                            "budget": float(c.get("budget", 0.0) or 0.0)}
        for cid in launch.get("campaign_ids", []) or []:
            out.setdefault(cid, {"product": launch.get("product", ""),
                                 "launched_ts": float(launch.get("ts", 0) or 0),
                                 "hook": "", "angle": "", "budget": 0.0})
    return out


def trial_decision(perf: dict, launched_ts: float, current_budget: float,
                   now: float | None = None) -> tuple[str, float, str]:
    """(action, new_budget, reason) for one dropship campaign."""
    from backend.dropship.launch_policy import trial_window_hours
    now = time.time() if now is None else now
    spend = float(perf.get("spend", 0.0) or 0.0)
    roas = float(perf.get("roas", 0.0) or 0.0)
    sales = int(perf.get("conversions", 0) or 0)
    age_h = (now - launched_ts) / 3600 if launched_ts else 0.0

    if sales == 0 and spend >= kill_spend_no_sale():
        return "kill", 0.0, f"no sales after ${spend:.2f} spent"
    if roas >= winner_roas() and sales >= winner_min_sales():
        return ("scale_up", current_budget * winner_boost(),
                f"winner: ROAS {roas:.2f} with {sales} sales")
    if age_h >= trial_window_hours():
        if roas < trial_min_roas():
            return "kill", 0.0, f"trial over ({age_h:.0f}h), ROAS {roas:.2f} below {trial_min_roas():.2f}"
        return "maintain", current_budget, f"trial over, ROAS {roas:.2f} holds"
    return "maintain", current_budget, f"in trial ({age_h:.0f}h of {trial_window_hours():.0f}h)"


def rank_dropship_decisions(perfs: list[dict], budgets: dict[str, float],
                            now: float | None = None) -> list[dict[str, Any]]:
    """Trial/winner/loser decisions for dropship campaigns, best first.

    Unlike the generic rules these apply at any spend level, so a $10/day
    campaign is judged within its trial rather than after days of spend."""
    known = dropship_campaigns()
    decisions: list[dict[str, Any]] = []
    for perf in perfs:
        cid = perf.get("campaign_id", "")
        meta = known.get(cid)
        if not meta:
            continue
        current = budgets.get(cid) or meta.get("budget") or 0.0
        action, new_budget, reason = trial_decision(perf, meta["launched_ts"], current, now)
        decisions.append({
            "campaign_id": cid,
            "platform": perf.get("platform", ""),
            "product": perf.get("product") or meta["product"],
            "action": action,
            "reason": reason,
            "roas": perf.get("roas", 0.0),
            "spend": perf.get("spend", 0.0),
            "revenue": perf.get("revenue", 0.0),
            "profit": perf.get("profit", 0.0),
            "conversions": int(perf.get("conversions", 0) or 0),
            "result_score": result_score(perf.get("roas", 0.0), perf.get("conversions", 0)),
            "current_budget": round(float(current), 2),
            "new_budget": round(float(new_budget), 2),
            "timestamp": time.time(),
            "source": "dropship_trial",
        })
    decisions.sort(key=lambda d: d["result_score"], reverse=True)
    for i, d in enumerate(decisions, start=1):
        d["rank"] = i
    _update_products_and_learning(decisions, known)
    return decisions


def _update_products_and_learning(decisions: list[dict], known: dict) -> None:
    from backend.dropship.launch_policy import set_product_status
    by_product: dict[str, list[dict]] = {}
    for d in decisions:
        by_product.setdefault(d["product"], []).append(d)
    for product, rows in by_product.items():
        if any(r["action"] == "scale_up" for r in rows):
            set_product_status(product, "winner")
            for r in rows:
                if r["action"] == "scale_up":
                    meta = known.get(r["campaign_id"], {})
                    remember_winner(product, meta.get("hook", ""), meta.get("angle", ""),
                                    r["result_score"])
        elif rows and all(r["action"] == "kill" for r in rows):
            set_product_status(product, "killed")


# ── learning ─────────────────────────────────────────────────────────────────

def remember_winner(product: str, hook: str, angle: str, score: float) -> None:
    if not (hook or angle):
        return
    path = state_path(_LEARNING)
    data = load_json(path, default=None)
    data = data if isinstance(data, dict) else {}
    winners = [w for w in data.get("winners", [])
               if not (w.get("product") == product and w.get("hook") == hook)]
    winners.append({"product": product, "hook": hook, "angle": angle,
                    "score": score, "ts": time.time()})
    winners.sort(key=lambda w: w.get("score", 0.0), reverse=True)
    data["winners"] = winners[:20]
    save_json_atomic(path, data)


def winning_patterns(limit: int = 3) -> list[dict]:
    data = load_json(state_path(_LEARNING), default=None)
    if not isinstance(data, dict):
        return []
    return list(data.get("winners", []))[:limit]


def apply_learning(build: dict[str, Any]) -> dict[str, Any]:
    """Put winning angles first and add winning hooks (rewritten for the new
    product) to the front of each platform's ad copy. Returns a new dict."""
    winners = winning_patterns()
    if not winners:
        return build
    product = str(build.get("product", ""))
    ad_copy = dict(build.get("ad_copy") or {})
    for platform, copy in list(ad_copy.items()):
        if not isinstance(copy, dict):
            continue
        copy = dict(copy)
        hooks = list(copy.get("hooks") or [])
        angles = list(copy.get("angles") or [])
        new_hooks, new_angles = [], []
        for w in winners:
            hook = str(w.get("hook") or "")
            old = str(w.get("product") or "")
            if hook and old and old.lower() in hook.lower():
                start = hook.lower().index(old.lower())
                hook = hook[:start] + product + hook[start + len(old):]
            if hook and hook not in new_hooks and hook not in hooks:
                new_hooks.append(hook)
            angle = str(w.get("angle") or "")
            if angle and angle not in new_angles:
                new_angles.append(angle)
        copy["hooks"] = (new_hooks + hooks)[:5]
        copy["angles"] = (new_angles + [a for a in angles if a not in new_angles])[:5]
        copy["learned_from"] = [w.get("product") for w in winners]
        ad_copy[platform] = copy
    out = dict(build)
    out["ad_copy"] = ad_copy
    return out


__all__ = ["result_score", "trial_decision", "rank_dropship_decisions",
           "remember_winner", "winning_patterns", "apply_learning"]

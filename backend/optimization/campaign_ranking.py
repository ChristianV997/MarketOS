"""backend.optimization.campaign_ranking — rank dropship campaigns by results,
boost winners, kill losers fast, and carry what won into the next launch.

Rules (set by the owner, Dec 2026; values are defaults, all env-tunable):

* Every product launched by the dropship cycle gets a trial of
  DROPSHIP_TRIAL_HOURS (72h).
* Kill fast: a campaign that has spent its no-sale limit without one sale
  is killed at once, even inside the trial. The limit is the larger of
  DROPSHIP_KILL_SPEND_NO_SALE ($15) and the product's breakeven cost per
  sale (what one sale earns after goods and fees), so a product isn't
  killed before it had the money for one sale. When the trial ends, a
  campaign below breakeven ROAS (never below DROPSHIP_TRIAL_MIN_ROAS, 1.0)
  is killed. That holds too for a campaign whose spend was never read, or
  not for DROPSHIP_UNREAD_SPEND_KILL_H (24h): nobody knows what it is doing,
  and until it is paused it uses up the daily cap. An alert goes out once
  spend has been unread for DROPSHIP_UNREAD_SPEND_ALERT_H (6h).
* Winners prevail: at least DROPSHIP_WINNER_MIN_SALES (2) sales and ROAS of
  at least DROPSHIP_WINNER_ROAS (1.5) and DROPSHIP_WINNER_MARGIN (1.2) x
  breakeven ROAS, so a "winner" is actually making money. A winner's daily
  budget is boosted by DROPSHIP_WINNER_BOOST (x1.3), at most once per
  DROPSHIP_BOOST_INTERVAL_H (24h). Every boost still passes the risk gate,
  so total real spend never exceeds the profit-based daily cap.
* Learn: a winner's hook and angle are saved and put first in the ad copy
  of the next product's launch.
* Killed campaigns stay killed; they are not judged again.

The ranking score is ROAS damped by sample size: roas x sales/(sales+2),
so one lucky sale doesn't outrank a steady performer.

Inputs come from the campaign metric log, which backend.dropship.performance
fills with the platforms' real spend and the store's real paid orders.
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


def winner_margin() -> float:
    return _f("DROPSHIP_WINNER_MARGIN", 1.2)


def boost_interval_hours() -> float:
    return _f("DROPSHIP_BOOST_INTERVAL_H", 24.0)


def unread_spend_alert_hours() -> float:
    return _f("DROPSHIP_UNREAD_SPEND_ALERT_H", 6.0)


def unread_spend_kill_hours() -> float:
    return _f("DROPSHIP_UNREAD_SPEND_KILL_H", 24.0)


def thresholds(economics: dict | None = None) -> dict[str, float]:
    """Kill/winner thresholds for one product, from its unit economics."""
    econ = economics or {}
    gross = econ.get("gross_per_sale")
    be_roas = econ.get("breakeven_roas")
    try:
        gross = float(gross) if gross else 0.0
        be_roas = float(be_roas) if be_roas else 0.0
    except (TypeError, ValueError):
        gross, be_roas = 0.0, 0.0
    return {
        "kill_spend_no_sale": round(max(kill_spend_no_sale(), gross), 2),
        "trial_min_roas": round(max(trial_min_roas(), be_roas), 3),
        "winner_roas": round(max(winner_roas(), be_roas * winner_margin()), 3),
        "winner_min_sales": winner_min_sales(),
    }


def result_score(roas: float, sales: int) -> float:
    sales = max(0, int(sales or 0))
    return round(float(roas or 0.0) * sales / (sales + 2), 4)


def dropship_campaigns() -> dict[str, dict[str, Any]]:
    """campaign_id → {product, platform, real, launched_ts, hook, angle, budget,
    status, last_boost_ts, economics} for every campaign the dropship cycle launched."""
    from backend.dropship.launch_policy import launch_history
    out: dict[str, dict[str, Any]] = {}
    owners: dict[str, set] = {}
    for launch in launch_history():
        econ = dict(launch.get("economics") or {})
        dry = bool(launch.get("dry_run"))
        for c in launch.get("campaigns", []) or []:
            cid = c.get("campaign_id")
            if cid:
                owners.setdefault(cid, set()).add(
                    (launch.get("product", ""), c.get("platform", ""), c.get("account") or ""))
                out[cid] = {"product": launch.get("product", ""),
                            "platform": c.get("platform", ""),
                            "real": not dry and not str(cid).startswith("dry"),
                            "launched_ts": float(launch.get("ts", 0) or 0),
                            "hook": c.get("hook", ""), "angle": c.get("angle", ""),
                            "budget": float(c.get("budget", 0.0) or 0.0),
                            "status": c.get("status", "active"),
                            "last_boost_ts": float(c.get("last_boost_ts", 0) or 0),
                            "economics": econ}
        for cid in launch.get("campaign_ids", []) or []:
            out.setdefault(cid, {"product": launch.get("product", ""),
                                 "platform": "",
                                 "real": not dry and not str(cid).startswith("dry"),
                                 "launched_ts": float(launch.get("ts", 0) or 0),
                                 "hook": "", "angle": "", "budget": 0.0,
                                 "status": "active", "last_boost_ts": 0.0,
                                 "economics": econ})
    # One bare id launched for two products, platforms or accounts: which
    # campaign a result belongs to can't be told, so it gets no decision.
    for cid, who in owners.items():
        if len(who) > 1:
            out[cid]["ambiguous"] = True
    return out


def running_campaigns() -> dict[str, dict[str, Any]]:
    """The real campaigns of dropship_campaigns() that are not killed."""
    return {cid: c for cid, c in dropship_campaigns().items()
            if c["real"] and c["status"] != "killed"}


def _last_spend_read(campaign_id: str) -> float:
    from backend.integrations import meta_ads_client
    return meta_ads_client.last_spend_read(campaign_id)


def alert_unread_spend(now: float | None = None) -> list[str]:
    """Raise one alert naming the running Meta campaigns whose spend has not
    been read for hours; until it is, their no-sale limit cannot stop them."""
    now = time.time() if now is None else now
    unread = [cid for cid, c in running_campaigns().items() if c["platform"] == "meta"
              and now - max(_last_spend_read(cid), c["launched_ts"]) >= unread_spend_alert_hours() * 3600]
    if unread:
        message = (f"ad spend not read for over {unread_spend_alert_hours():.0f}h on running "
                   f"campaign(s) {', '.join(unread)}; check them in Meta Ads Manager")
        _alert(message)
    return unread


def _alert(message: str) -> None:
    _log.error("dropship_campaign_alert %s", message)
    from backend.events.emitter import emit_anomaly
    emit_anomaly(level="error", message=message, source="campaign_ranking")


def pause_running_campaigns(reason: str) -> dict[str, list[str]]:
    """Pause every running campaign now: {"paused": ids, "failed": ids}.

    For an operator's stop, so it does not wait for BUDGET_APPLY_LIVE. A
    campaign that could not be paused stays active in the launch records. A
    paused one is marked "paused", not killed: it can be switched back on in the
    ad platform, so it is still judged and still counts against the daily cap.
    """
    from backend.dropship.launch_policy import update_campaign
    from backend.optimization.budget_actuator import apply_decision
    result: dict[str, list[str]] = {"paused": [], "failed": []}
    for cid, c in running_campaigns().items():
        outcome = apply_decision({"campaign_id": cid, "platform": c["platform"], "action": "kill"})
        if outcome["status"] == "ok":
            update_campaign(cid, status="paused", paused_ts=time.time(), pause_reason=reason)
            result["paused"].append(cid)
        else:
            result["failed"].append(cid)
    if result["failed"]:
        _alert(f"could not pause running campaign(s) {', '.join(result['failed'])}; "
               "pause them on the ad platform")
    return result


def trial_decision(perf: dict, launched_ts: float, current_budget: float,
                   now: float | None = None, economics: dict | None = None,
                   last_boost_ts: float = 0.0) -> tuple[str, float, str]:
    """(action, new_budget, reason) for one dropship campaign."""
    from backend.dropship.launch_policy import trial_window_hours
    now = time.time() if now is None else now
    t = thresholds(economics)
    spend = float(perf.get("spend", 0.0) or 0.0)
    revenue = float(perf.get("revenue", 0.0) or 0.0)
    # Recompute ROAS from the summed revenue and spend when both are known;
    # an averaged per-row ROAS overstates small, lucky rows.
    if spend > 0 and "revenue" in perf:
        roas = revenue / spend
    else:
        roas = float(perf.get("roas", 0.0) or 0.0)
    sales = int(perf.get("conversions", 0) or 0)
    age_h = (now - launched_ts) / 3600 if launched_ts else 0.0

    if sales == 0 and spend >= t["kill_spend_no_sale"]:
        return "kill", 0.0, f"no sales after ${spend:.2f} spent (limit ${t['kill_spend_no_sale']:.2f})"
    if roas >= t["winner_roas"] and sales >= t["winner_min_sales"]:
        since_boost_h = (now - last_boost_ts) / 3600 if last_boost_ts else None
        if since_boost_h is not None and since_boost_h < boost_interval_hours():
            return ("maintain", current_budget,
                    f"winner: ROAS {roas:.2f} with {sales} sales; boosted {since_boost_h:.0f}h ago")
        return ("scale_up", current_budget * winner_boost(),
                f"winner: ROAS {roas:.2f} with {sales} sales (needs {t['winner_roas']:.2f})")
    if age_h >= trial_window_hours():
        if roas < t["trial_min_roas"]:
            return ("kill", 0.0, f"trial over ({age_h:.0f}h), ROAS {roas:.2f} "
                                 f"below breakeven {t['trial_min_roas']:.2f}")
        return "maintain", current_budget, f"trial over, ROAS {roas:.2f} holds"
    return "maintain", current_budget, f"in trial ({age_h:.0f}h of {trial_window_hours():.0f}h)"


def rank_dropship_decisions(perfs: list[dict], budgets: dict[str, float],
                            now: float | None = None) -> list[dict[str, Any]]:
    """Trial/winner/loser decisions for dropship campaigns, best first.

    Unlike the generic rules these apply at any spend level, so a $10/day
    campaign is judged within its trial rather than after days of spend.
    A running campaign with no figures at all is judged on its launch record."""
    now = time.time() if now is None else now
    known = dropship_campaigns()
    measured = {perf.get("campaign_id", "") for perf in perfs}
    perfs = perfs + [{"campaign_id": cid} for cid in running_campaigns() if cid not in measured]
    per_id_platform: dict[tuple, int] = {}
    for perf in perfs:
        k = (perf.get("campaign_id", ""), perf.get("platform", ""))
        per_id_platform[k] = per_id_platform.get(k, 0) + 1
    decisions: list[dict[str, Any]] = []
    for perf in perfs:
        cid = perf.get("campaign_id", "")
        meta = known.get(cid)
        if not meta or meta.get("status") == "killed":
            continue
        # Results must belong to exactly the launched campaign: same platform,
        # one scope only. Ambiguous ownership gets no decision and no credit.
        if meta.get("ambiguous") or (
                meta.get("platform") and perf.get("platform") and meta["platform"] != perf["platform"]):
            _log.warning("dropship_ranking_skipped_ambiguous campaign=%s", cid)
            continue
        if per_id_platform[(cid, perf.get("platform", ""))] > 1:
            _log.warning("dropship_ranking_skipped_ambiguous campaign=%s", cid)
            continue
        # The launch record holds the budget actually running (updated after
        # each applied boost); fall back to the in-memory view.
        current = meta.get("budget") or budgets.get(cid) or 0.0
        action, new_budget, reason = trial_decision(
            perf, meta["launched_ts"], current, now,
            economics=meta.get("economics"), last_boost_ts=meta.get("last_boost_ts", 0.0))
        if action != "kill" and meta["real"] and _unread_past_trial(cid, meta, now):
            action, new_budget = "kill", 0.0
            reason = f"trial over, spend not read for over {unread_spend_kill_hours():.0f}h"
        decisions.append({
            "campaign_id": cid,
            "platform": perf.get("platform") or meta["platform"],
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


def _unread_past_trial(campaign_id: str, campaign: dict, now: float) -> bool:
    """Whether the trial is over and figures that were once read have gone stale."""
    from backend.dropship.launch_policy import trial_window_hours
    read = _last_spend_read(campaign_id)
    return (bool(read) and now - campaign["launched_ts"] >= trial_window_hours() * 3600
            and now - read >= unread_spend_kill_hours() * 3600)


def _update_products_and_learning(decisions: list[dict], known: dict) -> None:
    from backend.dropship.launch_policy import set_product_status
    by_product: dict[str, list[dict]] = {}
    real_products = {c["product"] for c in known.values() if c["real"]}
    for product in real_products - {c["product"] for c in running_campaigns().values()}:
        set_product_status(product, "killed")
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
        # A real campaign may still be running: the pause can be off or refused.
        elif all(r["action"] == "kill" and not known[r["campaign_id"]]["real"] for r in rows):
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


__all__ = ["result_score", "thresholds", "trial_decision", "rank_dropship_decisions",
           "running_campaigns", "alert_unread_spend", "pause_running_campaigns",
           "remember_winner", "winning_patterns", "apply_learning"]

"""backend.dropship.launch_policy — when, and what, the dropship cycle may launch.

Rules (set by the owner, Dec 2026):

1. Launch only from fully validated research. A product is fully validated
   when validation marked it green and, whenever real money could be spent,
   its trend signal, competition data and supplier quote all came from live
   sources (never the built-in mock data).
2. Rank the validated products by expected results and launch only the top
   one per cycle.
3. Don't launch a new product while another product's trial is still
   running, and leave at least DROPSHIP_MIN_LAUNCH_GAP_H between launches.
   Products already launched (winners or killed losers) are never relaunched
   by the cycle.
4. When any ad platform is live, the cycle does not launch by itself: it
   stages the top product as a proposal, and an operator approves it
   (DROPSHIP_REQUIRE_APPROVAL, default true).
5. A live launch is refused unless every money stage is live and the
   product page is a public https page (``live_readiness``).

State lives in state/dropship_launches.json and state/dropship_proposals.json.
"""
from __future__ import annotations

import logging
import os
import time
import uuid
from typing import Any
from urllib.parse import urlparse

from backend.core.persistence import load_json, save_json_atomic, state_path

_log = logging.getLogger(__name__)

_LAUNCHES = "dropship_launches.json"
_PROPOSALS = "dropship_proposals.json"


# ── settings ─────────────────────────────────────────────────────────────────

def _float_env(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except ValueError:
        return default


def trial_window_hours() -> float:
    """How long a new product's campaigns get to prove results (default 72h)."""
    return _float_env("DROPSHIP_TRIAL_HOURS", 72.0)


def min_launch_gap_hours() -> float:
    """Minimum time between two product launches (default 24h)."""
    return _float_env("DROPSHIP_MIN_LAUNCH_GAP_H", 24.0)


def approval_required() -> bool:
    return os.getenv("DROPSHIP_REQUIRE_APPROVAL", "true").lower() != "false"


# ── which stages are live ────────────────────────────────────────────────────

def ads_live(platforms: tuple[str, ...] = ("tiktok", "meta")) -> bool:
    from backend.launch.orchestrator import _platform_is_live
    return any(_platform_is_live(p) for p in platforms)


def _public_https(url: str) -> bool:
    try:
        parsed = urlparse(url or "")
    except Exception:
        return False
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or not host:
        return False
    if host in ("localhost", "dry-run.local") or host.endswith(".local"):
        return False
    if host.startswith("127.") or host.startswith("10.") or host.startswith("192.168.") or host == "0.0.0.0":
        return False
    return True


def live_readiness(page_url: str | None = None) -> list[str]:
    """Problems that make a real-money launch unsafe. Empty list = ready.

    Every stage that touches money must be live together: ads without a real
    store, checkout, supplier and fulfillment would take customers' money for
    orders nobody ships (or spend on ads pointing at a page nobody can open).
    """
    problems: list[str] = []
    try:
        from backend.creation import store_builder
        if store_builder._DRY_RUN:
            problems.append("store_page_dry_run")
    except Exception:
        problems.append("store_status_unknown")
    try:
        from backend.commerce.checkout import _dry_run as checkout_dry
        if checkout_dry():
            problems.append("checkout_dry_run")
    except Exception:
        problems.append("checkout_status_unknown")
    try:
        from backend.validation import suppliers
        if suppliers._DRY_RUN:
            problems.append("supplier_quotes_dry_run")
        if suppliers._ORDERS_DRY_RUN:
            problems.append("supplier_orders_dry_run")
    except Exception:
        problems.append("supplier_status_unknown")
    try:
        from backend.commerce.fulfillment import _live as fulfillment_live
        if not fulfillment_live():
            problems.append("fulfillment_not_live")
    except Exception:
        problems.append("fulfillment_status_unknown")
    if page_url is not None and not _public_https(page_url):
        problems.append("page_not_public_https")
    return problems


# ── ranking ──────────────────────────────────────────────────────────────────

def research_problems(verdict: dict, opportunity: dict | None, real_money: bool) -> list[str]:
    """Why a validated product is not *fully* validated (empty = fully)."""
    problems: list[str] = []
    if not verdict.get("ready_for_creation"):
        problems.append("not_green")
    if not real_money:
        return problems
    opp = opportunity or {}
    if str(opp.get("source", "mock")).lower() in ("mock", "unknown", ""):
        problems.append("trend_signal_is_mock")
    if opp.get("competition_source") != "live":
        problems.append("competition_data_is_mock")
    if (verdict.get("supplier") or {}).get("source") != "live":
        problems.append("supplier_quote_is_mock")
    return problems


def _unit(x: Any) -> float:
    try:
        v = float(x or 0.0)
    except (TypeError, ValueError):
        return 0.0
    if v > 1.0:
        v = v / 100.0
    return min(max(v, 0.0), 1.0)


def rank_score(verdict: dict, opportunity: dict | None) -> float:
    """Expected-results score in [0, 1]: validation confidence (50%), market
    opportunity (30%) and net margin (20%, 40% net margin = full marks)."""
    margin = verdict.get("margin") or {}
    net_pct = margin.get("net_margin_pct", margin.get("margin_pct", 0.0)) or 0.0
    try:
        margin_unit = min(max(float(net_pct) / 40.0, 0.0), 1.0)
    except (TypeError, ValueError):
        margin_unit = 0.0
    score = (0.5 * _unit(verdict.get("confidence"))
             + 0.3 * _unit((opportunity or {}).get("opportunity_score"))
             + 0.2 * margin_unit)
    return round(score, 4)


def rank_candidates(verdicts: list[dict], opportunities: list[dict],
                    real_money: bool) -> list[dict]:
    """Every validated product with its rank score and research problems,
    best first. Products launched before are marked and never chosen."""
    by_product = {o.get("product"): o for o in opportunities}
    launched = launched_products()
    ranked = []
    for v in verdicts:
        product = v.get("product")
        opp = by_product.get(product)
        problems = research_problems(v, opp, real_money)
        if product in launched:
            problems.append("already_launched")
        ranked.append({"product": product, "rank_score": rank_score(v, opp),
                       "fully_validated": not problems, "problems": problems,
                       "verdict": v})
    ranked.sort(key=lambda r: (not r["fully_validated"], -r["rank_score"]))
    return ranked


# ── launch history ───────────────────────────────────────────────────────────

def _load(name: str) -> dict:
    data = load_json(state_path(name), default=None)
    return data if isinstance(data, dict) else {}


def launch_history() -> list[dict]:
    return list(_load(_LAUNCHES).get("launches", []))


def launched_products() -> set[str]:
    return {str(l.get("product")) for l in launch_history()}


def unit_economics(verdict: dict) -> dict[str, float | None]:
    """Per-sale numbers that decide whether a campaign makes money.

    gross_per_sale = retail price - landed cost - payment fees: the most a
    sale can pay for its ads and still break even (breakeven CPA).
    breakeven_roas = retail / gross_per_sale: below it a campaign loses money
    even though its ROAS may look fine (a $40 product that costs $14 landed
    breaks even at ROAS ~1.6, not 1.0). None when the cost isn't known.
    """
    try:
        retail = float(verdict.get("retail_price") or 0.0)
        landed = float((verdict.get("supplier") or {}).get("landed_cost") or 0.0)
        fee_pct = float(os.getenv("MARGIN_PAYMENT_FEE_PCT", "0.029"))
        fee_fixed = float(os.getenv("MARGIN_PAYMENT_FEE_FIXED", "0.30"))
    except (TypeError, ValueError):
        return {"retail_price": None, "landed_cost": None,
                "gross_per_sale": None, "breakeven_roas": None}
    gross = retail - landed - (retail * fee_pct + fee_fixed)
    if retail <= 0 or landed <= 0 or gross <= 0:
        return {"retail_price": retail or None, "landed_cost": landed or None,
                "gross_per_sale": None, "breakeven_roas": None}
    return {"retail_price": round(retail, 2), "landed_cost": round(landed, 2),
            "gross_per_sale": round(gross, 2), "breakeven_roas": round(retail / gross, 3)}


def _platform_account(platform: str) -> str:
    from backend.metrics.campaign_metrics import platform_account
    return platform_account(platform)


def real_campaigns() -> list[dict[str, Any]]:
    """Every real (non-dry-run) campaign the dropship path ever launched, with
    the identity its spend cursor is kept under and whether it still runs."""
    out: list[dict[str, Any]] = []
    for launch in launch_history():
        if launch.get("dry_run"):
            continue
        for c in launch.get("campaigns", []) or []:
            cid = str(c.get("campaign_id", "") or "")
            if not cid or cid.startswith("dry"):
                continue
            out.append({"campaign_id": cid, "platform": c.get("platform", ""),
                        "account": c.get("account"), "workspace": c.get("workspace", ""),
                        "active": c.get("status") != "killed"})
    return out


def record_launch(product: str, campaigns: list[dict], dry_run: bool,
                  rank: float | None = None, *, catalog_product_id: str = "",
                  economics: dict | None = None) -> None:
    data = _load(_LAUNCHES)
    launches = list(data.get("launches", []))
    now = time.time()
    launches.append({"product": product, "ts": now, "status": "trial",
                     "dry_run": bool(dry_run), "rank_score": rank,
                     "catalog_product_id": catalog_product_id,
                     "economics": dict(economics or {}),
                     "campaign_ids": [str(c.get("campaign_id", "")) for c in campaigns
                                      if c.get("campaign_id")],
                     "campaigns": [{"campaign_id": str(c.get("campaign_id", "")),
                                    "platform": c.get("platform", ""),
                                    "adgroup_id": str(c.get("adgroup_id", "") or ""),
                                    "account": _platform_account(c.get("platform", "")),
                                    "hook": c.get("hook", ""), "angle": c.get("angle", ""),
                                    "budget": c.get("budget", 0.0),
                                    "status": "active", "budget_ts": now}
                                   for c in campaigns if c.get("campaign_id")]})
    data["launches"] = launches
    save_json_atomic(state_path(_LAUNCHES), data)


def update_campaign(campaign_id: str, **fields: Any) -> bool:
    """Save a change to one launched campaign (budget after a boost, status
    after a kill). Returns True if the campaign was found."""
    data = _load(_LAUNCHES)
    found = False
    for launch in data.get("launches", []):
        for c in launch.get("campaigns", []) or []:
            if str(c.get("campaign_id", "")) == str(campaign_id):
                c.update(fields)
                found = True
    if found:
        save_json_atomic(state_path(_LAUNCHES), data)
    return found


def committed_daily_budget() -> float:
    """Daily budgets of the real campaigns the dropship path still has
    running (not killed). This is what they keep spending every day, long
    after the launch itself has left the 24h spend log."""
    total = 0.0
    for launch in launch_history():
        if launch.get("dry_run"):
            continue
        for c in launch.get("campaigns", []) or []:
            cid = str(c.get("campaign_id", "") or "")
            if not cid or cid.startswith("dry") or c.get("status") == "killed":
                continue
            try:
                total += float(c.get("budget", 0.0) or 0.0)
            except (TypeError, ValueError):
                continue
    return round(total, 2)


# An hour short of the 24h spend log: a launch is logged just before it is
# recorded here, and one that has left the log must not be taken off the total.
_LOGGED_FOR_S = 23 * 3600


def logged_daily_budget(now: float | None = None) -> float:
    """The part of committed_daily_budget() that the 24h spend log certainly
    holds too, so the cap can add the two up without counting a launch twice.
    Only what launch_candidate marked as logged counts, never a later raise."""
    now = time.time() if now is None else now
    total = 0.0
    for launch in launch_history():
        for c in launch.get("campaigns", []) or []:
            if launch.get("dry_run") or c.get("status") == "killed":
                continue
            try:
                if now - float(launch.get("ts", 0) or 0) >= _LOGGED_FOR_S:
                    continue
                total += min(float(c.get("logged_budget", 0.0) or 0.0), float(c.get("budget", 0.0) or 0.0))
            except (TypeError, ValueError):
                continue
    return round(total, 2)


def adgroup_ids() -> dict[str, str]:
    """campaign_id → Meta ad set id for launched campaigns (Meta budgets
    live on the ad set, so boosting a winner needs it)."""
    out: dict[str, str] = {}
    for launch in launch_history():
        for c in launch.get("campaigns", []) or []:
            if c.get("campaign_id") and c.get("adgroup_id"):
                out[str(c["campaign_id"])] = str(c["adgroup_id"])
    return out


def set_product_status(product: str, status: str) -> None:
    """Mark a launched product as winner / killed (used by campaign ranking)."""
    data = _load(_LAUNCHES)
    changed = False
    for l in data.get("launches", []):
        if l.get("product") == product and l.get("status") != status:
            l["status"] = status
            l["status_ts"] = time.time()
            changed = True
    if changed:
        save_json_atomic(state_path(_LAUNCHES), data)


def launch_block_reason(now: float | None = None) -> str:
    """Why the cycle may not launch a new product right now ("" = may)."""
    now = time.time() if now is None else now
    history = launch_history()
    if not history:
        return ""
    trial_s = trial_window_hours() * 3600
    for l in history:
        if l.get("status") == "trial" and now - float(l.get("ts", 0)) < trial_s:
            return "trial_in_progress"
    last = max(float(l.get("ts", 0)) for l in history)
    if now - last < min_launch_gap_hours() * 3600:
        return "min_launch_gap"
    return ""


# ── proposals (operator approval for real-money launches) ────────────────────

def stage_proposal(candidate: dict, budget_daily: float,
                   platforms: tuple[str, ...]) -> dict:
    data = _load(_PROPOSALS)
    proposals = [p for p in data.get("proposals", []) if p.get("status") == "pending"]
    for p in proposals:
        if p.get("product") == candidate["product"]:
            return p
    proposal = {"id": uuid.uuid4().hex[:12], "product": candidate["product"],
                "rank_score": candidate["rank_score"], "verdict": candidate["verdict"],
                "budget_daily": budget_daily, "platforms": list(platforms),
                "status": "pending", "ts": time.time()}
    data["proposals"] = list(data.get("proposals", [])) + [proposal]
    save_json_atomic(state_path(_PROPOSALS), data)
    return proposal


def list_proposals(status: str | None = "pending") -> list[dict]:
    rows = list(_load(_PROPOSALS).get("proposals", []))
    if status:
        rows = [p for p in rows if p.get("status") == status]
    return rows


def _set_proposal(proposal_id: str, **fields: Any) -> dict | None:
    data = _load(_PROPOSALS)
    found = None
    for p in data.get("proposals", []):
        if p.get("id") == proposal_id:
            p.update(fields)
            found = p
    if found is not None:
        save_json_atomic(state_path(_PROPOSALS), data)
    return found


def reject_proposal(proposal_id: str) -> dict | None:
    return _set_proposal(proposal_id, status="rejected", decided_ts=time.time())


def approve_proposal(proposal_id: str) -> dict[str, Any]:
    """Build and launch an approved proposal. The caller must have checked
    the operator's authority. All launch rules still apply."""
    proposal = next((p for p in list_proposals(None) if p.get("id") == proposal_id), None)
    if proposal is None:
        return {"status": "error", "reason": "proposal_not_found"}
    if proposal.get("status") != "pending":
        return {"status": "error", "reason": f"proposal_{proposal.get('status')}"}
    block = launch_block_reason()
    if block:
        return {"status": "skipped", "reason": block}
    from backend.dropship import launch_candidate
    result = launch_candidate(
        {"product": proposal["product"], "rank_score": proposal.get("rank_score"),
         "verdict": proposal["verdict"]},
        budget_daily=float(proposal.get("budget_daily", 10.0)),
        platforms=tuple(proposal.get("platforms") or ("tiktok", "meta")),
    )
    _set_proposal(proposal_id, status="approved" if result.get("launch_status") == "ok"
                  else "failed", decided_ts=time.time(),
                  result_status=result.get("launch_status"))
    return {"status": result.get("launch_status", "error"), "launch": result}


__all__ = [
    "trial_window_hours", "min_launch_gap_hours", "approval_required", "ads_live",
    "live_readiness", "research_problems", "rank_score", "rank_candidates",
    "launch_history", "launched_products", "record_launch", "set_product_status",
    "unit_economics", "update_campaign", "committed_daily_budget", "logged_daily_budget", "adgroup_ids",
    "launch_block_reason", "stage_proposal", "list_proposals", "reject_proposal",
    "approve_proposal",
]

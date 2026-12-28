"""backend.dropship — the end-to-end dropship cycle.

One call runs the full spine in order:

    discover_products()          Pipeline 1  (backend.discovery)
      → validate_product()      Pipeline 2  (backend.validation)
      → build_product()         Pipeline 3  (backend.creation)
      → launch_product()        Pipeline 4  (backend.launch)

Pipeline 5 (Optimize) is the existing live loop: launched campaign IDs are
returned so the orchestrator can register them in _campaign_artifacts, where
metrics ingestion already fetches ROAS, records calibration outcomes, kills
losers, and scales winners.

Every stage is dry-run safe by default; a cycle with zero green products is
a normal "skipped" outcome, not an error.  The last cycle summary persists
to state/dropship.json for the dashboard.
"""
from __future__ import annotations

import logging
import time
from typing import Any

from backend.core.persistence import save_json_atomic, state_path

_log = logging.getLogger(__name__)

_SNAPSHOT_PATH = state_path("dropship.json")

# Predicted ROAS by margin verdict — used to stage calibration predictions so
# the metrics loop can pair them with real outcomes per product.
_ROAS_PRIOR = {"profitable": 2.0, "breakeven": 1.2, "loss": 0.6}


def default_platforms() -> tuple[str, ...]:
    """Ad platforms the dropship path uses (DROPSHIP_PLATFORMS, comma list;
    default "tiktok,meta"). The first supervised test uses "meta" alone."""
    import os
    raw = os.getenv("DROPSHIP_PLATFORMS", "tiktok,meta")
    picked = tuple(p.strip().lower() for p in raw.split(",")
                   if p.strip().lower() in ("tiktok", "meta"))
    return picked or ("tiktok", "meta")


def run_dropship_cycle(
    max_products: int = 3,
    budget_daily: float = 10.0,
    platforms: tuple[str, ...] | None = None,
) -> dict[str, Any]:
    """Run one discover→validate→rank→(create→launch) cycle.

    Launches at most ONE product per cycle: the top-ranked fully validated
    product (see backend.dropship.launch_policy). ``max_products`` only sets
    how wide discovery searches (3x candidates). While approval is required
    (DROPSHIP_REQUIRE_APPROVAL, default true) the top product is staged as a
    proposal for operator approval, in dry-run as well as live, instead of
    launching on its own.

    Returns a summary dict:
      {status, reason, discovered, validated, green, ranking, launched,
       launches: [...], proposal?}
    """
    from backend.dropship import launch_policy as policy

    platforms = tuple(platforms or default_platforms())
    started = time.time()
    real_money = policy.ads_live(platforms)

    def _finish(summary: dict[str, Any]) -> dict[str, Any]:
        summary.setdefault("launched", 0)
        summary.setdefault("launches", [])
        summary["duration_s"] = round(time.time() - started, 2)
        summary["ts"] = time.time()
        summary["real_money"] = real_money
        save_json_atomic(_SNAPSHOT_PATH, summary)
        return summary

    # Cheap check first: no point researching while a trial is running.
    block = policy.launch_block_reason()
    if block:
        return _finish({"status": "skipped", "reason": block})

    # ── Pipeline 1: discover ──────────────────────────────────────────────────
    try:
        from backend.discovery import discover_products
        opportunities = discover_products(limit=max(1, max_products) * 3)
    except Exception as exc:
        _log.exception("dropship_discovery_failed")
        return {"status": "error", "stage": "discover", "error": "discovery_failed",
                "error_type": type(exc).__name__}

    if not opportunities:
        return {"status": "skipped", "reason": "no_opportunities"}

    # ── Pipeline 2: validate ──────────────────────────────────────────────────
    from backend.validation import validate_product

    verdicts: list[dict] = []
    for opp in opportunities:
        try:
            verdicts.append(validate_product(opp["product"]))
        except Exception as exc:
            _log.debug("dropship_validate_failed product=%s error=%s",
                       opp.get("product"), exc)
    return _finish(_rank_and_launch(opportunities, verdicts, budget_daily,
                                    platforms, real_money))


def _rank_and_launch(
    opportunities: list[dict],
    verdicts: list[dict],
    budget_daily: float,
    platforms: tuple[str, ...],
    real_money: bool,
) -> dict[str, Any]:
    """Shared tail of the automatic cycle and the operator's own picks:
    rank the green products, then stage for approval (or, with approval
    off, launch) only the top fully validated one."""
    from backend.dropship import launch_policy as policy

    green = [v for v in verdicts if v.get("ready_for_creation")]

    # ── Rank: only fully validated products, best expected results first ────
    ranked = policy.rank_candidates(green, opportunities, real_money)
    ranking = [{"product": r["product"], "rank_score": r["rank_score"],
                "fully_validated": r["fully_validated"], "problems": r["problems"]}
               for r in ranked]
    base = {"discovered": len(opportunities), "validated": len(verdicts),
            "green": len(green), "ranking": ranking}

    top = next((r for r in ranked if r["fully_validated"]), None)
    if top is None:
        return {"status": "skipped",
                "reason": "no_green_products" if not green else "no_fully_validated_products",
                **base}

    if real_money:
        problems = policy.live_readiness()
        if problems:
            return {"status": "skipped", "reason": "live_stage_mismatch",
                    "problems": problems, **base}

    # ── Stage for operator approval instead of launching ────────────────────
    # Dry-run too, so a rehearsal goes through the same approval step.
    if policy.approval_required():
        proposal = policy.stage_proposal(top, budget_daily, platforms)
        return {"status": "pending_approval", "reason": "awaiting_operator",
                "proposal": {k: proposal[k] for k in
                             ("id", "product", "rank_score", "budget_daily")},
                **base}

    # ── Pipelines 3 + 4: create, then launch the top product only ───────────
    launch = launch_candidate(top, budget_daily=budget_daily, platforms=platforms)
    launched = 1 if launch.get("launch_status") == "ok" else 0
    _log.info("dropship_cycle_done discovered=%d green=%d launched=%d product=%s",
              len(opportunities), len(green), launched, top["product"])
    return {"status": "ok" if launched else "skipped",
            "reason": "" if launched else "no_launches",
            **base, "launched": launched, "launches": [launch]}


def research_picked_product(product: str) -> dict[str, Any]:
    """Research record for a product the operator picked by hand.

    The pick itself stands in for the trend signal (source "operator_pick").
    Competition data is looked up for the product as usual, so a real-money
    launch still needs live competition data and a live supplier quote, and
    validation must still mark it green."""
    opp: dict[str, Any] = {"product": product, "signal_score": 1.0,
                           "source": "operator_pick", "platform": ""}
    try:
        from backend.discovery.ad_intelligence import competition_summary
        comp = competition_summary(product) or {}
        saturation = float(comp.get("market_saturation", 0.5) or 0.5)
        opp.update({"competition": comp,
                    "competition_source": "live" if comp.get("simulated") is False else "mock",
                    "opportunity_score": round(1.0 - 0.5 * saturation, 4)})
    except Exception as exc:
        _log.debug("picked_product_competition_failed product=%s error=%s", product, exc)
        opp.update({"competition_source": "unavailable", "opportunity_score": 0.5})
    return opp


def run_selected_products(
    products: list[str],
    budget_daily: float = 10.0,
    platforms: tuple[str, ...] | None = None,
) -> dict[str, Any]:
    """Validate and rank only the products the operator picked, then stage
    (or, with approval off, launch) the top fully validated one, under the same rules as the automatic
    cycle (one product, trial and launch gap respected, operator approval
    and every money stage live before real spend)."""
    from backend.dropship import launch_policy as policy
    from backend.validation import validate_product

    platforms = tuple(platforms or default_platforms())
    real_money = policy.ads_live(platforms)
    picked = [p.strip() for p in dict.fromkeys(products or []) if p and p.strip()]
    if not picked:
        return {"status": "skipped", "reason": "no_products_picked",
                "launched": 0, "launches": [], "real_money": real_money}
    block = policy.launch_block_reason()
    if block:
        return {"status": "skipped", "reason": block, "picked": picked,
                "launched": 0, "launches": [], "real_money": real_money}

    opportunities = [research_picked_product(p) for p in picked]
    verdicts: list[dict] = []
    for p in picked:
        try:
            verdicts.append(validate_product(p))
        except Exception as exc:
            _log.debug("picked_validate_failed product=%s error=%s", p, exc)
    summary = _rank_and_launch(opportunities, verdicts, budget_daily, platforms, real_money)
    summary.setdefault("launched", 0)
    summary.setdefault("launches", [])
    summary["picked"] = picked
    summary["real_money"] = real_money
    return summary


def launch_candidate(
    candidate: dict[str, Any],
    budget_daily: float = 10.0,
    platforms: tuple[str, ...] = ("tiktok", "meta"),
) -> dict[str, Any]:
    """Build the store page and launch campaigns for one ranked candidate.

    The daily budget is held to the profit-based cap ($10 to start); the
    risk gate enforces the same cap again on every real spend."""
    from backend.creation import build_product
    from backend.launch import launch_product
    from backend.dropship import launch_policy as policy

    verdict = candidate["verdict"]
    product = verdict["product"]
    # With real money on, put the whole budget on the live platforms: a
    # dry-run platform would only take a weighted share of the budget and
    # produce a placeholder campaign.
    live_platforms = tuple(p for p in platforms if policy.ads_live((p,)))
    if live_platforms:
        platforms = live_platforms
    try:
        build = build_product(verdict)
    except Exception as exc:
        _log.exception("dropship_build_failed product=%s", product)
        return {"product": product, "launch_status": "error", "error": "build_failed",
                "error_type": type(exc).__name__}
    if build.get("status") != "ok":
        return {"product": product, "launch_status": "skipped",
                "reason": build.get("reason", build.get("error", "build_failed"))}

    try:
        from backend.risk.profit_budget import daily_cap
        cap = daily_cap()
    except Exception:
        cap = 10.0
    budget = round(min(budget_daily, cap) * float(verdict.get("confidence", 1.0) or 1.0), 2)

    # Winning ad hooks/angles from earlier products go first in the new copy.
    try:
        from backend.optimization.campaign_ranking import apply_learning
        build = apply_learning(build)
    except Exception as exc:
        _log.debug("dropship_learning_unavailable error=%s", exc)

    launch = launch_product(build, budget_daily=budget, platforms=platforms)

    predicted = _ROAS_PRIOR.get((verdict.get("margin") or {}).get("margin_status", ""), 1.0)
    try:
        from backend.metrics.calibration_tuning import prior_correction
        predicted = round(predicted * prior_correction(), 4)
    except Exception as exc:
        _log.debug("prior_correction_unavailable error=%s", exc)
    try:
        from simulation.calibration import calibration_store
        calibration_store.record_prediction(product, predicted_roas=predicted)
    except Exception as exc:
        _log.debug("dropship_calibration_stage_failed error=%s", exc)

    campaigns = launch.get("campaigns", [])
    # Anything created on an ad platform is recorded, even when the launch failed:
    # it has to be watched, and approving again must not quietly make a second one.
    created = [dict(c) for c in campaigns if c.get("campaign_id")]
    if created:
        dry = all(str(c.get("campaign_id", "")).startswith("dry") for c in created)
        for c in created:
            if c.get("status") != "live" and c.get("paused"):  # confirmed paused, no ads
                c["record_status"] = "killed"
        policy.record_launch(product, created, dry_run=dry,
                             rank=candidate.get("rank_score"),
                             catalog_product_id=str((build.get("page") or {}).get("product_id", "")),
                             economics=policy.unit_economics(verdict),
                             nothing_running=all(c.get("record_status") == "killed" for c in created))

    # The launch put these budgets in the 24h spend log, so the cap must not add them to it again.
    for c in campaigns:
        cid = str(c.get("campaign_id", "") or "")
        if c.get("status") == "live" and cid and not cid.startswith("dry"):
            policy.update_campaign(cid, logged_budget=c.get("budget", 0.0))

    return {
        "product": product,
        "brand_id": build.get("brand_id", ""),
        "confidence": verdict.get("confidence"),
        "rank_score": candidate.get("rank_score"),
        "retail_price": verdict.get("retail_price"),
        "predicted_roas": predicted,
        "budget": budget,
        "page_url": (build.get("page") or {}).get("url", ""),
        "launch_status": "ok" if launch.get("status") == "ok" else launch.get("status", "error"),
        "launch_reason": launch.get("reason", ""),
        "campaigns": campaigns,
    }

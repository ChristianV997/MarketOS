"""api.dropship_dashboard — REST API for dropship campaign metrics and analytics.

Exposes endpoints for real-time campaign monitoring, profitability tracking,
and cost analysis.

Alert, report, spend, profit, error and campaign data are operator-only, and so
are the routes that change state (``_READ``, ``_CONTROL``, ``_EXECUTE`` below).
Only service status stays open; the list of missing credentials is operator-only.

Usage:
  from fastapi import FastAPI
  from api.dropship_dashboard import router as dropship_router

  app = FastAPI()
  app.include_router(dropship_router, prefix="/api/dropship", tags=["dropship"])

  # GET /api/dropship/summary
  # GET /api/dropship/campaigns
  # GET /api/dropship/costs
  # GET /api/dropship/errors
  # GET /api/dropship/status
"""
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Annotated, Any, Mapping, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from api.routes.event_access import event_read_gate
from backend.core.persistence import state_path
from backend.identity.operator_gates import commerce_execution_gate, runtime_control_gate

_log = logging.getLogger(__name__)

router = APIRouter()

# Operator gates (401/403, or 503 while no identity provider is wired).
_READ = [Depends(event_read_gate)]
_CONTROL = [Depends(runtime_control_gate)]
_EXECUTE = [Depends(commerce_execution_gate)]  # outbound ad-platform calls and budget changes

# Paths to persistent state (respect MARKETOS_STATE_DIR)
_DROPSHIP_SNAPSHOT_PATH = Path(state_path("dropship.json"))


def _log_failure(operation: str, exc: BaseException) -> None:
    """Log failures with exception type only — never raw messages or traces."""
    _log.error("%s failed error_type=%s", operation, type(exc).__name__)


def _safe_error(
    code: str,
    *,
    exc: BaseException | None = None,
    extras: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Preserve the existing ``{status:error, error:...}`` contract with stable codes.

    Mirrors the discovery/governance pattern: clients receive a fixed ``error``
    code plus optional ``error_type`` (exception class name only). Exception
    messages, paths, and secret-shaped values never enter the payload.
    """
    payload: dict[str, Any] = {}
    if extras:
        # Copy caller extras first, then force canonical keys so extras cannot
        # overwrite status/error/error_type with exception text or other values.
        payload.update({key: value for key, value in dict(extras).items() if key not in {"status", "error", "error_type"}})
    payload["status"] = "error"
    payload["error"] = code
    if exc is not None:
        payload["error_type"] = type(exc).__name__
    return payload


def _safe_error_details(details: Any) -> list[dict[str, Any]]:
    """Expose diagnostic metadata without messages, paths, or raw context."""
    safe: list[dict[str, Any]] = []
    for detail in details:
        if not isinstance(detail, Mapping):
            continue
        safe.append(
            {
                key: detail[key]
                for key in ("timestamp", "stage", "operation", "error_type")
                if key in detail
            }
        )
    return safe


def _without_error_messages(value: Any) -> Any:
    """Drop raw exception text from embedded error summaries.

    ``error_summary().top_errors[].message`` is raw exception text, and alerts
    copy one entry into ``top_error``. Both keys are filtered wherever nested.
    """
    if isinstance(value, list):
        return [_without_error_messages(item) for item in value]
    if not isinstance(value, Mapping):
        return value
    safe: dict[str, Any] = {}
    for key, item in value.items():
        if key == "top_errors" and isinstance(item, list):
            item = [_without_message(entry) for entry in item]
        elif key == "top_error":
            item = _without_message(item)
        else:
            item = _without_error_messages(item)
        safe[key] = item
    return safe


def _without_message(entry: Any) -> Any:
    if not isinstance(entry, Mapping):
        return {}
    return {key: item for key, item in entry.items() if key != "message"}


# ── health and status ─────────────────────────────────────────────────────────


@router.get("/status", dependencies=[Depends(event_read_gate)])
async def get_status() -> dict:
    """System health and configuration status."""
    from backend.config import list_configured_services, is_dry_run

    services = list_configured_services()
    dry_run = {s: is_dry_run(s) for s in services.keys()}

    return {
        "status": "ok",
        "services": services,
        "dry_run_modes": dry_run,
        "timestamp": datetime.now().isoformat(),
    }


# ── campaign summary and history ──────────────────────────────────────────────


@router.get("/summary", dependencies=_READ)
async def get_summary() -> dict:
    """Latest dropship cycle summary."""
    if not _DROPSHIP_SNAPSHOT_PATH.exists():
        return {
            "status": "no_cycles_yet",
            "discovered": 0,
            "validated": 0,
            "green": 0,
            "launched": 0,
            "launches": [],
        }

    try:
        with open(_DROPSHIP_SNAPSHOT_PATH) as f:
            snapshot = json.load(f)
        return snapshot
    except Exception as exc:
        _log_failure("dropship_summary_load", exc)
        return _safe_error("snapshot_load_failed", exc=exc)


@router.get("/campaigns", dependencies=_READ)
async def get_campaigns(
    limit: int = Query(100, ge=1, le=1000),
    status_filter: Optional[str] = Query(None),
) -> dict:
    """List all launched campaigns with their performance."""
    campaigns = []

    # Load from snapshot (most recent)
    if _DROPSHIP_SNAPSHOT_PATH.exists():
        try:
            with open(_DROPSHIP_SNAPSHOT_PATH) as f:
                snapshot = json.load(f)
            for launch in snapshot.get("launches", [])[:limit]:
                for campaign in launch.get("campaigns", []):
                    if status_filter and campaign.get("status") != status_filter:
                        continue
                    campaigns.append({
                        "product": launch.get("product"),
                        "campaign_id": campaign.get("campaign_id"),
                        "platform": campaign.get("platform"),
                        "status": campaign.get("status"),
                        "budget": campaign.get("budget"),
                        "hook": campaign.get("hook"),
                        "angle": campaign.get("angle"),
                        "confidence": launch.get("confidence"),
                        "predicted_roas": launch.get("predicted_roas"),
                    })
        except Exception as exc:
            _log_failure("dropship_campaigns_load", exc)

    return {
        "count": len(campaigns),
        "campaigns": campaigns,
        "last_updated": datetime.now().isoformat(),
    }


# ── profitability and ROAS ────────────────────────────────────────────────────


@router.get("/profitability", dependencies=_READ)
async def get_profitability(
    lookback_days: int = Query(7, ge=1, le=90),
) -> dict:
    """Actual profitability (real metrics + predictions)."""
    try:
        from backend.metrics.profitability import calculate_profitability
        return calculate_profitability(lookback_days=lookback_days)
    except Exception as exc:
        _log_failure("dropship_profitability", exc)
        return _safe_error("profitability_failed", exc=exc, extras={"total_profit": 0.0})


@router.get("/profitability/products", dependencies=_READ)
async def get_profitability_by_product(
    lookback_days: int = Query(7, ge=1, le=90),
) -> dict:
    """Profitability breakdown by product."""
    try:
        from backend.metrics.profitability import calculate_profitability
        report = calculate_profitability(lookback_days=lookback_days)
        return {
            "status": "ok",
            "period_days": lookback_days,
            "products": report.get("products", []),
            "summary": {
                "total_profit": report.get("total_profit", 0.0),
                "roi_pct": report.get("roi_pct", 0.0),
                "profitable_count": report.get("profitable_count", 0),
            },
        }
    except Exception as exc:
        _log_failure("dropship_profitability_products", exc)
        return _safe_error("profitability_products_failed", exc=exc, extras={"products": []})


@router.get("/profitability/product/{product_name}", dependencies=_READ)
async def get_product_timeline(product_name: str) -> dict:
    """Profitability timeline for a single product."""
    try:
        from backend.metrics.profitability import product_timeline
        timeline = product_timeline(product_name, lookback_days=30)
        return {
            "status": "ok",
            "product": product_name,
            "data_points": len(timeline),
            "timeline": timeline,
        }
    except Exception as exc:
        _log_failure("dropship_product_timeline", exc)
        return _safe_error("product_timeline_failed", exc=exc, extras={"timeline": []})


@router.get("/forecast", dependencies=_READ)
async def get_revenue_forecast(
    horizon_days: int = Query(7, ge=1, le=90),
) -> dict:
    """Projected revenue bands (pessimistic/realistic/optimistic) from live
    campaigns, with the realistic band corrected by observed prediction error."""
    try:
        from backend.metrics.profitability import revenue_forecast
        return revenue_forecast(horizon_days=horizon_days)
    except Exception as exc:
        _log_failure("dropship_forecast", exc)
        return _safe_error("forecast_failed", exc=exc)


# ── cost tracking ─────────────────────────────────────────────────────────────


@router.get("/costs/summary", dependencies=_READ)
async def get_cost_summary(
    lookback_minutes: int = Query(60, ge=1, le=10080),
) -> dict:
    """API cost summary for the last N minutes."""
    from backend.cost_tracking import cost_report

    try:
        report = cost_report(lookback_minutes=lookback_minutes)
        return {
            "status": "ok",
            **report,
        }
    except Exception as exc:
        _log_failure("dropship_cost_summary", exc)
        return _safe_error("cost_summary_failed", exc=exc, extras={"total_spend": 0.0})


@router.get("/costs/timeline", dependencies=_READ)
async def get_cost_timeline(
    lookback_minutes: int = Query(60, ge=1, le=10080),
    bucket_minutes: int = Query(5, ge=1, le=60),
) -> dict:
    """Cost timeline bucketed by time."""
    from backend.cost_tracking import cost_timeline

    try:
        timeline = cost_timeline(
            lookback_minutes=lookback_minutes,
            bucket_minutes=bucket_minutes,
        )
        return {
            "status": "ok",
            "data": timeline,
            "bucket_size_minutes": bucket_minutes,
            "period_minutes": lookback_minutes,
        }
    except Exception as exc:
        _log_failure("dropship_cost_timeline", exc)
        return _safe_error("cost_timeline_failed", exc=exc, extras={"data": []})


@router.get("/costs/by-service", dependencies=_READ)
async def get_costs_by_service(
    lookback_minutes: int = Query(60, ge=1, le=10080),
) -> dict:
    """Cost breakdown by service (Meta, TikTok, Shopify, etc.)."""
    from backend.cost_tracking import cost_report

    try:
        report = cost_report(lookback_minutes=lookback_minutes)
        return {
            "status": "ok",
            "by_service": report.get("by_service", {}),
            "total_spend": report.get("total_spend", 0.0),
            "period_minutes": lookback_minutes,
        }
    except Exception as exc:
        _log_failure("dropship_costs_by_service", exc)
        return _safe_error("costs_by_service_failed", exc=exc, extras={"by_service": {}})


# ── error tracking ───────────────────────────────────────────────────────────


@router.get("/errors/summary", dependencies=_READ)
async def get_error_summary(
    lookback_hours: int = Query(24, ge=1, le=720),
) -> dict:
    """Error summary for the last N hours."""
    from backend.error_telemetry import error_summary

    try:
        summary = error_summary(lookback_minutes=lookback_hours * 60)
        return {
            "status": "ok",
            **_without_error_messages(summary),
        }
    except Exception as exc:
        _log_failure("dropship_error_summary", exc)
        return _safe_error("error_summary_failed", exc=exc, extras={"total_errors": 0})


@router.get("/errors/recent", dependencies=_READ)
async def get_recent_errors(
    stage: Optional[str] = Query(None),
    limit: int = Query(20, ge=1, le=100),
) -> dict:
    """Get recent error details."""
    from backend.error_telemetry import error_details

    try:
        details = _safe_error_details(error_details(stage=stage, limit=limit))
        return {
            "status": "ok",
            "count": len(details),
            "errors": details,
        }
    except Exception as exc:
        _log_failure("dropship_errors_recent", exc)
        return _safe_error("errors_recent_failed", exc=exc, extras={"errors": []})


# ── campaign metrics ─────────────────────────────────────────────────────────


@router.get("/metrics/ingest", dependencies=_EXECUTE)
async def ingest_metrics() -> dict:
    """Fetch and ingest campaign metrics from real platforms."""
    try:
        from backend.metrics.campaign_metrics import ingest_campaign_metrics
        return ingest_campaign_metrics()
    except Exception as exc:
        _log_failure("dropship_metrics_ingest", exc)
        return _safe_error("metrics_ingest_failed", exc=exc)


@router.get("/metrics/performance", dependencies=_READ)
async def get_campaign_performance(
    lookback_days: int = Query(7, ge=1, le=90),
    platform: Optional[str] = Query(None),
) -> dict:
    """Campaign performance summary."""
    try:
        from backend.metrics.campaign_metrics import campaign_performance
        campaigns = campaign_performance(lookback_days=lookback_days, platform=platform)
        return {
            "status": "ok",
            "count": len(campaigns),
            "campaigns": campaigns,
            "period_days": lookback_days,
            "platform_filter": platform,
        }
    except Exception as exc:
        _log_failure("dropship_metrics_performance", exc)
        return _safe_error("metrics_performance_failed", exc=exc, extras={"campaigns": []})


@router.get("/metrics/campaign/{campaign_id}", dependencies=_READ)
async def get_campaign_metrics(campaign_id: str, platform: Optional[str] = Query(None)) -> dict:
    """Detailed metrics for one campaign. When the id belongs to campaigns on
    more than one platform or ad account, pass ``platform``; otherwise the
    answer is ``ambiguous`` with no totals."""
    try:
        from backend.metrics.campaign_metrics import campaign_by_id
        metrics = campaign_by_id(campaign_id, platform=platform)
        if not metrics:
            return {"status": "not_found", "campaign_id": campaign_id}
        if metrics.get("ambiguous_id"):
            return {"status": "ambiguous", **metrics}
        return {"status": "ok", **metrics}
    except Exception as exc:
        _log_failure("dropship_campaign_metrics", exc)
        return _safe_error("campaign_metrics_failed", exc=exc)


# ── budget optimization ───────────────────────────────────────────────────────


@router.get("/optimization/scaling-decisions", dependencies=_EXECUTE)
async def get_scaling_decisions() -> dict:
    """Compute budget scaling decisions based on recent performance."""
    try:
        from backend.optimization.budget_scaling import compute_scaling_decisions, apply_scaling_decisions
        decisions = compute_scaling_decisions(lookback_days=3)
        result = apply_scaling_decisions(decisions)
        if result.get("status") == "error":  # its "error" field is raw exception text
            result["error"] = "scaling_decisions_write_failed"
        result["decisions"] = decisions
        return result
    except Exception as exc:
        _log_failure("dropship_scaling_decisions", exc)
        return _safe_error("scaling_decisions_failed", exc=exc, extras={"decisions": []})


@router.get("/optimization/scaling-summary", dependencies=_READ)
async def get_scaling_summary(
    lookback_days: int = Query(7, ge=1, le=90),
) -> dict:
    """Summary of scaling decisions made."""
    try:
        from backend.optimization.budget_scaling import scaling_summary
        return scaling_summary(lookback_days=lookback_days)
    except Exception as exc:
        _log_failure("dropship_scaling_summary", exc)
        return _safe_error("scaling_summary_failed", exc=exc)


# ── alerts and reporting ──────────────────────────────────────────────────────


@router.get("/alerts", dependencies=_READ)
async def get_alerts(
    lookback_hours: int = Query(24, ge=1, le=720),
) -> dict:
    """Recent alerts (error bursts, spend bursts, ROAS floors, stalls)."""
    try:
        from backend.monitoring.alerts import alert_summary
        return {"status": "ok", **_without_error_messages(alert_summary(lookback_hours=lookback_hours))}
    except Exception as exc:
        _log_failure("dropship_alerts", exc)
        return _safe_error("alerts_failed", exc=exc, extras={"alerts": []})


@router.post("/alerts/evaluate", dependencies=_CONTROL)
async def trigger_alert_evaluation() -> dict:
    """Run alert checks now (also runs automatically in the orchestrator)."""
    try:
        from backend.monitoring.alerts import evaluate_alerts
        fired = evaluate_alerts()
        return {"status": "ok", "alerts_fired": len(fired), "alerts": _without_error_messages(fired)}
    except Exception as exc:
        _log_failure("dropship_alerts_evaluate", exc)
        return _safe_error("alerts_evaluate_failed", exc=exc)


@router.get("/report", dependencies=_READ)
async def get_report(regenerate: bool = Query(False)) -> dict:
    """Latest full status report (profitability, forecast, costs, errors,
    scaling, calibration, alerts). Pass regenerate=true to build fresh."""
    try:
        from backend.reporting.weekly_report import generate_report, latest_report
        if not regenerate:
            existing = latest_report()
            if existing:
                return _without_error_messages(existing)
        return _without_error_messages(generate_report())
    except Exception as exc:
        _log_failure("dropship_report", exc)
        return _safe_error("report_failed", exc=exc)


@router.get("/calibration", dependencies=_READ)
async def get_calibration_report() -> dict:
    """Does validation confidence actually predict real ROAS?"""
    try:
        from backend.metrics.calibration_tuning import confidence_report
        return confidence_report()
    except Exception as exc:
        _log_failure("dropship_calibration", exc)
        return _safe_error("calibration_failed", exc=exc)


@router.get("/signal-cache", dependencies=[Depends(event_read_gate)])
async def get_signal_cache_status() -> dict:
    """Discovery signal cache freshness."""
    try:
        from backend.discovery.signal_cache import cache_status
        return {"status": "ok", **cache_status()}
    except Exception as exc:
        _log_failure("dropship_signal_cache", exc)
        return _safe_error("signal_cache_failed", exc=exc)


@router.get("/discovery/sources", dependencies=[Depends(event_read_gate)])
async def get_discovery_sources_status() -> dict:
    """Health of every registered discovery/market-research data source.

    Reports, per source: live/mock_fallback/mock_only/error/not_registered
    status, required credentials, and the last fetch's signal count/error.
    """
    try:
        from backend.discovery.registry import discovery_registry
        return {"status": "ok", "sources": discovery_registry.status_report()}
    except Exception as exc:
        _log_failure("dropship_discovery_sources", exc)
        return _safe_error("discovery_sources_failed", exc=exc)


# ── credentials and config ────────────────────────────────────────────────────


@router.get("/config/services", dependencies=[Depends(event_read_gate)])
async def get_configured_services() -> dict:
    """List configured services and their status."""
    from backend.config import list_configured_services

    services = list_configured_services()
    return {
        "status": "ok",
        "services": services,
        "ready_services": [s for s, ready in services.items() if ready],
        "requires_setup": [s for s, ready in services.items() if not ready],
    }


@router.get("/config/credentials-needed", dependencies=_READ)
async def get_credentials_needed() -> dict:
    """List which credentials are missing."""
    from backend.config import _SERVICE_CREDENTIALS, get_credential

    missing = {}
    for service, keys in _SERVICE_CREDENTIALS.items():
        service_missing = [k for k in keys if not get_credential(k)]
        if service_missing:
            missing[service] = service_missing

    return {
        "status": "ok" if not missing else "setup_required",
        "missing_credentials": missing,
        "instructions": {
            "meta": "Get credentials from https://developers.facebook.com/apps/",
            "tiktok": "Get credentials from https://business.tiktok.com/",
            "shopify": "Get API key from Shopify Store > Apps and channels > App and sales channel settings",
        },
    }


# ── Launch proposals (operator approval) ─────────────────────────────────────

@router.get("/proposals", dependencies=_READ)
def list_launch_proposals(status: str = Query("pending")):
    """Products the cycle ranked first and staged for approval, with the
    current launch rules and profit-based daily cap."""
    from backend.dropship import launch_policy as policy
    from backend.risk.profit_budget import budget_status
    return {
        "proposals": [{k: p.get(k) for k in ("id", "product", "rank_score", "budget_daily",
                                             "platforms", "real_money", "status", "ts")}
                      for p in policy.list_proposals(status or None)],
        "launch_block_reason": policy.launch_block_reason(),
        "live_problems": policy.live_readiness(),
        "budget": _public_budget(budget_status()),
    }


class ProductPicks(BaseModel):
    products: list[Annotated[str, Field(max_length=200)]] = Field(min_length=1, max_length=10)


@router.post("/proposals", dependencies=_EXECUTE)
def pick_products(picks: ProductPicks) -> dict[str, Any]:
    """Validate and rank the products the operator picked and stage the best
    one as a proposal (commerce execution gate). With
    DROPSHIP_REQUIRE_APPROVAL=false it launches instead, under the same rules."""
    from backend.dropship import run_selected_products
    try:
        result = run_selected_products(picks.products)
    except Exception as exc:
        _log_failure("dropship_product_pick", exc)
        return _safe_error("product_pick_failed", exc=exc)
    out = _public_approval(result)
    out["ranking"] = [{k: r.get(k) for k in ("product", "rank_score", "fully_validated", "problems")}
                      for r in result.get("ranking", [])]
    if result.get("proposal"):
        out["proposal"] = result["proposal"]
    if result.get("launches"):
        out["launch"] = _public_approval({"launch": result["launches"][0]})["launch"]
    return out


@router.post("/proposals/{proposal_id}/approve", dependencies=_EXECUTE)
def approve_launch_proposal(proposal_id: str):
    """Validate the product again, then build and launch it (commerce execution
    gate). The live-stage checks, trial rules, the daily cap and the risk
    gate's live-action approval all still apply.

    While ads are in dry-run this creates dry-run campaigns. While they are
    live it launches nothing: the answer is ``refused`` with
    ``live_action_not_approved``, and the proposal stays pending, until the
    risk gate has an approval step. It never falls back to dry-run campaigns.
    Repeating the request cannot launch a proposal twice."""
    from backend.dropship import launch_policy as policy
    return _public_approval(policy.approve_proposal(proposal_id))


_PUBLIC_CAMPAIGN_KEYS = ("campaign_id", "platform", "status", "budget")


def _public_approval(result: Mapping[str, Any]) -> dict[str, Any]:
    """What the approve route returns: status codes, campaign ids and
    the store page's address only.

    The launch result can hold provider and exception messages; those stay
    in the logs and never reach the response."""
    out: dict[str, Any] = {"status": result.get("status", "error")}
    if result.get("reason"):
        out["reason"] = str(result["reason"])
    if result.get("problems"):  # fixed codes from the launch policy
        out["problems"] = list(result["problems"])
    launch = result.get("launch")
    if isinstance(launch, Mapping):
        out["launch"] = {
            "product": launch.get("product", ""),
            "launch_status": launch.get("launch_status", ""),
            "page_url": launch.get("page_url", ""),
            "campaigns": [{k: c.get(k) for k in _PUBLIC_CAMPAIGN_KEYS if k in c}
                          for c in launch.get("campaigns", []) or []
                          if isinstance(c, Mapping)],
        }
    return out


def _public_budget(status: Mapping[str, Any]) -> dict[str, Any]:
    """The profit-based cap without any error detail from the profit read."""
    profit = dict(status.get("profit") or {})
    profit.pop("error_type", None)
    profit["available"] = not profit.pop("error", "")
    return {**status, "profit": profit}


@router.post("/proposals/{proposal_id}/reject", dependencies=_EXECUTE)
def reject_launch_proposal(proposal_id: str):
    """Reject a pending proposal, or clear one whose launch was interrupted
    more than an hour ago. ``not_found`` also means it was already decided."""
    from backend.dropship import launch_policy as policy
    found = policy.reject_proposal(proposal_id)
    return {"status": "ok" if found else "not_found"}


__all__ = ["router", "_safe_error", "_log_failure"]

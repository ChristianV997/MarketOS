"""Launch orchestration for commerce bundles."""
from __future__ import annotations

from dataclasses import dataclass, replace
import hashlib
import json
import logging
from typing import Any, Callable

import requests

from backend.core.persistence import state_path, update_json
from evaluation.contracts import DataQuality

from .contracts import CampaignOutcome, CreativeBundle, LaunchPlan

_log = logging.getLogger(__name__)

# What each live launch has created so far. The artifact registry is rebuilt
# from a capped event log and is empty in a new process, so it can't be the only record.
_LAUNCHES_FILE = "commerce_launches.json"

# Failures after which the platform may already hold the resource.
_NO_ANSWER = (TimeoutError, ConnectionError, requests.Timeout, requests.ConnectionError)

LaunchProvider = Callable[..., dict[str, Any]]
MetricsProvider = Callable[[list[str]], dict[str, Any] | tuple[dict[str, Any], DataQuality]]


def _default_launch_backend() -> tuple[LaunchProvider, LaunchProvider, LaunchProvider, MetricsProvider]:
    """Build wrappers that preserve the LaunchExecutor dictionary contract."""
    from backend.integrations import tiktok_ads

    def _refuse_live() -> None:
        # Nothing supplies uploaded video ids yet, so a live campaign would be
        # built around placeholder creatives. Refuse before creating anything,
        # including when resuming a partial launch.
        if not tiktok_ads._DRY_RUN:
            raise RuntimeError("video_ids_required")

    def _campaign(*, name: str, budget: float) -> dict[str, Any]:
        _refuse_live()
        return {"campaign_id": tiktok_ads.create_campaign(name=name, budget=budget)}

    def _ad_group(*, campaign_id: str, name: str, budget: float) -> dict[str, Any]:
        _refuse_live()
        return {"adgroup_id": tiktok_ads.create_ad_group(campaign_id, name=name, daily_budget=budget)}

    def _ad(*, adgroup_id: str, creative: dict[str, Any]) -> dict[str, Any]:
        _refuse_live()
        canonical = json.dumps(creative, sort_keys=True, separators=(",", ":"))
        creative_id = f"creative_{hashlib.sha256(canonical.encode('utf-8')).hexdigest()[:16]}"
        return {"ad_id": tiktok_ads.create_ad(
            adgroup_id=adgroup_id,
            creative_id=creative_id,
            name=str(creative.get("headline") or "MarketOS Ad"),
            hook=str(creative.get("body") or ""),
            angle=str(creative.get("cta") or ""),
        )}

    def _metrics(campaign_ids: list[str]) -> dict[str, Any]:
        return tiktok_ads.get_metrics(campaign_ids)

    return _campaign, _ad_group, _ad, _metrics


def _normalise_metrics(result: dict[str, Any] | tuple[dict[str, Any], DataQuality], *, dry_run: bool) -> tuple[dict[str, Any], DataQuality]:
    if isinstance(result, tuple):
        metrics, quality = result
        return metrics, quality
    provenance = "simulated" if dry_run else "unknown"
    attribution = "unattributed" if dry_run else "unknown"
    return result, DataQuality(provenance=provenance, attribution=attribution)


def _register_campaign_lineage(bundle: CreativeBundle, plan: LaunchPlan) -> None:
    """Persist the launch lineage so delayed platform metrics can be reconciled.

    The shared artifact registry emits to the replay/event store.  Keeping the
    key deterministic by campaign id means a later outcome updates this exact
    record rather than creating an unrelated analytics row.
    """
    if plan.dry_run or not plan.campaign_id:
        return
    try:
        from backend.contracts.campaign import CampaignAsset
        from backend.contracts.registry import get_registry

        asset = CampaignAsset(
            artifact_id=f"commerce-campaign:{plan.campaign_id}",
            workspace=plan.workspace,
            parent_ids=[bundle.artifact_id, plan.artifact_id],
            campaign_id=plan.campaign_id,
            adgroup_id=plan.adgroup_id,
            ad_ids=list(plan.ad_ids),
            product=plan.product_name,
            hook=bundle.hook,
            angle=bundle.angle,
            phase="commerce",
            budget=plan.budget,
            launched_at=plan.created_at,
            dry_run=False,
            metadata={
                "product_id": plan.product_id,
                "creative_id": plan.creative_id,
                "platform": plan.platform,
                "currency": plan.currency,
            },
        )
        get_registry().register(asset)
    except Exception:
        # A platform launch must not be rolled back because optional replay
        # infrastructure is unavailable; the caller still has its plan/outcome.
        return


def _launch_state_id(plan: LaunchPlan) -> str:
    return f"commerce-launch:{plan.artifact_id}"


def _stored_launch(key: str) -> dict[str, Any]:
    """What earlier runs recorded for this launch. Unreadable is not the same as empty."""
    try:
        with open(state_path(_LAUNCHES_FILE), encoding="utf-8") as handle:
            entry = json.load(handle).get(key, {})
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, AttributeError) as exc:
        raise RuntimeError("launch_state_unavailable") from exc
    if not isinstance(entry, dict):
        raise RuntimeError("launch_state_unavailable")
    return entry


def _update_stored_launch(key: str, change: Callable[[dict[str, Any]], None]) -> None:
    def apply(data: dict[str, Any]) -> bool:
        change(data.setdefault(key, {}))
        return True

    update_json(state_path(_LAUNCHES_FILE), apply)


def _note_step(key: str, **values: Any) -> None:
    try:
        _update_stored_launch(key, lambda entry: entry.update(values))
    except Exception as exc:
        # The step stays marked as under way, so a later run will not repeat it.
        _log.warning("launch_record_failed key=%s error=%s", key, type(exc).__name__)


def _create_once(key: str | None, step: str, call: Callable[[], dict[str, Any]], **extra: Any) -> str:
    """Run one platform create call and return the new id.

    With a *key* (a live launch), the step is marked before the call. If the
    process dies during it, no answer comes back, or the new id can't be saved,
    the resource may exist, so it is never retried automatically. Each step keeps
    its own mark, which a later step can't overwrite. Other provider errors can
    be retried.
    """
    field = f"{step}_id"
    mark = f"{step}_status"
    if key is None:
        return str(call().get(field, "") or "")

    def claim(entry: dict[str, Any]) -> None:
        if entry.get(field) or entry.get(mark) == "creating":
            raise RuntimeError(
                f"launch_unconfirmed: the {step} may already exist; check the ad account, "
                f"then remove {key} from {_LAUNCHES_FILE}"
            )
        entry[mark] = "creating"

    try:
        _update_stored_launch(key, claim)
    except RuntimeError:
        raise
    except Exception as exc:
        raise RuntimeError("launch_state_unavailable") from exc
    try:
        created = str(call().get(field, "") or "")
    except _NO_ANSWER:
        raise
    except Exception:
        _note_step(key, **{mark: "failed"})
        raise
    if created:
        _note_step(key, **{mark: "created", field: created}, **extra)
    else:
        _note_step(key, **{mark: "failed"})
    return created


def _get_launch_state(plan: LaunchPlan):
    try:
        from backend.contracts.registry import get_registry
        return get_registry().get(_launch_state_id(plan))
    except Exception:
        return None


def _save_launch_state(
    bundle: CreativeBundle,
    plan: LaunchPlan,
    *,
    status: str,
    campaign_id: str = "",
    adgroup_id: str = "",
    ad_ids: list[str] | None = None,
    error: str | None = None,
    budget: float | None = None,
) -> None:
    """Checkpoint launch progress in the existing artifact registry."""
    try:
        from backend.contracts.campaign import CampaignAsset
        from backend.contracts.registry import get_registry

        current = _get_launch_state(plan)
        if current is not None and hasattr(current, "with_launch_state"):
            updated = current.with_launch_state(
                status=status,
                campaign_id=campaign_id or current.campaign_id,
                adgroup_id=adgroup_id or current.adgroup_id,
                ad_ids=ad_ids if ad_ids is not None else list(current.ad_ids),
                error=error,
            )
            if budget is not None:
                updated = replace(updated, budget=budget)
            get_registry().register(updated)
            return
        get_registry().register(CampaignAsset(
            artifact_id=_launch_state_id(plan),
            workspace=plan.workspace,
            parent_ids=[bundle.artifact_id, plan.artifact_id],
            campaign_id=campaign_id,
            adgroup_id=adgroup_id,
            ad_ids=list(ad_ids or ()),
            product=plan.product_name,
            phase="commerce",
            budget=plan.budget if budget is None else budget,
            launched_at=plan.created_at,
            dry_run=False,
            launch_status=status,
            metadata={"launch_key": plan.artifact_id, "product_id": plan.product_id, "creative_id": plan.creative_id},
        ))
    except Exception:
        # The platform operation remains authoritative if optional persistence
        # is unavailable; the next retry will still be protected in-process.
        return
@dataclass
class LaunchExecutor:
    """Create campaigns, ad groups, ads, and outcome snapshots."""

    create_campaign: LaunchProvider | None = None
    create_ad_group: LaunchProvider | None = None
    create_ad: LaunchProvider | None = None
    metrics_provider: MetricsProvider | None = None

    def __post_init__(self) -> None:
        # An injected provider's mode is unknown here, so its spend always counts.
        self._injected_provider = any((self.create_campaign, self.create_ad_group, self.create_ad))
        if not (self.create_campaign and self.create_ad_group and self.create_ad and self.metrics_provider):
            campaign, ad_group, ad, metrics = _default_launch_backend()
            self.create_campaign = self.create_campaign or campaign
            self.create_ad_group = self.create_ad_group or ad_group
            self.create_ad = self.create_ad or ad
            self.metrics_provider = self.metrics_provider or metrics

    def execute(self, bundle: CreativeBundle, *, budget: float = 20.0, dry_run: bool = True) -> tuple[LaunchPlan, CampaignOutcome]:
        plan = LaunchPlan.from_bundle(bundle, budget=budget, dry_run=dry_run)

        if dry_run:
            outcome = CampaignOutcome.from_metrics(
                plan,
                {"spend": 0.0, "revenue": 0.0, "impressions": 0, "clicks": 0, "conversions": 0, "metadata": {"dry_run": True}},
                quality=DataQuality(provenance="simulated", attribution="unattributed"),
            )
            return plan, outcome

        from backend.integrations import tiktok_ads
        from backend.risk.gate import spend_lock
        # The built-in backend against simulated TikTok spends nothing.
        live = self._injected_provider or not tiktok_ads._DRY_RUN
        key = _launch_state_id(plan) if live else None
        with spend_lock:
            state = _get_launch_state(plan)
            stored = _stored_launch(key) if key else {}
            campaign_id = str(stored.get("campaign_id") or getattr(state, "campaign_id", "") or "")
            adgroup_id = str(stored.get("adgroup_id") or getattr(state, "adgroup_id", "") or "")
            ad_ids = list(getattr(state, "ad_ids", ()) or ()) or [str(i) for i in (stored.get("ad_id"),) if i]
            saved = float(stored.get("budget") or getattr(state, "budget", 0.0) or 0.0)
            _save_launch_state(
                bundle, plan, status=getattr(state, "launch_status", "planned"),
                campaign_id=campaign_id, adgroup_id=adgroup_id, ad_ids=ad_ids or None, budget=saved or None,
            )

            # The kill switch and daily cap apply here as on every other launch path.
            # Resuming a campaign already counted only re-checks the kill switch.
            # A resumed campaign keeps the amount the gate allowed when it was created.
            budget = plan.budget
            if campaign_id and saved > 0:
                budget = min(budget, saved)
            if not campaign_id:
                from backend.risk.gate import check_caps, check_spend
                gate = (check_spend if live else check_caps)(plan.budget)
                if not gate["allowed"]:
                    raise RuntimeError(f"risk_gate_blocked: {gate['reason']}")
                budget = min(plan.budget, gate["adjusted_amount"])
            elif not (adgroup_id and ad_ids):
                from core.risk.global_risk_engine import global_risk_engine
                if global_risk_engine.kill_switch_active:
                    raise RuntimeError("risk_gate_blocked: kill switch active")
                # Finishing a half-built campaign is still a launch.
                if live:
                    from backend.risk.gate import require_live_approval
                    require_live_approval("tiktok", plan.budget)

            if not campaign_id:
                campaign_id = _create_once(
                    key, "campaign",
                    lambda: self.create_campaign(name=plan.campaign_name, budget=budget),
                    budget=budget,
                )
                if not campaign_id:
                    _save_launch_state(bundle, plan, status="campaign_failed", error="campaign provider returned no campaign_id")
                    raise RuntimeError("campaign provider returned no campaign_id")
                _save_launch_state(bundle, plan, status="campaign_created", campaign_id=campaign_id, budget=budget)
                if live:
                    from backend.risk.gate import record_spend
                    record_spend(budget)

        if not adgroup_id:
            adgroup_id = _create_once(key, "adgroup", lambda: self.create_ad_group(
                campaign_id=campaign_id,
                name=f"{bundle.product_name[:32]}::{bundle.creative_id[:8]}",
                budget=budget,
            ))
            if not adgroup_id:
                _save_launch_state(bundle, plan, status="adgroup_failed", campaign_id=campaign_id, error="ad group provider returned no adgroup_id")
                raise RuntimeError("ad group provider returned no adgroup_id")
            _save_launch_state(bundle, plan, status="adgroup_created", campaign_id=campaign_id, adgroup_id=adgroup_id)

        if not ad_ids:
            ad_id = _create_once(key, "ad", lambda: self.create_ad(
                adgroup_id=adgroup_id,
                creative={"headline": bundle.headline, "body": bundle.primary_text, "cta": bundle.cta},
            ))
            if not ad_id:
                _save_launch_state(bundle, plan, status="ad_failed", campaign_id=campaign_id, adgroup_id=adgroup_id, error="ad provider returned no ad_id")
                raise RuntimeError("ad provider returned no ad_id")
            ad_ids = [ad_id]
            _save_launch_state(bundle, plan, status="ad_created", campaign_id=campaign_id, adgroup_id=adgroup_id, ad_ids=ad_ids)
        ad_id = ad_ids[0] if ad_ids else ""

        plan = LaunchPlan(
            artifact_id=plan.artifact_id,
            workspace=plan.workspace,
            parent_ids=plan.parent_ids,
            product_id=plan.product_id,
            product_name=plan.product_name,
            creative_id=plan.creative_id,
            platform=plan.platform,
            budget=budget,
            currency=plan.currency,
            campaign_name=plan.campaign_name,
            dry_run=False,
            status="launched",
            campaign_id=campaign_id,
            adgroup_id=adgroup_id,
            ad_ids=tuple(ad_ids),
            quality=DataQuality(provenance="unknown", attribution="unknown"),
            reasons=plan.reasons,
        )
        _register_campaign_lineage(bundle, plan)

        metrics_raw = self.metrics_provider([campaign_id]) if campaign_id else {}
        metrics, quality = _normalise_metrics(metrics_raw, dry_run=False)
        metrics = dict(metrics)
        metrics.setdefault("metadata", {})
        metrics["metadata"] = {**metrics["metadata"], "campaign_id": campaign_id, "adgroup_id": adgroup_id, "ad_id": ad_id}

        outcome = CampaignOutcome.from_metrics(plan, metrics, quality=quality)
        _save_launch_state(bundle, plan, status="completed", campaign_id=campaign_id, adgroup_id=adgroup_id, ad_ids=ad_ids)
        return plan, outcome

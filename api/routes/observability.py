"""api.routes.observability — Prometheus, phase, topology, and misc system introspection."""
from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Body, Depends
from fastapi.responses import PlainTextResponse

from backend.identity.operator_gates import runtime_control_gate
from backend.identity.workspaces import WorkspaceAccess
from api.routes._workspace_binding import verified_workspace
from api.routes.event_access import event_read_gate

_log = logging.getLogger(__name__)

router = APIRouter()


@router.get("/metrics/prometheus", response_class=PlainTextResponse)
def prometheus_metrics():
    """Prometheus scrape endpoint — exposes all registered metrics."""
    from backend import api as _core
    if not _core._PROMETHEUS_OK:
        return PlainTextResponse("# prometheus_client not installed\n", media_type="text/plain")
    from prometheus_client import generate_latest, CONTENT_TYPE_LATEST
    return PlainTextResponse(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@router.get("/phase", dependencies=[Depends(event_read_gate)])
def phase_status():
    """Current lifecycle phase and promotion KPIs."""
    try:
        from core.system.phase_controller import phase_controller
        from core.system.resource_allocator import resource_allocator
        status = phase_controller.status()
        alloc  = resource_allocator.describe(
            phase_controller.current,
            total_budget=500.0,
        )
        return {"phase": status, "allocation": alloc}
    except Exception:
        return {"phase": {"phase": "RESEARCH"}, "allocation": {}}


@router.get("/macro", dependencies=[Depends(event_read_gate)])
def macro():
    """Latest FRED macro signals (falls back to static stubs when key absent)."""
    from connectors.macro_signals import get_macro_signals
    try:
        return get_macro_signals()
    except Exception:
        return {"error": "macro signals unavailable"}


@router.get("/replay_buffer", dependencies=[Depends(event_read_gate)])
def replay_buffer_stats():
    """Replay buffer size and readiness."""
    from backend.learning.replay_buffer import replay_buffer as _rb
    return {
        "size": len(_rb),
        "capacity": _rb.capacity,
        "ready": _rb.is_ready(),
    }


@router.get("/bandit", dependencies=[Depends(event_read_gate)])
def bandit_status():
    """LinUCB contextual bandit arm registry (arm names only)."""
    from backend.learning.contextual_bandit import bandit_instance
    b = bandit_instance()
    return {"arms": b.arms, "alpha": b.alpha}


@router.get("/snapshot", dependencies=[Depends(event_read_gate)])
def snapshot():
    """Full runtime snapshot — used by dashboard on initial load before WS connects."""
    try:
        from backend import api as _core
        from backend.runtime.state import build_snapshot
        with _core._lock:
            snap = build_snapshot(_core._state)
        return snap.to_dict()
    except Exception:
        _log.warning("snapshot_failed")
        return {"error": "internal_error"}


@router.get("/runtime/tasks", dependencies=[Depends(event_read_gate)])
def runtime_tasks():
    """Live task inventory: all loops, schedulers, Celery tasks, queues, WS emitters,
    and state writers with their current status and heartbeat timestamps."""
    try:
        from backend.runtime.task_inventory import task_registry
        return {
            "summary": task_registry.summary(),
            "live_threads": task_registry.live_threads(),
            "tasks": task_registry.all(),
        }
    except Exception:
        _log.warning("runtime_tasks_failed")
        return {"error": "internal_error"}


@router.get("/playbook", dependencies=[Depends(event_read_gate)])
def get_playbook(product: str = None):
    """Return stored playbooks and content patterns. Filter by ?product= if desired."""
    try:
        from core.content.playbook import playbook_memory
        from core.content.patterns import pattern_store
        playbooks = playbook_memory.all()
        if product:
            pb = playbook_memory.get(product)
            playbooks = [pb] if pb else []
        return {
            "playbooks": [vars(p) for p in playbooks],
            "patterns":  pattern_store.get_patterns(),
        }
    except Exception:
        _log.warning("get_playbook_failed")
        return {"error": "internal_error"}


@router.get("/runtime/state", dependencies=[Depends(event_read_gate)])
def runtime_state():
    """Return full canonical RuntimeState as JSON."""
    try:
        from backend import api as _core
        from backend.runtime.state import build_runtime_state
        rs = build_runtime_state(_core._state)
        return rs.to_dict()
    except Exception:
        _log.warning("runtime_state_failed")
        return {"error": "internal_error"}


@router.get("/observability/snapshot")
def observability_snapshot(workspace: str | None = None, access: WorkspaceAccess = Depends(event_read_gate)):
    """Full CognitionSnapshot for the given workspace."""
    workspace = verified_workspace(workspace, access)
    try:
        from backend.observability.exporters import cognition_json
        return cognition_json(workspace=workspace)
    except Exception:
        _log.warning("observability_snapshot_failed")
        return {"error": "internal_error", "workspace": workspace}


@router.get("/observability/entropy")
def observability_entropy(workspace: str | None = None, access: WorkspaceAccess = Depends(event_read_gate)):
    """Current entropy report for the workspace."""
    workspace = verified_workspace(workspace, access)
    try:
        from backend.observability.exporters import entropy_json
        return entropy_json(workspace=workspace)
    except Exception:
        _log.warning("observability_entropy_failed")
        return {"error": "internal_error", "workspace": workspace}


@router.get("/observability/traces", dependencies=[Depends(event_read_gate)])
def observability_traces(n: int = 20):
    """Last n completed traces."""
    try:
        from backend.observability.exporters import recent_traces_json
        return recent_traces_json(n=n)
    except Exception:
        _log.warning("observability_traces_failed")
        return {"error": "internal_error"}


@router.get("/topology")
def topology(workspace: str | None = None, access: WorkspaceAccess = Depends(event_read_gate)):
    """Full topology snapshot for the workspace."""
    workspace = verified_workspace(workspace, access)
    try:
        from backend.runtime.topology.topology_snapshot import capture_topology_snapshot
        return capture_topology_snapshot(workspace=workspace).to_dict()
    except Exception:
        _log.warning("topology_failed")
        return {"error": "internal_error", "workspace": workspace}


@router.get("/topology/cognition")
def topology_cognition(workspace: str | None = None, access: WorkspaceAccess = Depends(event_read_gate)):
    """High-level cognitive state map: topology + entropy + heatmap."""
    workspace = verified_workspace(workspace, access)
    try:
        from backend.runtime.topology.cognition_map import cognition_map
        return cognition_map(workspace=workspace)
    except Exception:
        _log.warning("topology_cognition_failed")
        return {"error": "internal_error", "workspace": workspace}


@router.get("/topology/entropy")
def topology_entropy(workspace: str | None = None, access: WorkspaceAccess = Depends(event_read_gate)):
    """Per-node-type entropy overlay for the workspace."""
    workspace = verified_workspace(workspace, access)
    try:
        from backend.runtime.topology.entropy_map import entropy_overlay
        return entropy_overlay(workspace=workspace)
    except Exception:
        _log.warning("topology_entropy_failed")
        return {"error": "internal_error", "workspace": workspace}


@router.get("/governance/schemas", dependencies=[Depends(event_read_gate)])
def governance_schemas():
    """Return all registered schema versions."""
    try:
        from backend.contracts.governance.registry import get_governance_registry
        return get_governance_registry().to_dict()
    except Exception:
        _log.warning("governance_schemas_failed")
        return {"error": "internal_error"}


@router.get("/runtime/inference/providers", dependencies=[Depends(event_read_gate)])
def runtime_inference_providers():
    """Expose current inference provider availability and configured order."""
    try:
        from backend.inference import get_router
        from backend.inference.policies.fallback_policy import FallbackPolicy

        return {
            "providers": get_router().provider_status(),
            "fallback_chain": FallbackPolicy().with_guaranteed_mock(),
        }
    except Exception:
        _log.exception("runtime_inference_providers_failed")
        return {"error": "provider status unavailable"}


@router.get("/runtime/sleep/status", dependencies=[Depends(event_read_gate)])
def runtime_sleep_status():
    """Expose cognitive sleep scheduler status."""
    try:
        from backend.runtime.sleep.replay_scheduler import get_scheduler

        return get_scheduler().status()
    except Exception:
        _log.exception("runtime_sleep_status_failed")
        return {"error": "sleep status unavailable"}


@router.post("/runtime/sleep/run")
def runtime_sleep_run(
    workspace: str | None = None, window_hours: float | None = None,
    access: WorkspaceAccess = Depends(runtime_control_gate),
):
    """Trigger one cognitive sleep cycle immediately.

    ``workspace`` and ``window_hours`` apply to this cycle only. Without a ``workspace`` the cycle covers the
    shared engine label the scheduler is configured for, as its timed cycles do.
    """
    if workspace is not None:
        workspace = verified_workspace(workspace, access)
    try:
        from backend.runtime.sleep.replay_scheduler import get_scheduler

        scheduler = get_scheduler()
        result = scheduler.run_now(workspace=workspace, window_hours=window_hours)
        if result is None:
            return {"error": "sleep cycle failed", "workspace": workspace or scheduler.workspace}
        from backend import api as _core
        return _core._public_sleep_result(result)
    except Exception:
        _log.exception("runtime_sleep_run_failed")
        return {"error": "sleep cycle failed", "workspace": workspace}


@router.get("/runtime/skills", dependencies=[Depends(event_read_gate)])
def runtime_skills():
    """Expose registered runtime skills."""
    try:
        from backend.runtime.skills import get_skill_registry

        return {"skills": get_skill_registry().list_skills()}
    except Exception:
        _log.exception("runtime_skills_failed")
        return {"error": "skill registry unavailable"}


@router.get("/runtime/skills/traces", dependencies=[Depends(event_read_gate)])
def runtime_skill_traces():
    """Expose recent runtime skill execution traces."""
    try:
        from backend.runtime.skills import get_skill_registry

        return {"traces": get_skill_registry().traces()}
    except Exception:
        _log.exception("runtime_skill_traces_failed")
        return {"error": "skill traces unavailable"}


# Skills reach external sources and paid model APIs, so running one needs an operator.
@router.post("/runtime/skills/{skill_name}/execute", dependencies=[Depends(runtime_control_gate)])
def runtime_skill_execute(skill_name: str, payload: dict[str, Any] | None = Body(None)):
    """Execute a registered runtime skill."""
    try:
        from backend.runtime.skills import get_skill_registry

        return get_skill_registry().execute(skill_name, payload or {})
    except KeyError:
        return {"error": f"unknown skill: {skill_name}", "skill": skill_name}
    except Exception:
        _log.exception("runtime_skill_execute_failed skill=%s", skill_name)
        return {"error": "skill execution failed", "skill": skill_name}


__all__ = ["router"]

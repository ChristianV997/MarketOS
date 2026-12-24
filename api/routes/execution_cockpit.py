"""Verified internal, read-only HTTP boundary for the legacy local cockpit.

The local resolver and executor have no transitive tenant ownership or canonical
execution grant. Even preview and dry-run may write local state. Do not call
them from HTTP until those invariants are proven.
"""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.execution_cockpit.cockpit_registry import get_cockpit_registry
from backend.identity.errors import WorkspaceAccessDenied
from backend.identity.http import http_exception
from backend.identity.operator_gates import runtime_control_gate
from backend.identity.workspaces import WorkspaceAccess
from backend.operations.operations_registry import get_operations_registry

router = APIRouter(prefix="/api/cockpit", tags=["execution-cockpit"])
Access = Annotated[WorkspaceAccess, Depends(runtime_control_gate)]


def _limit(value, maximum):
    return max(1, min(int(value), maximum))


def _workspace(access, requested):
    if requested is not None and requested != access.workspace_id:
        raise http_exception(WorkspaceAccessDenied())
    return access.workspace_id


def _mutation_unavailable():
    # No payload, actor, approval ID, or dry-run flag establishes authority.
    raise HTTPException(status_code=403, detail={"code": "cockpit_http_mutation_unavailable"})


def _owned(item, workspace):
    return item is not None and getattr(item, "workspace_id", None) == workspace


def _not_found(field, value):
    # Unowned, missing, and broken links deliberately have the same response.
    return {"status": "not_found", field: value}


class _ScopedReads:
    """Only expose allowlisted scalar fields and verified explicit references.

    Arbitrary payloads, output summaries, metadata, free-form text, approval
    actors/reasons, and opaque output references are local-only: the original
    registry cannot prove the ownership or provenance of their contents.
    """

    def __init__(self, workspace):
        self.workspace = workspace
        self.registry = get_cockpit_registry()

    def action_by_id(self, action_id):
        item = self.registry.get_action(action_id)
        return self.action(item) if getattr(item, "action_id", None) == action_id else None

    def execution_by_id(self, execution_id):
        item = self.registry.get_execution(execution_id)
        return self.execution(item) if getattr(item, "execution_id", None) == execution_id else None

    def _plan(self, plan_id):
        plan = get_operations_registry().get_plan(plan_id)
        return plan if _owned(plan, self.workspace) and plan.plan_id == plan_id else None

    def _task(self, task_id):
        task = get_operations_registry().get_task(task_id)
        return task if _owned(task, self.workspace) and task.task_id == task_id else None

    def action(self, item):
        if not _owned(item, self.workspace):
            return None
        if item.source_plan_id and not self._plan(item.source_plan_id):
            return None
        if item.source_task_id:
            task = self._task(item.source_task_id)
            if not task or (item.source_plan_id and task.metadata.get("plan_id") != item.source_plan_id):
                return None
        if item.source_packet_id:
            packet = get_operations_registry().get_task_packet(item.source_packet_id)
            if (not _owned(packet, self.workspace)
                    or packet.packet_id != item.source_packet_id
                    or not item.source_task_id or packet.task_id != item.source_task_id
                    or not item.source_plan_id or packet.plan_id != item.source_plan_id):
                return None
        # Workspace assertions embedded in the legacy action cannot override
        # verified scope, even though the payload itself is never returned.
        if not isinstance(item.safe_payload, dict):
            return None
        if "workspace_id" in item.safe_payload and item.safe_payload["workspace_id"] != self.workspace:
            return None
        return self._fields(item, ("action_id", "workspace_id", "action_type", "source_task_id",
                                   "source_plan_id", "source_packet_id", "status",
                                   "approval_required", "created_at", "updated_at"))

    def approval(self, item):
        if not _owned(item, self.workspace) or not self.action_by_id(item.action_id):
            return None
        return self._fields(item, ("approval_id", "workspace_id", "action_id", "decision",
                                   "created_at", "decided_at"))

    def execution(self, item):
        if not _owned(item, self.workspace):
            return None
        action = self.action_by_id(item.action_id)
        if not action or item.source_task_id != action["source_task_id"]:
            return None
        return self._fields(item, ("execution_id", "workspace_id", "action_id",
                                   "source_task_id", "status", "started_at", "finished_at"))

    def checkpoint(self, item, execution):
        if (not _owned(item, self.workspace) or item.execution_id != execution["execution_id"]
                or item.action_id != execution["action_id"]):
            return None
        return self._fields(item, ("checkpoint_id", "workspace_id", "execution_id", "action_id",
                                   "checkpoint_type", "created_at"))

    def summary(self, item):
        if not _owned(item, self.workspace) or not self._plan(item.plan_id):
            return None
        for execution_id in item.execution_ids:
            execution = self.execution_by_id(execution_id)
            if not execution:
                return None
            action = self.action_by_id(execution["action_id"])
            if not action or action["source_plan_id"] != item.plan_id:
                return None
        if item.progress_snapshot_id:
            snapshot = get_operations_registry().get_progress_snapshot(item.progress_snapshot_id)
            if (not _owned(snapshot, self.workspace) or snapshot.snapshot_id != item.progress_snapshot_id
                    or snapshot.plan_id != item.plan_id):
                return None
        return self._fields(item, ("summary_id", "workspace_id", "plan_id", "execution_ids",
                                   "completed_count", "blocked_count", "failed_count",
                                   "skipped_count", "progress_snapshot_id", "created_at"))

    @staticmethod
    def _fields(item, fields):
        return {field: getattr(item, field) for field in fields}

    @staticmethod
    def project(items, projector):
        return [public for item in items if (public := projector(item)) is not None]


@router.post("/tasks/{task_id}/resolve")
def resolve_task(task_id: str, access: Access):
    _mutation_unavailable()


@router.post("/plans/{plan_id}/preview")
def preview_plan(plan_id: str, access: Access):
    _mutation_unavailable()


@router.post("/plans/{plan_id}/resolve")
def resolve_plan(plan_id: str, access: Access):
    _mutation_unavailable()


@router.get("/actions")
def actions(access: Access, workspace_id: str | None = None, status: str | None = None,
            action_type: str | None = None, source_task_id: str | None = None, limit: int = Query(100, le=500)):
    scope = _ScopedReads(_workspace(access, workspace_id))
    items = scope.registry.list_actions(scope.workspace, status, action_type, source_task_id, _limit(limit, 500))
    return {"status": "completed", "actions": scope.project(items, scope.action)}


@router.get("/actions/{action_id}")
def action(action_id: str, access: Access):
    scope = _ScopedReads(access.workspace_id)
    return scope.action_by_id(action_id) or _not_found("action_id", action_id)


@router.post("/actions/{action_id}/approval")
def request_approval(action_id: str, access: Access):
    _mutation_unavailable()


@router.post("/approvals/{approval_id}/decide")
def decide(approval_id: str, access: Access):
    _mutation_unavailable()


@router.get("/approvals")
def approvals(access: Access, workspace_id: str | None = None, action_id: str | None = None,
              decision: str | None = None, limit: int = Query(100, le=500)):
    scope = _ScopedReads(_workspace(access, workspace_id))
    items = scope.registry.list_approvals(scope.workspace, action_id, decision, _limit(limit, 500))
    return {"status": "completed", "approvals": scope.project(items, scope.approval)}


@router.post("/actions/{action_id}/execute")
def execute_action(action_id: str, access: Access):
    _mutation_unavailable()


@router.post("/plans/{plan_id}/execute")
def execute_plan(plan_id: str, access: Access):
    _mutation_unavailable()


@router.get("/executions")
def executions(access: Access, workspace_id: str | None = None, action_id: str | None = None,
               source_task_id: str | None = None, status: str | None = None, limit: int = Query(100, le=500)):
    scope = _ScopedReads(_workspace(access, workspace_id))
    items = scope.registry.list_executions(scope.workspace, action_id, source_task_id, status, _limit(limit, 500))
    return {"status": "completed", "executions": scope.project(items, scope.execution)}


@router.get("/executions/{execution_id}")
def execution(execution_id: str, access: Access):
    scope = _ScopedReads(access.workspace_id)
    return scope.execution_by_id(execution_id) or _not_found("execution_id", execution_id)


@router.get("/executions/{execution_id}/checkpoints")
def checkpoints(execution_id: str, access: Access, limit: int = Query(200, le=1000)):
    scope = _ScopedReads(access.workspace_id)
    execution = scope.execution_by_id(execution_id)
    if not execution:
        return _not_found("execution_id", execution_id)
    items = scope.registry.list_checkpoints(workspace_id=scope.workspace, execution_id=execution_id, limit=_limit(limit, 1000))
    return {"status": "completed", "checkpoints": scope.project(items, lambda item: scope.checkpoint(item, execution))}


@router.get("/summaries")
def summaries(access: Access, workspace_id: str | None = None, plan_id: str | None = None,
              limit: int = Query(100, le=500)):
    scope = _ScopedReads(_workspace(access, workspace_id))
    items = scope.registry.list_summaries(scope.workspace, plan_id, _limit(limit, 500))
    return {"status": "completed", "summaries": scope.project(items, scope.summary)}


@router.get("/summaries/{summary_id}")
def summary(summary_id: str, access: Access):
    scope = _ScopedReads(access.workspace_id)
    item = scope.registry.get_summary(summary_id)
    if getattr(item, "summary_id", None) != summary_id:
        return _not_found("summary_id", summary_id)
    return scope.summary(item) or _not_found("summary_id", summary_id)

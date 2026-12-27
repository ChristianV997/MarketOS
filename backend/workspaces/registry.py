"""backend.workspaces.registry — durable ClientWorkspace catalog.

Single JSON file under state/ (state_path/save_json_atomic/load_json — the
same idiom PatternStore/PlaybookMemory/CalibrationStore already use). No new
persistence primitive, no database.
"""
from __future__ import annotations

import threading

from backend.core.persistence import load_json, save_json_atomic, state_path

from .client_workspace import ClientWorkspace

_DEFAULT_FILENAME = "workspaces.json"


def _without_timestamps(row: dict) -> dict:
    return {key: value for key, value in row.items() if key not in ("created_at", "updated_at")}


class WorkspaceRegistry:
    def __init__(self, path: str | None = None) -> None:
        self._path = path or state_path(_DEFAULT_FILENAME)
        self._lock = threading.Lock()

    def _load(self) -> dict[str, dict]:
        return load_json(self._path, default={}) or {}

    def _persist(self, all_data: dict[str, dict]) -> bool:
        return save_json_atomic(self._path, all_data)

    def register(self, workspace: ClientWorkspace) -> ClientWorkspace:
        """Store ``workspace`` and return the canonical entry; use the return value.

        Every request builds its own default workspace, whose name (so its id) is shared.
        One that differs only in timestamps is already registered: rewriting it would
        invalidate the entry that overlapping requests are bound to (``ArtifactStore``
        requires an exact match).
        """
        with self._lock:
            data = self._load()
            row = workspace.to_dict()
            stored = data.get(workspace.workspace_id)
            if stored is not None and _without_timestamps(stored) == _without_timestamps(row):
                return ClientWorkspace.from_dict(stored)
            data[workspace.workspace_id] = row
            self._persist(data)
        return workspace

    def get(self, workspace_id: str) -> ClientWorkspace | None:
        data = self._load()
        row = data.get(workspace_id)
        return ClientWorkspace.from_dict(row) if row else None

    def by_name(self, name: str) -> ClientWorkspace | None:
        for row in self._load().values():
            if row.get("name") == name:
                return ClientWorkspace.from_dict(row)
        return None

    def list_all(self) -> list[ClientWorkspace]:
        return [ClientWorkspace.from_dict(row) for row in self._load().values()]

    def update(self, workspace: ClientWorkspace) -> ClientWorkspace:
        workspace.touch()
        with self._lock:
            data = self._load()
            data[workspace.workspace_id] = workspace.to_dict()
            self._persist(data)
        return workspace


_registry: WorkspaceRegistry | None = None
_registry_lock = threading.Lock()


def get_workspace_registry() -> WorkspaceRegistry:
    global _registry
    if _registry is None:
        with _registry_lock:
            if _registry is None:
                _registry = WorkspaceRegistry()
    return _registry

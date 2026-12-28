"""backend.workspaces.registry — durable ClientWorkspace catalog.

Single JSON file under state/, read again on every call. The API, the orchestrator
and operator commands all write it, so changes go through ``update_json``, which
locks it across processes.
"""
from __future__ import annotations

import logging
import threading

from backend.core.persistence import load_json, state_path, update_json

from .client_workspace import ClientWorkspace

_log = logging.getLogger(__name__)

_DEFAULT_FILENAME = "workspaces.json"


def _without_timestamps(row: dict) -> dict:
    return {key: value for key, value in row.items() if key not in ("created_at", "updated_at")}


def _listed(workspace_id: str, row: dict) -> ClientWorkspace:
    """The entry as saved. A row from an older format may lack fields; reading it twice gives the same values."""
    return ClientWorkspace.from_dict(
        {"created_at": 0.0, "updated_at": 0.0, **row, "workspace_id": row.get("workspace_id") or workspace_id}
    )


def _entry(workspace_id: str, row: dict) -> ClientWorkspace:
    """The settings stored under ``workspace_id``, which is the identity: a row can't point at another workspace."""
    workspace = _listed(workspace_id, row)
    if workspace.workspace_id != workspace_id:
        raise ValueError("workspace_entry_names_another_workspace")
    return workspace


class WorkspaceRegistry:
    def __init__(self, path: str | None = None) -> None:
        self._path = path or state_path(_DEFAULT_FILENAME)

    def _load(self) -> dict[str, dict]:
        return load_json(self._path, default={}) or {}

    def _change(self, change) -> None:
        try:
            update_json(self._path, change)
        except Exception as exc:  # callers read back what was stored; a lost write must be visible
            _log.warning("workspace_not_saved error=%s", type(exc).__name__)

    def register(self, workspace: ClientWorkspace) -> ClientWorkspace:
        """Store ``workspace`` and return the canonical entry; use the return value.

        Every request builds its own default workspace, whose name (so its id) is shared.
        One that differs only in timestamps is already registered: rewriting it would
        invalidate the entry that overlapping requests are bound to (``ArtifactStore``
        requires an exact match).
        """
        row = workspace.to_dict()

        def same(stored: dict | None) -> bool:
            return stored is not None and _without_timestamps(stored) == _without_timestamps(row)

        stored = self._load().get(workspace.workspace_id)
        if same(stored):  # the usual case needs no lock
            return _entry(workspace.workspace_id, stored)
        canonical = row

        def change(data: dict[str, dict]) -> bool:
            nonlocal canonical
            if same(data.get(workspace.workspace_id)):  # registered by someone else meanwhile
                canonical = data[workspace.workspace_id]
                return False
            data[workspace.workspace_id] = row
            return True

        self._change(change)
        return workspace if canonical is row else _entry(workspace.workspace_id, canonical)

    def register_if_absent(self, workspace: ClientWorkspace) -> ClientWorkspace:
        """Store ``workspace`` only if its id is new and return the stored entry; use the return value.

        For first use, and for a service run that was handed a workspace: settings saved after the caller's own
        lookup, by any process, are kept.
        """
        stored = self._load().get(workspace.workspace_id)

        def change(data: dict[str, dict]) -> bool:
            nonlocal stored
            stored = data.get(workspace.workspace_id)
            if stored is None:
                data[workspace.workspace_id] = workspace.to_dict()
            return stored is None

        if stored is None:  # an entry that exists needs no lock
            self._change(change)
        return workspace if stored is None else _entry(workspace.workspace_id, stored)

    def get(self, workspace_id: str) -> ClientWorkspace | None:
        data = self._load()
        row = data.get(workspace_id)
        return _entry(workspace_id, row) if row else None

    def by_name(self, name: str) -> ClientWorkspace | None:
        """The entry with this name. A name is only a label, so one that several entries share picks none of them."""
        found = [(key, row) for key, row in self._load().items() if row.get("name") == name]
        if len(found) > 1:
            raise ValueError("ambiguous_workspace_name")
        return _entry(*found[0]) if found else None

    def list_all(self) -> list[ClientWorkspace]:
        return [_listed(key, row) for key, row in self._load().items()]

    def update(self, workspace: ClientWorkspace) -> ClientWorkspace:
        workspace.touch()

        def change(data: dict[str, dict]) -> bool:
            data[workspace.workspace_id] = workspace.to_dict()
            return True

        self._change(change)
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

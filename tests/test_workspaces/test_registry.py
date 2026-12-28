"""Tests for backend.workspaces.registry.WorkspaceRegistry."""
import os

from backend.workspaces.client_workspace import ClientWorkspace
from backend.workspaces.registry import WorkspaceRegistry


def test_register_get_by_name_list_all(tmp_path):
    reg = WorkspaceRegistry(path=str(tmp_path / "workspaces.json"))
    ws = ClientWorkspace(name="own-store")
    reg.register(ws)

    assert reg.get(ws.workspace_id).name == "own-store"
    assert reg.by_name("own-store").workspace_id == ws.workspace_id
    assert len(reg.list_all()) == 1


def test_get_unknown_returns_none(tmp_path):
    reg = WorkspaceRegistry(path=str(tmp_path / "workspaces.json"))
    assert reg.get("nonexistent") is None
    assert reg.by_name("nonexistent") is None


def test_persists_across_fresh_instance(tmp_path):
    path = str(tmp_path / "workspaces.json")
    reg1 = WorkspaceRegistry(path=path)
    ws = ClientWorkspace(name="own-store")
    reg1.register(ws)

    reg2 = WorkspaceRegistry(path=path)  # simulates a fresh process/restart
    assert reg2.get(ws.workspace_id) is not None
    assert reg2.get(ws.workspace_id).name == "own-store"


def test_update_bumps_updated_at_and_persists(tmp_path):
    reg = WorkspaceRegistry(path=str(tmp_path / "workspaces.json"))
    ws = ClientWorkspace(name="own-store")
    reg.register(ws)
    original_updated = ws.updated_at

    ws.live_mode_enabled = True
    reg.update(ws)

    reloaded = reg.get(ws.workspace_id)
    assert reloaded.live_mode_enabled is True
    assert reloaded.updated_at >= original_updated


def test_register_creates_parent_directory(tmp_path):
    path = str(tmp_path / "nested" / "dir" / "workspaces.json")
    reg = WorkspaceRegistry(path=path)
    reg.register(ClientWorkspace(name="x"))
    assert os.path.exists(path)


def test_registering_an_equivalent_workspace_keeps_the_stored_identity(tmp_path):
    reg = WorkspaceRegistry(path=str(tmp_path / "workspaces.json"))
    first = reg.register(ClientWorkspace(name="shared", created_at=1.0, updated_at=1.0))
    second = reg.register(ClientWorkspace(name="shared", created_at=2.0, updated_at=2.0))

    assert second.to_dict() == first.to_dict() == reg.get(first.workspace_id).to_dict()


def test_registering_changed_settings_still_replaces_the_entry(tmp_path):
    reg = WorkspaceRegistry(path=str(tmp_path / "workspaces.json"))
    ws = reg.register(ClientWorkspace(name="shared"))
    reg.register(ClientWorkspace(name="shared", dry_run_default=False))

    assert reg.get(ws.workspace_id).dry_run_default is False


def test_update_without_other_changes_persists_updated_at(tmp_path):
    reg = WorkspaceRegistry(path=str(tmp_path / "workspaces.json"))
    ws = reg.register(ClientWorkspace(name="shared", updated_at=1.0))
    reg.update(ws)

    assert reg.get(ws.workspace_id).updated_at > 1.0


def test_first_use_registration_never_replaces_saved_settings(tmp_path):
    path = str(tmp_path / "workspaces.json")
    reg = WorkspaceRegistry(path=path)
    default = ClientWorkspace(name="shared")
    assert reg.register_if_absent(default).to_dict() == default.to_dict() == reg.get(default.workspace_id).to_dict()

    reg.update(ClientWorkspace(name="shared", budget_ceiling_monthly=300.0))
    assert reg.register_if_absent(default).budget_ceiling_monthly == 300.0
    assert reg.get(default.workspace_id).budget_ceiling_monthly == 300.0


def test_settings_saved_between_the_lookup_and_the_lock_are_kept(tmp_path, monkeypatch):
    path = str(tmp_path / "workspaces.json")
    reg, other = WorkspaceRegistry(path=path), WorkspaceRegistry(path=path)
    default, load = ClientWorkspace(name="shared"), reg._load

    def load_then_operator_saves():
        found = load()
        other.update(ClientWorkspace(name="shared", budget_ceiling_monthly=300.0))
        return found

    monkeypatch.setattr(reg, "_load", load_then_operator_saves)
    assert reg.register_if_absent(default).budget_ceiling_monthly == 300.0
    assert other.get(default.workspace_id).budget_ceiling_monthly == 300.0


def test_a_service_run_without_a_workspace_keeps_the_saved_default_settings(tmp_path, monkeypatch):
    import backend.workspaces.registry as module
    from services.ecommerce_operator.experiment import create_commerce_experiment

    reg = WorkspaceRegistry(path=str(tmp_path / "workspaces.json"))
    monkeypatch.setattr(module, "_registry", reg)
    saved = reg.update(ClientWorkspace(name="ephemeral", budget_ceiling_per_experiment=25.0))
    assert create_commerce_experiment("Widget").inputs["budget_ceiling"] == 25.0
    assert reg.get(saved.workspace_id).budget_ceiling_per_experiment == 25.0

"""A live launch is not created a second time after a restart or a crash."""
from __future__ import annotations

import pytest
import requests

from backend.commerce import LaunchExecutor
from backend.commerce import launch as launch_module
from backend.contracts import registry as registry_module
from backend.integrations import tiktok_ads
from tests.test_commerce_launch_spend_gate import _bundle, engine  # noqa: F401 - fixture

pytestmark = pytest.mark.usefixtures("live_approved")


@pytest.fixture(autouse=True)
def _own_launch_file(monkeypatch, tmp_path):
    monkeypatch.setattr(launch_module, "state_path", lambda name: str(tmp_path / name), raising=False)


def _restart(monkeypatch) -> None:
    """A new process starts with an empty artifact registry."""
    monkeypatch.setattr(registry_module, "_registry", None)


def _executor(calls: list, **overrides) -> LaunchExecutor:
    def step(name, key):
        def call(**kwargs):
            calls.append((name, kwargs.get("budget")))
            return {key: f"{name}-{len(calls)}"}
        return call

    providers = {
        "create_campaign": step("campaign", "campaign_id"),
        "create_ad_group": step("adgroup", "adgroup_id"),
        "create_ad": step("ad", "ad_id"),
        "metrics_provider": lambda _ids: {},
    }
    providers.update(overrides)
    return LaunchExecutor(**providers)


def _names(calls: list) -> list[str]:
    return [name for name, _ in calls]


def test_a_restart_does_not_launch_the_same_bundle_again(monkeypatch, engine):
    bundle, calls = _bundle(), []
    first, _ = _executor(calls).execute(bundle, budget=20.0, dry_run=False)

    _restart(monkeypatch)
    second, _ = _executor(calls).execute(bundle, budget=20.0, dry_run=False)

    assert _names(calls) == ["campaign", "adgroup", "ad"]
    assert (second.campaign_id, second.adgroup_id, second.ad_ids) == (first.campaign_id, first.adgroup_id, first.ad_ids)
    assert engine.today_spend() == 20.0


def test_a_half_built_launch_resumes_after_a_restart_with_its_capped_budget(monkeypatch, engine):
    bundle, calls = _bundle(), []

    def refuses(**_kwargs):
        raise RuntimeError("temporary ad group failure")

    with pytest.raises(RuntimeError, match="temporary"):
        _executor(calls, create_ad_group=refuses).execute(bundle, budget=80.0, dry_run=False)
    _restart(monkeypatch)
    plan, _ = _executor(calls).execute(bundle, budget=80.0, dry_run=False)

    assert calls == [("campaign", 50.0), ("adgroup", 50.0), ("ad", None)]
    assert plan.budget == 50.0


class _ProcessDied(BaseException):
    pass


@pytest.mark.parametrize("step,provider,done", [
    ("campaign", "create_campaign", []),
    ("adgroup", "create_ad_group", ["campaign"]),
    ("ad", "create_ad", ["campaign", "adgroup"]),
])
def test_a_step_cut_off_mid_call_is_not_repeated(monkeypatch, engine, step, provider, done):
    bundle, calls = _bundle(), []

    def dies(**_kwargs):
        raise _ProcessDied

    with pytest.raises(_ProcessDied):
        _executor(calls, **{provider: dies}).execute(bundle, budget=20.0, dry_run=False)
    _restart(monkeypatch)
    with pytest.raises(RuntimeError, match=f"launch_unconfirmed: the {step}"):
        _executor(calls).execute(bundle, budget=20.0, dry_run=False)

    assert _names(calls) == done


def test_a_launch_already_under_way_elsewhere_is_not_started_twice(engine):
    bundle, calls, seen = _bundle(), [], []

    def campaign(**_kwargs):
        with pytest.raises(RuntimeError, match="launch_unconfirmed"):
            # A second process reaches the same launch before the first has an id.
            launch_module._create_once(seen[0], "campaign", lambda: pytest.fail("created twice"))
        return {"campaign_id": "c-1"}

    executor = _executor(calls, create_campaign=campaign)
    plan_key = launch_module.LaunchPlan.from_bundle(bundle, budget=20.0, dry_run=False)
    seen.append(launch_module._launch_state_id(plan_key))
    plan, _ = executor.execute(bundle, budget=20.0, dry_run=False)

    assert plan.campaign_id == "c-1"


@pytest.mark.parametrize("content", ["not json", "[]"])
def test_a_launch_record_that_cannot_be_read_stops_live_launches(tmp_path, engine, content):
    (tmp_path / "commerce_launches.json").write_text(content, encoding="utf-8")
    calls: list = []

    with pytest.raises(RuntimeError, match="launch_state_unavailable"):
        _executor(calls).execute(_bundle(), budget=20.0, dry_run=False)

    assert calls == []


def test_simulated_launches_leave_no_record(monkeypatch, tmp_path, engine):
    monkeypatch.setattr(tiktok_ads, "_DRY_RUN", True)

    LaunchExecutor().execute(_bundle(), budget=20.0, dry_run=False)

    assert not (tmp_path / "commerce_launches.json").exists()


def test_a_lost_write_of_the_campaign_id_never_creates_a_second_campaign(monkeypatch, engine):
    bundle, calls = _bundle(), []
    real_update = launch_module._update_stored_launch
    writes = []

    def lose_second_write(key, change):
        writes.append(key)
        if len(writes) == 2:  # the write that records the new campaign id
            raise OSError("disk full")
        real_update(key, change)

    monkeypatch.setattr(launch_module, "_update_stored_launch", lose_second_write)
    _executor(calls).execute(bundle, budget=20.0, dry_run=False)
    _restart(monkeypatch)

    with pytest.raises(RuntimeError, match="launch_unconfirmed"):
        _executor(calls).execute(bundle, budget=20.0, dry_run=False)
    assert _names(calls) == ["campaign", "adgroup", "ad"]
    assert engine.today_spend() == 20.0


@pytest.mark.parametrize("error", [TimeoutError("sent, no answer"), requests.ReadTimeout("no answer"),
                                   requests.ConnectionError("reset")])
def test_a_call_that_may_have_reached_the_platform_is_not_retried(monkeypatch, engine, error):
    bundle, calls = _bundle(), []

    def no_answer(**_kwargs):
        calls.append(("campaign", None))
        raise error

    with pytest.raises(type(error)):
        _executor(calls, create_campaign=no_answer).execute(bundle, budget=20.0, dry_run=False)

    with pytest.raises(RuntimeError, match="launch_unconfirmed"):
        _executor(calls).execute(bundle, budget=20.0, dry_run=False)
    assert _names(calls) == ["campaign"]

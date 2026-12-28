"""Global pytest configuration.

Isolate all on-disk persistence into a throwaway temp directory so tests
never read or write the real ``state/`` directory. These env vars are set at
import time — before any application module computes its snapshot-path
constants — so every store persists into (and restores from) the temp dir,
keeping tests hermetic and free of cross-run pollution.
"""
import os
import tempfile
from pathlib import Path

import pytest

_TEST_STATE_DIR = tempfile.mkdtemp(prefix="marketos_test_state_")
os.environ["MARKETOS_STATE_DIR"] = _TEST_STATE_DIR
# The workflow journal reads STATE_DIR instead. Without this, every xdist worker
# appends to the checkout's own state/ and reads the other workers' entries.
os.environ["STATE_DIR"] = _TEST_STATE_DIR
os.environ["PATTERNSTORE_PATH"] = os.path.join(_TEST_STATE_DIR, "patternstore.json")
# Disable the discovery signal cache: the temp state dir is session-scoped, so
# a nonzero TTL would leak one test's (monkeypatched) signals into the next.
os.environ["SIGNAL_CACHE_TTL_H"] = "0"
# The owner's profit-based daily cap ($10 to start) applies to every real
# launch through the risk gate. Suites that exercise other launch paths with
# larger budgets get a high base cap; the dropship cap tests delete this to
# check the $10 default.
os.environ.setdefault("DROPSHIP_BASE_DAILY_CAP", "1000000")

# Live provider validation is a separate, operator-authorized lane, never an
# incidental consequence of credentials or DRY_RUN flags in the ordinary suite.
_LIVE_MARK = "marketos_live_integration"
_LIVE_FLAG = "--marketos-live-integration"
_LIVE_FILE = Path(__file__).resolve().parent / "tests/test_real_api_integration.py"


def pytest_addoption(parser):
    parser.addoption(
        _LIVE_FLAG,
        action="store_true",
        default=False,
        help="Explicitly opt into the single operator-authorized live integration file",
    )


def pytest_configure(config):
    if not config.getoption(_LIVE_FLAG):
        return
    # Validate before collection, so a mixed or inherited opt-in cannot
    # import the integration module or evaluate its credential checks.
    explicit_args = config.invocation_params.args
    expected = _LIVE_FILE.resolve()
    if (
        _LIVE_FLAG not in explicit_args
        or len(config.args) != 1
        or (config.invocation_params.dir / config.args[0]).resolve() != expected
        or not any(
            (config.invocation_params.dir / arg).resolve() == expected
            for arg in explicit_args if not arg.startswith("-")
        )
    ):
        raise pytest.UsageError(
            "MarketOS live integration requires a direct explicit flag and the isolated live test file only"
        )


class _DisabledLiveModule(pytest.Module):
    def collect(self):
        # Do not import this module, even when named explicitly on the ordinary
        # command line. Report a collection skip rather than a false pass.
        pytest.skip("live integration: explicit isolated manual lane only", allow_module_level=True)


def pytest_pycollect_makemodule(module_path, parent):
    expected = _LIVE_FILE.resolve()
    if module_path.resolve() == expected and not parent.config.getoption(_LIVE_FLAG):
        return _DisabledLiveModule.from_parent(parent, path=module_path)
    return None


def pytest_collection_modifyitems(config, items):
    selected = config.getoption(_LIVE_FLAG)
    if not selected:
        for item in items:
            if item.get_closest_marker(_LIVE_MARK):
                item.add_marker(pytest.mark.skip(reason="live integration: explicit isolated manual lane only"))
        return

    expected = _LIVE_FILE.resolve()
    if not items or any(item.path.resolve() != expected or not item.get_closest_marker(_LIVE_MARK) for item in items):
        raise pytest.UsageError("MarketOS live integration requires the isolated marked live test file only")


@pytest.fixture
def live_approved(monkeypatch):
    """Pretend a live action was approved, to test what happens after approval.

    Nothing approves one without an operator's grant file, which tests never have.
    """
    from backend.risk import gate

    monkeypatch.setattr(gate, "live_action_approved", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(gate, "spend_approved", lambda *_args, **_kwargs: True)


@pytest.fixture
def sign_in_operator(monkeypatch):
    """``sign_in_operator(app)`` opens the operator gates of ``app`` until the test ends.

    For tests of what a route does for an authorized caller. That every route refuses anyone
    else is covered by ``tests/identity/test_route_sign_in.py``.
    """
    from api.routes.event_access import event_read_gate
    from backend.identity.operator_gates import intelligence_run_gate, runtime_control_gate
    from backend.identity.workspaces import WorkspaceAccess

    operator = WorkspaceAccess(
        "https://issuer.test", "synthetic-operator", "ws_synthetic", "internal", "synthetic", "internal_operator",
    )

    def sign_in(app):
        for gate in (event_read_gate, intelligence_run_gate, runtime_control_gate):
            monkeypatch.setitem(app.dependency_overrides, gate, lambda: operator)

    return sign_in

# Launch-policy state (trial in progress, launch gap, proposals, learned
# winners) would otherwise carry from one test's dropship cycle into the
# next and block its launch, since the temp state dir is session-scoped.
_PER_TEST_STATE_FILES = (
    "dropship_launches.json", "dropship_proposals.json", "dropship_learning.json",
    "campaign_metric_cursors.json",
)


@pytest.fixture(autouse=True)
def _reset_dropship_launch_state():
    for name in _PER_TEST_STATE_FILES:
        try:
            os.remove(os.path.join(_TEST_STATE_DIR, name))
        except FileNotFoundError:
            pass
    yield

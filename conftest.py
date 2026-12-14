"""Global pytest configuration.

Isolate all on-disk persistence into a throwaway temp directory so tests
never read or write the real ``state/`` directory. These env vars are set at
import time — before any application module computes its snapshot-path
constants — so every store persists into (and restores from) the temp dir,
keeping tests hermetic and free of cross-run pollution.
"""
import os
import tempfile

_TEST_STATE_DIR = tempfile.mkdtemp(prefix="marketos_test_state_")
os.environ["MARKETOS_STATE_DIR"] = _TEST_STATE_DIR
os.environ["PATTERNSTORE_PATH"] = os.path.join(_TEST_STATE_DIR, "patternstore.json")
# Disable the discovery signal cache: the temp state dir is session-scoped, so
# a nonzero TTL would leak one test's (monkeypatched) signals into the next.
os.environ["SIGNAL_CACHE_TTL_H"] = "0"


import pytest  # noqa: E402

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

"""Static contract for the optional Browser Use worker image.

No image build, network access or browser runner is needed.
"""
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[2]


def test_worker_tracks_canonical_python_and_uses_one_isolated_resolver_install():
    text = (ROOT / "Dockerfile.browser-use-worker").read_text(encoding="utf-8")
    declared = (ROOT / ".python-version").read_text(encoding="utf-8").strip()
    major_minor = ".".join(declared.split(".")[:2])
    assert re.search(rf"^FROM python:{re.escape(major_minor)}-slim$", text, re.M)
    assert re.search(r"^ARG BROWSER_USE_VERSION=0\.13\.6$", text, re.M)
    assert "COPY requirements-browser-use-worker.txt ." in text
    assert not re.search(r"\brequirements\.txt\b", text)
    # Join Dockerfile continuation lines to assert the SDK and service profile
    # participate in one resolver call; pip check follows in the same RUN.
    logical = text.replace("\\\n", " ")
    installs = [line for line in logical.splitlines() if "pip install" in line]
    assert len(installs) == 1
    install = installs[0]
    assert install.startswith("RUN ")
    assert "-r requirements-browser-use-worker.txt" in install
    assert '"browser-use==${BROWSER_USE_VERSION}"' in install
    assert "&& pip check" in install


def test_worker_manifest_is_only_pinned_direct_service_dependencies():
    manifest = (ROOT / "requirements-browser-use-worker.txt").read_text(encoding="utf-8")
    requirements = [line.strip() for line in manifest.splitlines() if line.strip() and not line.startswith("#")]
    assert all(re.fullmatch(r"[a-zA-Z0-9_-]+==[0-9.]+", line) for line in requirements)
    assert {line.split("==")[0] for line in requirements} == {"fastapi", "pydantic", "uvicorn", "httpx"}
    assert len(requirements) == 4

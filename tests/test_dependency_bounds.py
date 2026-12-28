"""Shipped packages move by patch release unless someone changes a manifest.

Images and CI resolve the manifests afresh, so an open range lets a new minor
release reach production before any test has seen it. The bounds live in a
constraints file for the Python they were tested on, which keeps
requirements.txt installable on older ones.
"""
from pathlib import Path

import pytest
import yaml
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

ROOT = Path(__file__).parents[1]
BOUNDING = {"==", "~=", "<", "<="}


def _requirements(filename):
    found = []
    for raw in (ROOT / filename).read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if line and not line.startswith("-"):
            found.append(Requirement(line))
    return found


def _bounded(requirement):
    return any(item.operator in BOUNDING for item in requirement.specifier)


@pytest.mark.parametrize("filename", ["requirements.txt", "requirements-dev.txt"])
def test_every_listed_package_has_an_upper_bound(filename):
    constrained = {canonicalize_name(item.name) for item in _requirements("constraints-py312.txt") if _bounded(item)}
    unbounded = [item.name for item in _requirements(filename)
                 if not _bounded(item) and canonicalize_name(item.name) not in constrained]
    assert unbounded == []


def test_constraints_are_lines_pip_accepts():
    # pip refuses extras in a constraints file.
    assert [item.name for item in _requirements("constraints-py312.txt") if item.extras] == []


def test_the_image_and_the_ci_jobs_apply_the_constraints():
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "pip install --no-cache-dir -r requirements.txt -c constraints-py312.txt" in dockerfile
    jobs = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))["jobs"]
    for name in ("dependency-audit", "test", "quality-advisory"):
        assert jobs[name]["env"]["PIP_CONSTRAINT"].endswith("/constraints-py312.txt"), name
        python = next(step for step in jobs[name]["steps"]
                      if step.get("uses", "").startswith("actions/setup-python@"))
        assert python["with"]["python-version"] == "3.12", name

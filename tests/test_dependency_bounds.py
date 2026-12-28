"""Shipped packages move by patch release unless someone changes the manifest.

Every install (images, CI, deploys) resolves these files afresh, so an open range
lets a new minor release reach production before any test has seen it.
"""
from pathlib import Path

import pytest
from packaging.requirements import Requirement

ROOT = Path(__file__).parents[1]
BOUNDING = {"==", "~=", "<", "<="}


@pytest.mark.parametrize("filename", ["requirements.txt", "requirements-dev.txt"])
def test_every_listed_package_has_an_upper_bound(filename):
    unbounded = []
    for raw in (ROOT / filename).read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or line.startswith("-"):
            continue
        requirement = Requirement(line)
        if not any(item.operator in BOUNDING for item in requirement.specifier):
            unbounded.append(requirement.name)
    assert unbounded == []

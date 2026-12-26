"""Contract and executable CI-policy checks for FastAPI exception disclosure."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
RULE_PATH = ROOT / "semgrep" / "ai-safety.yml"
FIXTURE_PATH = ROOT / "semgrep" / "ai-safety.py"
WORKFLOW_PATH = ROOT / ".github" / "workflows" / "ci.yml"
RULE_ID = "marketos-fastapi-raw-exception-detail"


def test_semgrep_policy_contains_narrow_exception_disclosure_rule() -> None:
    policy = RULE_PATH.read_text(encoding="utf-8")
    assert policy.count(f"id: {RULE_ID}") == 1
    rule = policy.split(f"  - id: {RULE_ID}", 1)[1].split("\n  - id:", 1)[0]
    assert "severity: ERROR" in rule
    assert "detail=$DETAIL" in rule
    assert "str($EXCEPTION)" in rule
    assert "repr($EXCEPTION)" in rule
    assert "pattern-regex" in rule
    assert '"api/**"' in rule
    assert '"backend/api.py"' in rule
    assert '"backend/sidecars/**"' in rule
    # Synthetic examples must not become production findings when blocking.
    assert '"semgrep/ai-safety.py"' not in rule


def test_blocking_semgrep_job_loads_the_canonical_policy() -> None:
    workflow = WORKFLOW_PATH.read_text(encoding="utf-8")
    assert "semgrep scan --config semgrep/ai-safety.yml --json" in workflow
    assert "semgrep scan --config semgrep/ai-safety.yml --severity ERROR --error" in workflow


def test_semgrep_fixture_covers_positive_and_negative_contracts() -> None:
    fixture = FIXTURE_PATH.read_text(encoding="utf-8")
    assert fixture.count(f"ruleid: {RULE_ID}") == 6
    assert fixture.count(f"ok: {RULE_ID}") == 4


def test_error_policy_executes_positive_and_negative_controls(tmp_path: Path) -> None:
    semgrep = shutil.which("semgrep")
    if semgrep is None:
        if os.environ.get("MARKETOS_REQUIRE_SEMGREP") == "1":
            pytest.fail("Semgrep is required for the policy regression job")
        pytest.skip("Semgrep unavailable; run the dedicated policy regression job")

    # Evaluate only synthetic code, under a path covered by the production rule.
    target = tmp_path / "api" / "ai-safety.py"
    target.parent.mkdir()
    fixture = FIXTURE_PATH.read_text(encoding="utf-8")
    target.write_text(fixture, encoding="utf-8")
    lines = fixture.splitlines()
    expected = {i + 2 for i, line in enumerate(lines) if f"ruleid: {RULE_ID}" in line}
    safe = {i + 2 for i, line in enumerate(lines) if f"ok: {RULE_ID}" in line}
    env = os.environ.copy()
    env["SEMGREP_SEND_METRICS"] = "off"

    def scan() -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [semgrep, "scan", "--config", str(RULE_PATH), "--severity", "ERROR",
             "--error", "--json", "--disable-version-check", "--metrics=off",
             "api/ai-safety.py"],
            cwd=tmp_path, env=env, capture_output=True, text=True, timeout=60,
            check=False,
        )

    positive = scan()
    assert positive.returncode == 1, positive.stderr[-2000:]
    payload = json.loads(positive.stdout)
    assert not payload.get("errors"), payload.get("errors")
    results = payload["results"]
    assert all(r["check_id"].endswith(RULE_ID) for r in results)
    actual = {r["start"]["line"] for r in results}
    assert actual == expected
    assert actual.isdisjoint(safe)
    assert all(r["extra"]["severity"] == "ERROR" for r in results)

    target.write_text(
        'def safe(exception):\n'
        '    return {"error": "internal_error", "type": type(exception).__name__}\n',
        encoding="utf-8",
    )
    negative = scan()
    assert negative.returncode == 0, negative.stderr[-2000:]
    payload = json.loads(negative.stdout)
    assert not payload.get("errors"), payload.get("errors")
    assert not payload["results"]


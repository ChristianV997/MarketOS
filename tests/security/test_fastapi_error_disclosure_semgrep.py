"""Contract checks for the FastAPI exception-disclosure Semgrep guard."""

from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
RULE_PATH = ROOT / "semgrep" / "ai-safety.yml"
FIXTURE_PATH = ROOT / "semgrep" / "ai-safety.py"
WORKFLOW_PATH = ROOT / ".github" / "workflows" / "ci.yml"
RULE_ID = "marketos-fastapi-raw-exception-detail"


def test_semgrep_policy_contains_narrow_exception_disclosure_rule() -> None:
    policy = RULE_PATH.read_text(encoding="utf-8")

    assert policy.count(f"id: {RULE_ID}") == 1
    rule = policy.split(f"  - id: {RULE_ID}", 1)[1].split("\n  - id:", 1)[0]
    assert "severity: WARNING" in rule
    assert "detail=$DETAIL" in policy
    assert "str($EXCEPTION)" in policy
    assert "repr($EXCEPTION)" in policy
    assert "pattern-regex" in policy
    assert '"api/**"' in policy
    assert '"backend/api.py"' in policy
    assert '"backend/sidecars/**"' in policy


def test_blocking_semgrep_job_loads_the_canonical_policy() -> None:
    workflow = WORKFLOW_PATH.read_text(encoding="utf-8")

    assert "semgrep scan --config semgrep/ai-safety.yml --json" in workflow
    assert "semgrep scan --config semgrep/ai-safety.yml --severity ERROR --error" in workflow


def test_semgrep_fixture_covers_positive_and_negative_contracts() -> None:
    fixture = FIXTURE_PATH.read_text(encoding="utf-8")

    assert fixture.count(f"ruleid: {RULE_ID}") == 6
    assert fixture.count(f"ok: {RULE_ID}") == 4
    assert "detail=str(exception)" in fixture
    assert "detail=repr(exception)" in fixture
    assert 'return {"error": str(exception)}' in fixture
    assert 'return {"detail": str(exception)}' in fixture
    assert 'return JSONResponse({"message": str(exception)}' in fixture
    assert 'detail="internal_error"' in fixture
    assert '"type": type(exception).__name__' in fixture
    assert 'logger.exception("request failed"' in fixture


def test_policy_regression_does_not_add_a_scanner_workflow() -> None:
    assert not (ROOT / ".github" / "workflows" / "fastapi-policy-regression.yml").exists()

from pathlib import Path

import yaml


ROOT = Path(__file__).parents[1]
CORE = ROOT / "requirements.txt"
DASHBOARD = ROOT / "requirements-dashboard.txt"
DOC = ROOT / "docs" / "ai" / "STREAMLIT_DASHBOARD_DEPENDENCY_PROFILE.md"


def _requirement_lines(path: Path) -> set[str]:
    return {
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    }


def test_dashboard_is_opt_in_and_core_profile_stays_free_of_streamlit():
    core_lines = _requirement_lines(CORE)
    dashboard_lines = _requirement_lines(DASHBOARD)

    assert not any(line.lower().startswith("streamlit") for line in core_lines)
    assert "-r requirements.txt" in dashboard_lines
    assert "streamlit==1.69.0" in dashboard_lines


def test_dashboard_profile_is_explicitly_blocked_until_strict_audit_is_clean():
    documentation = DOC.read_text(encoding="utf-8")

    assert "blocked" in documentation.lower()
    assert "pip-audit" in documentation
    assert "13.1.0" in documentation
    assert "not" in documentation.lower() and "available" in documentation.lower()


def test_dependency_audit_covers_dashboard_profile_without_waiver():
    workflow = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
    audit_job = workflow["jobs"]["dependency-audit"]
    run_text = "\n".join(step.get("run", "") for step in audit_job["steps"])

    assert "requirements-dashboard.txt" in run_text
    assert run_text.count("pip-audit --local --strict") == 3
    assert 'exit "$audit_status"' in run_text
    assert "continue-on-error" not in audit_job

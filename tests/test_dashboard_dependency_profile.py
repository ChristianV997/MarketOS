from pathlib import Path

import yaml


ROOT = Path(__file__).parents[1]
CORE = ROOT / "requirements.txt"
DOC = ROOT / "docs" / "ai" / "OPERATOR_DASHBOARD.md"


def _requirement_lines(path: Path) -> set[str]:
    return {
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    }


def test_dashboard_runtime_stays_out_of_python_dependency_profiles():
    core_lines = _requirement_lines(CORE)

    assert not any(line.lower().startswith("streamlit") for line in core_lines)
    assert not any(line.lower().startswith("streamlit") for line in _requirement_lines(ROOT / "requirements-dev.txt"))


def test_dashboard_documentation_states_loopback_and_read_only_boundaries():
    documentation = DOC.read_text(encoding="utf-8")

    assert "127.0.0.1" in documentation
    assert "read-only" in documentation.lower()
    assert "session-token" in documentation.lower()


def test_dependency_audit_covers_shipped_python_profiles_without_waiver():
    workflow = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
    audit_job = workflow["jobs"]["dependency-audit"]
    run_text = "\n".join(step.get("run", "") for step in audit_job["steps"])

    assert "requirements-dashboard.txt" not in run_text
    assert run_text.count("pip-audit --local --strict") == 2
    assert not any(flag in run_text for flag in ("--ignore", "||", "set +e"))
    assert not any("continue-on-error" in step or "if" in step for step in audit_job["steps"])
    assert "continue-on-error" not in audit_job

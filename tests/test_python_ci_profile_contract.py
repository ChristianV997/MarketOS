from pathlib import Path

import yaml


REPO_ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_PATH = REPO_ROOT / ".github" / "workflows" / "ci.yml"
PROFILE_PATH = REPO_ROOT / "requirements-test.txt"
DEV_REQUIREMENTS_PATH = REPO_ROOT / "requirements-dev.txt"
PYTHON_VERSION_PATH = REPO_ROOT / ".python-version"


def _jobs():
    return yaml.safe_load(WORKFLOW_PATH.read_text(encoding="utf-8"))["jobs"]


def _step(job, name):
    return next(step for step in job["steps"] if step.get("name") == name)


def test_canonical_test_profile_includes_runtime_and_development_manifests():
    profile_lines = {
        line.strip()
        for line in PROFILE_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    }

    assert profile_lines == {"-r requirements.txt", "-r requirements-dev.txt"}


def test_test_profile_declares_the_pinned_mergify_pytest_plugin():
    dev_requirements = {
        line.strip()
        for line in DEV_REQUIREMENTS_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    }

    assert "pytest-mergify==2026.10.5" in dev_requirements


def test_ci_test_jobs_share_documented_python_version_and_cache_inputs():
    expected_cache_inputs = {
        "requirements-test.txt",
        "requirements.txt",
        "requirements-dev.txt",
    }
    jobs = _jobs()
    python_version = PYTHON_VERSION_PATH.read_text(encoding="utf-8").strip()

    assert python_version == "3.12"

    for job_name in ("test", "quality-advisory"):
        job = jobs[job_name]
        setup_python = next(step for step in job["steps"] if step.get("uses", "").startswith("actions/setup-python@"))
        install = _step(job, "Install dependencies")["run"]

        assert setup_python["with"]["python-version"] == python_version
        assert set(setup_python["with"]["cache-dependency-path"].splitlines()) == expected_cache_inputs
        assert install.splitlines() == [
            "python -m pip install --upgrade pip",
            "python -m pip install -r requirements-test.txt",
        ]


def test_ordinary_runtime_has_no_mergify_token_and_required_tests_remain_blocking():
    jobs = _jobs()
    required_test_job = jobs["test"]
    test_step = _step(required_test_job, "Run tests")
    advisory_test_step = _step(jobs["quality-advisory"], "pytest --cov (advisory)")

    required_envs = [required_test_job.get("env", {})] + [
        step.get("env", {}) for step in required_test_job["steps"]
    ]
    assert required_test_job["env"]["MERGIFY_TEST_SELECTION_ENABLE"] == "false"
    assert not any("MERGIFY_TOKEN" in env for env in required_envs)
    advisory_envs = [jobs["quality-advisory"].get("env", {})] + [
        step.get("env", {}) for step in jobs["quality-advisory"]["steps"]
    ]
    assert not any("MERGIFY_TOKEN" in env for env in advisory_envs)
    assert advisory_test_step["env"]["MERGIFY_TEST_SELECTION_ENABLE"] == "false"
    required_run = test_step["run"]
    assert "pytest tests/ -v -n auto" in required_run
    assert '--junitxml="$RUNNER_TEMP/marketos-pytest-junit.xml"' in required_run
    assert '-o junit_logging=no' in required_run
    assert "pytest_status=$?" in required_run
    assert "scripts/ai/ci_failure_diagnostics.py" in required_run
    assert 'exit "$pytest_status"' in required_run
    assert test_step.get("continue-on-error") is not True
    assert required_test_job.get("continue-on-error") is not True
    assert "|| true" not in test_step["run"]
    assert jobs["quality-advisory"].get("continue-on-error") is True
    assert "|| true" not in advisory_test_step["run"]
    assert "--cov-fail-under=65" in advisory_test_step["run"]


def test_runtime_safety_hold_reports_failure_and_preserves_original_runtime_steps():
    jobs = _jobs()
    test = jobs["test"]
    advisory = jobs["quality-advisory"]
    container = jobs["container-smoke"]
    hold_specs = (
        (test, "Block unisolated runtime tests", "artifacts/pytest-diagnostics/runtime-status.json",
         ("Run tests", "Enforce dry-run commerce-cycle p95 budget", "Smoke run (10 cycles)")),
        (advisory, "Report advisory coverage unavailable", "artifacts/coverage-status.json",
         ("pytest --cov (advisory)",)),
        (container, "Block unisolated container runtime", "artifacts/container-runtime-status.json",
         ("Start API container", next(step["name"] for step in container["steps"] if "/commerce/cycle" in step.get("run", "")), "Print container logs on failure", "Stop container")),
    )
    for job, name, status_path, held_steps in hold_specs:
        hold = _step(job, name)
        assert hold["if"] == "always()"
        assert "hermetic runtime unavailable" in hold["run"]
        assert '"status":"unavailable"' in hold["run"]
        assert status_path in hold["run"]
        assert "GITHUB_STEP_SUMMARY" in hold["run"]
        assert hold["run"].strip().endswith("exit 1")
        assert not hold.get("continue-on-error")
        assert "|| true" not in hold["run"]
        for held_name in held_steps:
            step = _step(job, held_name)
            assert step["if"] == "${{ false }}"
            assert job["steps"].index(hold) < job["steps"].index(step)
    assert not test.get("continue-on-error")
    assert not container.get("continue-on-error")
    # Security audits and static/container provenance checks precede the hold.
    assert test["steps"].index(_step(test, "Audit declared Python dependencies")) < test["steps"].index(_step(test, "Block unisolated runtime tests"))
    audit = _step(test, "Audit declared Python dependencies")
    assert audit["run"].count("pip-audit --local --strict") == 2
    assert not audit.get("if") and not audit.get("continue-on-error")
    assert container["steps"].index(_step(container, "Verify built-image provenance")) < container["steps"].index(_step(container, "Block unisolated container runtime"))
    assert advisory["steps"].index(_step(advisory, "ruff check (advisory)")) < advisory["steps"].index(_step(advisory, "Report advisory coverage unavailable"))
    assert _step(advisory, "Retain advisory coverage status")["with"]["path"] == "artifacts/coverage-status.json"
    assert _step(container, "Retain container runtime status")["with"]["path"] == "artifacts/container-runtime-status.json"

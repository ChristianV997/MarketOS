from pathlib import Path

import yaml


def test_dependabot_covers_python_docker_and_github_actions():
    policy = yaml.safe_load((Path(__file__).parents[1] / ".github" / "dependabot.yml").read_text(encoding="utf-8"))
    ecosystems = {entry["package-ecosystem"] for entry in policy["updates"]}
    assert ecosystems == {"pip", "docker", "github-actions"}


def test_ci_audits_installed_profiles_without_reresolving():
    workflow = yaml.safe_load((Path(__file__).parents[1] / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
    commands = "\n".join(step.get("run", "") for step in workflow["jobs"]["dependency-audit"]["steps"])
    assert commands.count("pip-audit --local --strict") == 2
    assert "requirements-dashboard.txt" not in commands
    assert "pip-audit -r requirements.txt" not in commands


def test_dependency_audit_blocks_in_its_own_job_without_stopping_tests():
    workflow = (Path(__file__).parents[1] / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    jobs = yaml.safe_load(workflow)["jobs"]
    audit, test = jobs["dependency-audit"], jobs["test"]

    assert "continue-on-error" not in audit
    assert not any("continue-on-error" in step for step in audit["steps"])
    assert "pip-audit" in "".join(step.get("run", "") for step in audit["steps"])
    assert "pip-audit" not in "".join(step.get("run", "") for step in test["steps"])
    assert "needs" not in test


def test_optional_oss_audit_is_isolated_strict_and_blocking():
    workflow = yaml.safe_load((Path(__file__).parents[1] / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
    jobs = workflow["jobs"]
    job = jobs["dependency-oss-audit"]
    commands = "\n".join(step.get("run", "") for step in job["steps"])

    assert "continue-on-error" not in job
    assert not any("continue-on-error" in step or "if" in step for step in job["steps"])
    assert "python -m pip install -r requirements-security.txt -r requirements-oss.txt" in commands
    assert "pip-audit --local --strict" in commands
    assert not any(flag in commands for flag in ("--ignore", "||", "set +e"))
    for other in ("dependency-audit", "test"):
        assert "requirements-oss.txt" not in "\n".join(step.get("run", "") for step in jobs[other]["steps"])


from pathlib import Path

import yaml


def test_dependabot_covers_python_docker_and_github_actions():
    policy = yaml.safe_load((Path(__file__).parents[1] / ".github" / "dependabot.yml").read_text(encoding="utf-8"))
    ecosystems = {entry["package-ecosystem"] for entry in policy["updates"]}
    assert ecosystems == {"pip", "docker", "github-actions"}


def test_ci_audits_installed_profiles_without_reresolving():
    workflow = (Path(__file__).parents[1] / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert workflow.count("pip-audit --local --strict") == 2
    assert "requirements-dashboard.txt" not in workflow
    assert "pip-audit -r requirements.txt" not in workflow


def test_dependency_audit_blocks_in_its_own_job_without_stopping_tests():
    workflow = (Path(__file__).parents[1] / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    jobs = yaml.safe_load(workflow)["jobs"]
    audit, test = jobs["dependency-audit"], jobs["test"]

    assert "continue-on-error" not in audit
    assert not any("continue-on-error" in step for step in audit["steps"])
    assert "pip-audit" in "".join(step.get("run", "") for step in audit["steps"])
    assert "pip-audit" not in "".join(step.get("run", "") for step in test["steps"])
    assert "needs" not in test


"""Static security contract for the separately resolved browser worker CI profile."""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]

def test_worker_security_workflow_audits_installed_profile_without_execution_or_waiver():
    name = ".github/workflows/browser-worker-security.yml"
    workflow = yaml.safe_load((ROOT / name).read_text(encoding="utf-8"))
    assert set(workflow["on"]) == {"pull_request", "push"}
    paths = {
        name, "Dockerfile.browser-use-worker", "requirements-browser-use-worker.txt",
        "requirements-security.txt", ".python-version", "backend/sidecars/**",
        "docker-compose.oss.example.yml",
    }
    for trigger in workflow["on"].values():
        assert trigger == {"branches": ["main"], "paths": trigger["paths"]}
        assert set(trigger["paths"]) == paths
    assert workflow["permissions"] == {"contents": "read"}
    assert set(workflow["jobs"]) == {"audit-worker"}
    job = workflow["jobs"]["audit-worker"]
    assert "if" not in job and "continue-on-error" not in job
    steps = job["steps"]
    assert len(steps) == 4
    assert steps[0] == {"uses": "actions/checkout@v7", "with": {"persist-credentials": False}}
    assert steps[1] == {"uses": "actions/setup-python@v7", "with": {"python-version": "3.12"}}
    assert all(set(step) == {"name", "shell", "run"} and step["shell"] == "bash"
               for step in steps[2:])
    resolve, audit = (step["run"] for step in steps[2:])
    assert resolve.startswith("set -euo pipefail\n") and audit.startswith("set -euo pipefail\n")
    assert "Dockerfile.browser-use-worker" in resolve
    assert 'test "${#pins[@]}" -eq 1' in resolve
    assert 'python -m venv "$RUNNER_TEMP/browser-worker"' in resolve
    assert resolve.count("-m pip install") == 1
    assert '-r requirements-browser-use-worker.txt "browser-use==${pins[0]}"' in resolve
    assert '"$worker_python" -m pip check' in resolve
    assert 'python -m venv "$RUNNER_TEMP/browser-worker-audit"' in audit
    assert "-r requirements-security.txt" in audit
    assert 'worker_python="$RUNNER_TEMP/browser-worker/bin/python"' in audit
    assert 'sysconfig.get_path("purelib")' in audit
    assert 'test -d "$worker_site"' in audit
    assert audit.rstrip().endswith('pip-audit" --strict --path "$worker_site"')
    assert not any(token in resolve + audit for token in (
        "--ignore-vuln", "|| true", "set +e", "requirements.txt",
        "docker build", "browser_use", "playwright", "secrets.",
    ))

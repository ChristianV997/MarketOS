"""Exercise collection safety using synthetic tests only, never live adapters."""
from pathlib import Path
import ast
import os
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def _synthetic_suite(tmp_path):
    shutil.copy(ROOT / "conftest.py", tmp_path / "conftest.py")
    shutil.copy(ROOT / "pytest.ini", tmp_path / "pytest.ini")
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_real_api_integration.py").write_text(
        "from pathlib import Path\n"
        "import pytest\n"
        "Path(__file__).with_suffix('.imported').touch()\n"
        "pytestmark = pytest.mark.marketos_live_integration\n"
        "def test_canary():\n"
        "    raise AssertionError('synthetic live canary must never execute')\n",
        encoding="utf-8",
    )
    (tests / "test_offline.py").write_text(
        "def test_offline():\n    assert True\n", encoding="utf-8"
    )


def _run(tmp_path, *args, inherited_opt_in=False):
    # Construct the environment from scratch; no real credentials or proxies.
    env = {
        "PATH": str(Path(sys.executable).parent) + os.pathsep + os.defpath,
        "HOME": str(tmp_path),
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        "META_ACCESS_TOKEN": "synthetic-token",
        "META_AD_ACCOUNT_ID": "synthetic-id",
        "META_DRY_RUN": "false",
        "TIKTOK_ACCESS_TOKEN": "synthetic-token",
        "TIKTOK_ADVERTISER_ID": "synthetic-id",
        "TIKTOK_DRY_RUN": "false",
        "SHOPIFY_ACCESS_TOKEN": "synthetic-token",
        "SHOPIFY_STORE_URL": "https://synthetic.invalid",
        "SHOPIFY_DRY_RUN": "false",
    }
    if inherited_opt_in:
        env["PYTEST_ADDOPTS"] = "--marketos-live-integration"
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", *args],
        cwd=tmp_path, env=env, capture_output=True, text=True, timeout=30,
    )


def test_credential_poisoned_default_suite_skips_live_canary(tmp_path):
    _synthetic_suite(tmp_path)
    result = _run(tmp_path)
    assert result.returncode == 0, result.stderr
    assert "1 passed, 1 skipped" in result.stdout
    assert not (tmp_path / "tests/test_real_api_integration.imported").exists()


def test_direct_file_without_opt_in_never_imports(tmp_path):
    _synthetic_suite(tmp_path)
    result = _run(tmp_path, "tests/test_real_api_integration.py")
    assert result.returncode == 5  # only a reported collection skip, not a false pass
    assert "1 skipped" in result.stdout
    assert not (tmp_path / "tests/test_real_api_integration.imported").exists()


def test_xdist_workers_cannot_import_default_live_module(tmp_path):
    _synthetic_suite(tmp_path)
    result = _run(tmp_path, "-p", "xdist.plugin", "-n", "2")
    assert result.returncode == 0, result.stderr
    assert "1 passed" in result.stdout and "skipped" in result.stdout
    assert not (tmp_path / "tests/test_real_api_integration.imported").exists()


def test_inherited_flag_cannot_opt_in(tmp_path):
    _synthetic_suite(tmp_path)
    result = _run(tmp_path, "tests/test_real_api_integration.py", inherited_opt_in=True)
    assert result.returncode == 4
    assert "isolated live test file only" in result.stderr
    assert not (tmp_path / "tests/test_real_api_integration.imported").exists()


def test_direct_flag_cannot_mix_live_and_ordinary_tests(tmp_path):
    _synthetic_suite(tmp_path)
    result = _run(tmp_path, "--marketos-live-integration", "tests/test_real_api_integration.py", "tests/test_offline.py")
    assert result.returncode == 4
    assert "isolated live test file only" in result.stderr
    assert not (tmp_path / "tests/test_real_api_integration.imported").exists()


def test_explicit_isolated_manual_collection_is_available_without_execution(tmp_path):
    _synthetic_suite(tmp_path)
    result = _run(tmp_path, "--marketos-live-integration", "--collect-only", "tests/test_real_api_integration.py")
    assert result.returncode == 0, result.stderr
    assert "test_canary" in result.stdout
    assert (tmp_path / "tests/test_real_api_integration.imported").exists()


def test_actual_live_module_is_marked_without_importing_it():
    source = ast.parse((ROOT / "tests/test_real_api_integration.py").read_text(encoding="utf-8"))
    assignments = [node for node in source.body if isinstance(node, ast.Assign)]
    assert any(
        any(isinstance(target, ast.Name) and target.id == "pytestmark" for target in node.targets)
        and ast.unparse(node.value) == "pytest.mark.marketos_live_integration"
        for node in assignments
    )

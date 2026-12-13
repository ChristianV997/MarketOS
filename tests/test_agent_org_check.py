"""Tests for the development agent organization checker (scripts/ai/agent_org_check.py)."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "ai" / "agent_org_check.py"
MANIFEST = REPO / "docs" / "ai" / "agent_org" / "org_manifest.json"


def _load_checker():
    spec = importlib.util.spec_from_file_location("agent_org_check", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules["agent_org_check"] = module
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


checker = _load_checker()


def _write(root: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def _toy_repo(tmp_path: Path) -> Path:
    _write(tmp_path, {
        "backend/alpha/__init__.py": "",
        "backend/beta/__init__.py": "",
        "core/x.py": "",
        "README.md": "",
        "docs/ai/CANONICAL_PATHS.md": "| `backend/alpha/__init__.py` | ok |\n",
        "tests/t.py": "",
    })
    return tmp_path


def _mgr(mid: str, claims: list[str], reviewer: str = "beta") -> dict[str, Any]:
    return {
        "id": mid,
        "name": mid,
        "mission": "toy mission",
        "reviewer": reviewer,
        "claims": claims,
        "gates": [{"name": "g", "paths": ["tests/t.py"]}],
    }


def _manifest(managers: list[dict[str, Any]], **extra: Any) -> dict[str, Any]:
    base: dict[str, Any] = {"managers": managers, "excluded": {}, "canonical_owners": {}, "forbidden_patterns": []}
    base.update(extra)
    return base


def _full_claims() -> list[dict[str, Any]]:
    # Every toy unit owned exactly once, so only the deliberately broken rule fires.
    return [
        _mgr("alpha", ["backend/alpha", "core/x.py"], reviewer="beta"),
        _mgr("beta", ["backend/beta", "README.md", "docs", "tests"], reviewer="alpha"),
    ]


def test_real_manifest_has_no_structural_errors():
    report = checker.check_manifest(checker.load_manifest(MANIFEST), REPO)
    assert report["errors"] == []
    assert report["ok"] is True


def test_real_canonical_docs_have_no_path_drift():
    report = checker.check_manifest(checker.load_manifest(MANIFEST), REPO)
    assert report["canonical_path_drift"] == []


def test_list_units_skips_ignored_names(tmp_path):
    root = _toy_repo(tmp_path)
    (root / "__pycache__").mkdir()
    (root / "backend" / "__pycache__").mkdir()
    units = checker.list_units(root)
    assert "backend/alpha" in units and "backend/beta" in units
    assert "__pycache__" not in units and "backend/__pycache__" not in units


def test_clean_toy_organization_passes(tmp_path):
    root = _toy_repo(tmp_path)
    report = checker.check_manifest(_manifest(_full_claims()), root)
    assert report["errors"] == []


def test_overlapping_claims_are_detected(tmp_path):
    root = _toy_repo(tmp_path)
    managers = [
        _mgr("alpha", ["backend/alpha", "core/x.py"], reviewer="beta"),
        _mgr("beta", ["backend/*", "README.md", "docs", "tests"], reviewer="alpha"),
    ]
    report = checker.check_manifest(_manifest(managers), root)
    assert any("'backend/alpha' is claimed by both 'alpha' and 'beta'" in e for e in report["errors"])


def test_unowned_unit_without_exclusion_is_reported(tmp_path):
    root = _toy_repo(tmp_path)
    managers = [_mgr("alpha", ["backend/alpha"], reviewer="beta"), _mgr("beta", ["backend/beta"], reviewer="alpha")]
    report = checker.check_manifest(_manifest(managers), root)
    assert "unowned unit 'core/x.py': claim it under a manager or exclude it with a reason" in report["errors"]


def test_exclusion_with_reason_covers_a_unit(tmp_path):
    root = _toy_repo(tmp_path)
    managers = [_mgr("alpha", ["backend/alpha"], reviewer="beta"), _mgr("beta", ["backend/beta"], reviewer="alpha")]
    report = checker.check_manifest(
        _manifest(managers, excluded={"core/x.py": "legacy", "README.md": "generated", "docs": "reviewed", "tests": "x"}),
        root,
    )
    assert report["errors"] == []


def test_self_review_is_detected(tmp_path):
    root = _toy_repo(tmp_path)
    managers = [_mgr("alpha", ["backend/alpha", "core/x.py"], reviewer="alpha"),
                _mgr("beta", ["backend/beta", "README.md", "docs", "tests"], reviewer="alpha")]
    report = checker.check_manifest(_manifest(managers), root)
    assert "alpha: reviews itself" in report["errors"]


def test_missing_gate_path_is_detected(tmp_path):
    root = _toy_repo(tmp_path)
    managers = _full_claims()
    managers[0]["gates"] = [{"name": "broken", "paths": ["tests/does_not_exist.py"]}]
    report = checker.check_manifest(_manifest(managers), root)
    assert any("gate 'broken' path 'tests/does_not_exist.py' does not exist" in e for e in report["errors"])


def test_canonical_owner_in_wrong_unit_is_detected(tmp_path):
    root = _toy_repo(tmp_path)
    report = checker.check_manifest(
        _manifest(_full_claims(), canonical_owners={"backend/alpha/__init__.py": "beta"}), root
    )
    assert any("sits in a unit owned by 'alpha', not 'beta'" in e for e in report["errors"])


def test_glob_claim_expands_to_matching_units(tmp_path):
    root = _toy_repo(tmp_path)
    managers = [_mgr("alpha", ["backend/*"], reviewer="beta"),
                _mgr("beta", ["core/x.py", "README.md", "docs", "tests"], reviewer="alpha")]
    report = checker.check_manifest(_manifest(managers), root)
    assert report["errors"] == []
    assert {"id": "alpha", "units": 2} in report["managers"]


def test_path_drift_reports_missing_canonical_path(tmp_path):
    root = _toy_repo(tmp_path)
    (root / "docs" / "ai" / "CANONICAL_PATHS.md").write_text("| `backend/missing/` | gone |\n", encoding="utf-8")
    drift = checker.canonical_path_drift(root)
    assert drift == [{"doc": "docs/ai/CANONICAL_PATHS.md", "line": 1, "path": "backend/missing/"}]


def test_verify_accepts_quote_on_cited_line(tmp_path):
    root = _toy_repo(tmp_path)
    (root / "core" / "money.py").write_text("a = 1\nprice = 2\ntotal = price - 1\n", encoding="utf-8")
    report = checker.verify_findings(
        [{"id": "F1", "file": "core/money.py", "line": 3, "quote": "total = price - 1"}], root
    )
    assert report["verified"] == 1 and report["rejected"] == 0


def test_verify_rejects_wrong_line_missing_quote_and_traversal(tmp_path):
    root = _toy_repo(tmp_path / "repo")
    (root / "core" / "money.py").write_text("a = 1\nprice = 2\ntotal = price - 1\n", encoding="utf-8")
    (tmp_path / "outside.py").write_text("secret = 1\n", encoding="utf-8")
    report = checker.verify_findings(
        [
            {"id": "far", "file": "core/money.py", "line": 40, "quote": "total = price - 1"},
            {"id": "noquote", "file": "core/money.py", "line": 3, "quote": ""},
            {"id": "escape", "file": "../outside.py", "line": 1, "quote": "secret = 1"},
            {"id": "missing", "file": "core/nope.py", "line": 1, "quote": "x"},
        ],
        root,
    )
    statuses = {r["id"]: r["status"] for r in report["results"]}
    assert statuses == {"far": "rejected", "noquote": "rejected", "escape": "rejected", "missing": "rejected"}


def test_scan_flags_duplicate_authority_outside_allowed_units(tmp_path):
    root = _toy_repo(tmp_path)
    _write(root, {
        "backend/alpha/kernel.py": "def calculate_margin(price):\n    return price\n",
        "backend/beta/calc.py": "def calculate_margin(price):\n    return price * 0.5\n",
    })
    pattern = {
        "id": "second-money-calculator",
        "regex": r"def\s+calculate_margin\s*\(",
        "paths": ["backend"],
        "extensions": [".py"],
        "allowed_units": ["backend/alpha"],
    }
    hits = checker.scan_patterns(_manifest(_full_claims(), forbidden_patterns=[pattern]), root)
    candidates = [h for h in hits if h["status"] == "candidate"]
    assert [(h["file"], h["line"]) for h in candidates] == [("backend/beta/calc.py", 1)]


def test_packet_names_gates_units_and_rules(tmp_path):
    root = _toy_repo(tmp_path)
    packet = checker.build_packet(_manifest(_full_claims()), root, "alpha")
    assert "## Owned units" in packet
    assert "`backend/alpha`" in packet
    assert "python -m pytest -q tests/t.py" in packet
    assert "Edit only inside your claimed units" in packet


def _scan_pattern(allowed: list[str]) -> dict[str, Any]:
    return {
        "id": "second-money-calculator",
        "regex": r"def\s+calculate_margin\s*\(",
        "paths": ["backend"],
        "extensions": [".py"],
        "allowed_units": allowed,
    }


def test_scan_marks_allowed_and_tracked_hits(tmp_path):
    root = _toy_repo(tmp_path)
    _write(root, {
        "backend/alpha/kernel.py": "def calculate_margin(price):\n    return price\n",
        "backend/beta/calc.py": "def calculate_margin(price):\n    return price * 0.5\n",
    })
    tracked = [{
        "id": "T-1", "owner": "alpha", "status": "open", "severity": "high",
        "file": "backend/beta/calc.py", "pattern": "second-money-calculator",
        "text": "def calculate_margin(price):", "summary": "toy duplicate",
    }]
    manifest = _manifest(_full_claims(), forbidden_patterns=[_scan_pattern(["backend/alpha"])], tracked_findings=tracked)
    hits = checker.scan_patterns(manifest, root)
    assert sorted((h["file"], h["status"]) for h in hits) == [
        ("backend/alpha/kernel.py", "allowed"),
        ("backend/beta/calc.py", "tracked:T-1"),
    ]


def test_tracked_text_that_no_longer_matches_is_a_warning(tmp_path):
    root = _toy_repo(tmp_path)
    _write(root, {"backend/beta/calc.py": "def calculate_margin(price):\n    return price\n"})
    tracked = [{
        "id": "T-2", "owner": "alpha", "status": "open", "severity": "low",
        "file": "backend/beta/calc.py", "text": "def calculate_margin_old(price):", "summary": "toy",
    }]
    errors, warnings = checker.check_tracked_findings(_manifest(_full_claims(), tracked_findings=tracked), root)
    assert errors == []
    assert warnings == ["tracked finding 'T-2' no longer matches backend/beta/calc.py: update or close it"]


def test_closed_finding_whose_text_remains_is_a_warning(tmp_path):
    root = _toy_repo(tmp_path)
    _write(root, {"backend/beta/calc.py": "def calculate_margin(price):\n    return price\n"})
    tracked = [{
        "id": "T-3", "owner": "alpha", "status": "closed", "severity": "low",
        "file": "backend/beta/calc.py", "text": "def calculate_margin(price):", "summary": "toy",
    }]
    errors, warnings = checker.check_tracked_findings(_manifest(_full_claims(), tracked_findings=tracked), root)
    assert errors == []
    assert warnings == ["tracked finding 'T-3' is closed but its text is still in backend/beta/calc.py"]


def test_tracked_finding_with_bad_fields_is_an_error(tmp_path):
    root = _toy_repo(tmp_path)
    tracked = [
        {"id": "T-4", "owner": "nobody", "status": "maybe", "severity": "low", "file": "core/x.py", "summary": "toy"},
        {"id": "T-5", "owner": "alpha", "status": "open", "severity": "low", "file": "core/missing.py", "summary": "toy"},
        {"id": "T-5", "owner": "alpha", "status": "open", "severity": "low", "file": "core/x.py", "summary": "toy"},
        {"id": "T-6", "owner": "alpha", "status": "open", "severity": "low", "file": "core/x.py",
         "pattern": "no-such-pattern", "summary": "toy"},
    ]
    errors, _ = checker.check_tracked_findings(_manifest(_full_claims(), tracked_findings=tracked), root)
    assert "tracked finding 'T-4' has unknown owner 'nobody'" in errors
    assert "tracked finding 'T-4' has invalid status 'maybe'" in errors
    assert "tracked finding 'T-5' names a missing file 'core/missing.py'" in errors
    assert "tracked finding 'T-5' is listed twice" in errors
    assert "tracked finding 'T-6' names unknown pattern 'no-such-pattern'" in errors


def test_packet_lists_only_open_findings_owned_by_the_manager(tmp_path):
    root = _toy_repo(tmp_path)
    tracked = [
        {"id": "T-7", "owner": "alpha", "status": "open", "severity": "high", "file": "core/x.py", "summary": "alpha open finding"},
        {"id": "T-8", "owner": "beta", "status": "open", "severity": "low", "file": "core/x.py", "summary": "beta open finding"},
        {"id": "T-9", "owner": "alpha", "status": "accepted", "severity": "low", "file": "core/x.py", "summary": "alpha accepted finding"},
    ]
    packet = checker.build_packet(_manifest(_full_claims(), tracked_findings=tracked), root, "alpha")
    assert "## Open findings you own (1)" in packet
    assert "- T-7 (high) `core/x.py`: alpha open finding" in packet
    assert "beta open finding" not in packet
    assert "alpha accepted finding" not in packet


def test_count_label_pluralizes_files():
    assert checker._count_label(0) == "0 files"
    assert checker._count_label(1) == "1 file"
    assert checker._count_label(2) == "2 files"


def test_scan_cli_exits_nonzero_only_for_untracked_candidates(tmp_path, capsys):
    root = _toy_repo(tmp_path)
    _write(root, {"backend/beta/calc.py": "def calculate_margin(price):\n    return price\n"})
    manifest = _manifest(_full_claims(), forbidden_patterns=[_scan_pattern(["backend/alpha"])])
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    args = ["--manifest", str(manifest_path), "--root", str(root), "scan", "--fail-on-candidates"]
    assert checker.main(args) == 1
    manifest["tracked_findings"] = [{
        "id": "T-10", "owner": "alpha", "status": "open", "severity": "high",
        "file": "backend/beta/calc.py", "pattern": "second-money-calculator",
        "text": "def calculate_margin(price):", "summary": "toy",
    }]
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    assert checker.main(args) == 0
    capsys.readouterr()


def test_real_repo_has_no_untracked_forbidden_pattern_hits():
    hits = checker.scan_patterns(checker.load_manifest(MANIFEST), REPO)
    assert [h for h in hits if h["status"] == "candidate"] == []


def test_real_tracked_findings_match_source_text():
    errors, warnings = checker.check_tracked_findings(checker.load_manifest(MANIFEST), REPO)
    assert errors == []
    assert warnings == []

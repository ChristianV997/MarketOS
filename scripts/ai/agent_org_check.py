#!/usr/bin/env python3
"""Deterministic supervisor checks for the MarketOS development agent organization.

Reads docs/ai/agent_org/org_manifest.json. Standard library only. Read-only:
this tool never edits repository files.

Subcommands:
  check    Validate ownership coverage, overlaps, reviewer graph, gate paths,
           canonical owners, and canonical-path documentation drift.
  scan     Find forbidden-pattern hits (duplicate authority) and classify each as
           allowed (inside allowed_units), tracked (a known finding in the manifest
           backlog, with an owner) or candidate (new, needs a disposition).
  packet   Print a bounded work packet for one manager.
  verify   Check worker findings mechanically: file exists, line in range, and the
           quoted evidence appears within 3 lines of the cited line.
  chart    Print the ownership table as markdown.

Exit codes: 0 ok, 1 validation failure, 2 usage error.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
MANIFEST_PATH = REPO_ROOT / "docs" / "ai" / "agent_org" / "org_manifest.json"

# Packages whose immediate children are the ownership units. Everything else at
# the repository root is a unit by itself.
SPLIT_ROOTS = ("backend", "core", "evaluation", "services")
IGNORED_NAMES = frozenset({
    ".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache",
    ".venv", "venv", "node_modules", "htmlcov", "dist", "build", ".coverage",
    ".DS_Store",
})
GLOB_CHARS = frozenset("*?[")
CANONICAL_DOCS = ("docs/ai/CANONICAL_PATHS.md", "docs/ai/CANONICAL_ARCHITECTURE.md")
PATH_SUFFIXES = (".py", ".md", ".yml", ".yaml", ".json", ".ts", ".tsx", ".sh", ".toml")
WINDOW_LINES = 3


def load_manifest(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def list_units(root: Path) -> list[str]:
    """Return every ownership unit as a repository-relative path."""
    units: list[str] = []
    for child in sorted(root.iterdir()):
        if child.name in IGNORED_NAMES:
            continue
        if child.is_dir() and child.name in SPLIT_ROOTS:
            for grandchild in sorted(child.iterdir()):
                if grandchild.name in IGNORED_NAMES:
                    continue
                units.append(f"{child.name}/{grandchild.name}")
        else:
            units.append(child.name)
    return units


def unit_of(rel: str) -> str:
    """Map a repository-relative file path to the unit that contains it."""
    parts = rel.split("/")
    if len(parts) >= 2 and parts[0] in SPLIT_ROOTS:
        return "/".join(parts[:2])
    return parts[0]


def expand_claim(claim: str, units: list[str]) -> list[str]:
    if GLOB_CHARS & set(claim):
        return [unit for unit in units if fnmatch.fnmatchcase(unit, claim)]
    return [claim] if claim in units else []


def _is_ignored(rel: Path) -> bool:
    return any(part in IGNORED_NAMES for part in rel.parts)


def count_files(root: Path, unit: str) -> int:
    target = root / unit
    if target.is_file():
        return 1
    if not target.is_dir():
        return 0
    return sum(1 for f in target.rglob("*") if f.is_file() and not _is_ignored(f.relative_to(root)))


TRACKED_STATUSES = frozenset({"open", "accepted", "closed"})


def _tracked_text_present(finding: dict[str, Any], root: Path) -> bool:
    wanted = _norm(finding["text"])
    text = (root / finding["file"]).read_text(encoding="utf-8", errors="replace")
    return any(_norm(line) == wanted for line in text.splitlines())


def check_tracked_findings(manifest: dict[str, Any], root: Path) -> tuple[list[str], list[str]]:
    """Validate the backlog of known findings. Returns (errors, warnings)."""
    errors: list[str] = []
    warnings: list[str] = []
    managers = {m["id"] for m in manifest.get("managers", [])}
    patterns = {p["id"] for p in manifest.get("forbidden_patterns", [])}
    seen: set[str] = set()
    for finding in manifest.get("tracked_findings", []):
        fid = finding.get("id", "?")
        if fid in seen:
            errors.append(f"tracked finding '{fid}' is listed twice")
        seen.add(fid)
        if finding.get("status") not in TRACKED_STATUSES:
            errors.append(f"tracked finding '{fid}' has invalid status '{finding.get('status')}'")
        if finding.get("owner") not in managers:
            errors.append(f"tracked finding '{fid}' has unknown owner '{finding.get('owner')}'")
        if not finding.get("file") or not (root / finding["file"]).is_file():
            errors.append(f"tracked finding '{fid}' names a missing file '{finding.get('file')}'")
            continue
        if finding.get("pattern") and finding["pattern"] not in patterns:
            errors.append(f"tracked finding '{fid}' names unknown pattern '{finding['pattern']}'")
        if finding.get("text"):
            present = _tracked_text_present(finding, root)
            if finding.get("status") == "closed" and present:
                warnings.append(f"tracked finding '{fid}' is closed but its text is still in {finding['file']}")
            if finding.get("status") != "closed" and not present:
                warnings.append(f"tracked finding '{fid}' no longer matches {finding['file']}: update or close it")
    return errors, warnings


def check_manifest(manifest: dict[str, Any], root: Path) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    units = list_units(root)
    unit_set = set(units)
    managers: list[dict[str, Any]] = manifest.get("managers", [])
    by_id = {m["id"]: m for m in managers}

    if len(by_id) != len(managers):
        errors.append("duplicate manager id")

    owner: dict[str, str] = {}
    for manager in managers:
        mid = manager["id"]
        if not manager.get("claims"):
            errors.append(f"{mid}: manager claims no units")
        for claim in manager.get("claims", []):
            matched = expand_claim(claim, units)
            if not matched:
                errors.append(f"{mid}: claim '{claim}' matches no unit")
            for unit in matched:
                if unit in owner and owner[unit] != mid:
                    errors.append(f"unit '{unit}' is claimed by both '{owner[unit]}' and '{mid}'")
                owner.setdefault(unit, mid)

    excluded: dict[str, str] = manifest.get("excluded", {})
    for unit, reason in excluded.items():
        if unit not in unit_set:
            errors.append(f"excluded unit '{unit}' does not exist")
        elif unit in owner:
            errors.append(f"unit '{unit}' is both excluded and claimed by '{owner[unit]}'")
        elif not reason.strip():
            errors.append(f"excluded unit '{unit}' has no reason")

    for unit in units:
        if unit not in owner and unit not in excluded:
            errors.append(f"unowned unit '{unit}': claim it under a manager or exclude it with a reason")

    for manager in managers:
        mid = manager["id"]
        reviewer = manager.get("reviewer")
        if not reviewer:
            errors.append(f"{mid}: no reviewer")
        elif reviewer == mid:
            errors.append(f"{mid}: reviews itself")
        elif reviewer not in by_id:
            errors.append(f"{mid}: reviewer '{reviewer}' is not a manager")
        gates = manager.get("gates", [])
        if not gates:
            errors.append(f"{mid}: no gates")
        for gate in gates:
            for path in gate.get("paths", []):
                if not (root / path).exists():
                    errors.append(f"{mid}: gate '{gate.get('name')}' path '{path}' does not exist")

    for rel, mid in manifest.get("canonical_owners", {}).items():
        if not (root / rel).exists():
            errors.append(f"canonical file '{rel}' does not exist")
            continue
        if mid not in by_id:
            errors.append(f"canonical file '{rel}' names unknown manager '{mid}'")
            continue
        actual = owner.get(unit_of(rel))
        if actual != mid:
            errors.append(f"canonical file '{rel}' sits in a unit owned by '{actual}', not '{mid}'")

    tracked_errors, tracked_warnings = check_tracked_findings(manifest, root)
    errors.extend(tracked_errors)
    warnings.extend(tracked_warnings)
    drift = canonical_path_drift(root)
    return {
        "ok": not errors,
        "errors": errors,
        "warnings": warnings,
        "units": len(units),
        "claimed_units": len(owner),
        "excluded_units": len(excluded),
        "managers": [
            {"id": m["id"], "units": sum(1 for u, o in owner.items() if o == m["id"])}
            for m in managers
        ],
        "canonical_path_drift": drift,
    }


def _looks_like_repo_path(token: str) -> bool:
    if "://" in token or token.startswith("-"):
        return False
    token = token.split("::")[0]
    return "/" in token or token.endswith(PATH_SUFFIXES)


def canonical_path_drift(root: Path) -> list[dict[str, Any]]:
    """Report backticked repository paths in the canonical docs that do not exist."""
    token_re = re.compile(r"`([^`\s]+)`")
    drift: list[dict[str, Any]] = []
    for doc in CANONICAL_DOCS:
        path = root / doc
        if not path.exists():
            continue
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            for token in token_re.findall(line):
                if not _looks_like_repo_path(token):
                    continue
                target = token.split("::")[0].rstrip("/")
                if GLOB_CHARS & set(target):
                    found = any(True for _ in root.glob(target))
                else:
                    found = (root / target).exists()
                if not found:
                    drift.append({"doc": doc, "line": lineno, "path": token})
    return drift


def _tracked_id_for(tracked: list[dict[str, Any]], pattern_id: str, rel: str, line_text: str) -> str | None:
    wanted = _norm(line_text)
    for finding in tracked:
        if finding.get("status") == "closed" or not finding.get("text"):
            continue
        if finding.get("pattern") == pattern_id and finding.get("file") == rel and _norm(finding["text"]) == wanted:
            return finding["id"]
    return None


def scan_patterns(manifest: dict[str, Any], root: Path) -> list[dict[str, Any]]:
    hits: list[dict[str, Any]] = []
    tracked: list[dict[str, Any]] = manifest.get("tracked_findings", [])
    for pattern in manifest.get("forbidden_patterns", []):
        regex = re.compile(pattern["regex"], re.MULTILINE)
        extensions = tuple(pattern.get("extensions", [".py"]))
        allowed = set(pattern.get("allowed_units", []))
        for base in pattern["paths"]:
            start = root / base
            if not start.exists():
                continue
            for file in sorted(start.rglob("*")):
                if not file.is_file() or file.suffix not in extensions:
                    continue
                rel_path = file.relative_to(root)
                if _is_ignored(rel_path):
                    continue
                try:
                    text = file.read_text(encoding="utf-8")
                except (UnicodeDecodeError, OSError):
                    continue
                lines = text.splitlines()
                for match in regex.finditer(text):
                    line_no = text.count("\n", 0, match.start()) + 1
                    rel = rel_path.as_posix()
                    unit = unit_of(rel)
                    line_text = lines[line_no - 1].strip()[:200]
                    if unit in allowed:
                        status = "allowed"
                    else:
                        tracked_id = _tracked_id_for(tracked, pattern["id"], rel, line_text)
                        status = f"tracked:{tracked_id}" if tracked_id else "candidate"
                    hits.append({
                        "pattern": pattern["id"],
                        "file": rel,
                        "line": line_no,
                        "unit": unit,
                        "status": status,
                        "text": line_text,
                    })
    return hits


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def verify_findings(findings: list[dict[str, Any]], root: Path) -> dict[str, Any]:
    results: list[dict[str, Any]] = []
    root_resolved = root.resolve()
    for finding in findings:
        fid = finding.get("id", "?")
        rel = finding.get("file", "")
        line = finding.get("line")
        quote = finding.get("quote", "")
        status, reason = "verified", ""
        target = (root / rel) if rel else None
        if not rel or target is None or not target.resolve().is_relative_to(root_resolved) or not target.is_file():
            status, reason = "rejected", "file not found inside repository"
        elif not isinstance(line, int) or isinstance(line, bool) or line < 1:
            status, reason = "rejected", "line must be a positive integer"
        elif not isinstance(quote, str) or not quote.strip():
            status, reason = "rejected", "no quoted evidence"
        else:
            lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
            if line > len(lines):
                status, reason = "rejected", f"line beyond end of file ({len(lines)} lines)"
            else:
                window = " ".join(lines[max(0, line - 1 - WINDOW_LINES): line + WINDOW_LINES])
                if _norm(quote) not in _norm(window):
                    status, reason = "rejected", f"quote not found within {WINDOW_LINES} lines of cited line"
        results.append({"id": fid, "file": rel, "line": line, "status": status, "reason": reason})
    rejected = sum(1 for r in results if r["status"] == "rejected")
    return {"total": len(results), "verified": len(results) - rejected, "rejected": rejected, "results": results}


RULE_TEXT = [
    "Edit only inside your claimed units in this session. Pilots are read-only.",
    "Work one file or symbol at a time. Read definitions with grep before opening whole files; stop and summarize before reading more than 20 symbols.",
    "Report only defects or contract violations you can quote. Each finding needs file, line and quote copied exactly from that line.",
    "Do not propose changes outside your units. Record them as cross-unit findings for the owning manager.",
    "Do not enable live actions, change approval metadata, or edit LIVE_ACTION_TYPES.",
]

FINDING_SCHEMA = (
    '{"findings": [{"id": "F1", "severity": "high|medium|low", "file": "relative/path.py", '
    '"line": 123, "quote": "exact text of that line", "claim": "what is wrong and why it matters"}], '
    '"not_checked": ["anything you could not verify"]}'
)


def _count_label(n: int) -> str:
    return f"{n} file{'s' if n != 1 else ''}"


def build_packet(manifest: dict[str, Any], root: Path, manager_id: str) -> str:
    managers = {m["id"]: m for m in manifest["managers"]}
    if manager_id not in managers:
        raise KeyError(manager_id)
    manager = managers[manager_id]
    units = list_units(root)
    claimed = sorted({u for c in manager["claims"] for u in expand_claim(c, units)})
    canonical = sorted(p for p, o in manifest.get("canonical_owners", {}).items() if o == manager_id)
    lines = [
        f"# Work packet: {manager['name']} (`{manager_id}`)",
        "",
        f"Mission: {manager['mission']}",
        f"Supervisor (reviewer): `{manager['reviewer']}`",
        "",
        f"## Owned units ({len(claimed)})",
    ]
    lines += [f"- `{u}` ({_count_label(count_files(root, u))})" for u in claimed]
    lines += ["", "## Canonical files in scope"]
    lines += [f"- `{p}`" for p in canonical] or ["- none"]
    lines += ["", "## Gates (must pass before merge)"]
    for gate in manager["gates"]:
        lines.append(f"- {gate['name']}: `python -m pytest -q {' '.join(gate['paths'])}`")
    applicable = [
        p for p in manifest.get("forbidden_patterns", [])
        if not set(p.get("allowed_units", [])) & set(claimed)
    ]
    lines += ["", "## Forbidden-pattern checks that apply to this scope"]
    lines += [f"- `{p['id']}`: {p['rationale']}" for p in applicable] or ["- none"]
    open_items = [
        f for f in manifest.get("tracked_findings", [])
        if f.get("owner") == manager_id and f.get("status") == "open"
    ]
    lines += ["", f"## Open findings you own ({len(open_items)})"]
    lines += [f"- {f['id']} ({f['severity']}) `{f['file']}`: {f['summary']}" for f in open_items] or ["- none"]
    lines += ["", "## Rules"]
    lines += [f"{i}. {rule}" for i, rule in enumerate(RULE_TEXT, start=1)]
    lines += ["", "## Finding format (JSON, nothing else)", "", FINDING_SCHEMA]
    return "\n".join(lines) + "\n"


def chart_markdown(manifest: dict[str, Any], root: Path) -> str:
    rows = [
        "| Manager | Mission | Units | Files | Reviewed by | Gates |",
        "|---|---|---:|---:|---|---:|",
    ]
    units = list_units(root)
    for manager in manifest["managers"]:
        claimed = sorted({u for c in manager["claims"] for u in expand_claim(c, units)})
        files = sum(count_files(root, u) for u in claimed)
        rows.append(
            f"| {manager['name']} (`{manager['id']}`) | {manager['mission']} | {len(claimed)} | "
            f"{files} | `{manager['reviewer']}` | {len(manager['gates'])} |"
        )
    return "\n".join(rows) + "\n"


def _print(data: Any) -> None:
    sys.stdout.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--manifest", type=Path, default=MANIFEST_PATH)
    parser.add_argument("--root", type=Path, default=REPO_ROOT)
    sub = parser.add_subparsers(dest="command", required=True)
    p_check = sub.add_parser("check", help="validate the organization")
    p_check.add_argument("--strict", action="store_true", help="also fail on canonical-path documentation drift")
    p_scan = sub.add_parser("scan", help="report forbidden-pattern hits")
    p_scan.add_argument("--fail-on-candidates", action="store_true", help="exit 1 if any hit is outside its allowed units")
    p_packet = sub.add_parser("packet", help="print a work packet for one manager")
    p_packet.add_argument("manager")
    p_verify = sub.add_parser("verify", help="verify worker findings from a JSON file")
    p_verify.add_argument("findings", type=Path)
    sub.add_parser("chart", help="print the ownership table as markdown")
    args = parser.parse_args(argv)

    root = args.root.resolve()
    manifest = load_manifest(args.manifest)

    if args.command == "check":
        report = check_manifest(manifest, root)
        _print(report)
        failed = bool(report["errors"]) or (args.strict and bool(report["canonical_path_drift"]))
        return 1 if failed else 0

    if args.command == "scan":
        hits = scan_patterns(manifest, root)
        candidates = [h for h in hits if h["status"] == "candidate"]
        summary = {
            "allowed": sum(h["status"] == "allowed" for h in hits),
            "tracked": sum(h["status"].startswith("tracked:") for h in hits),
            "candidates": len(candidates),
        }
        _print({"summary": summary, "hits": hits})
        return 1 if (args.fail_on_candidates and candidates) else 0

    if args.command == "packet":
        try:
            sys.stdout.write(build_packet(manifest, root, args.manager))
        except KeyError:
            sys.stderr.write(f"unknown manager: {args.manager}\n")
            return 2
        return 0

    if args.command == "verify":
        try:
            payload = json.loads(args.findings.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            sys.stderr.write(f"cannot read findings: {exc}\n")
            return 2
        report = verify_findings(payload.get("findings", []), root)
        _print(report)
        return 1 if report["rejected"] else 0

    if args.command == "chart":
        sys.stdout.write(chart_markdown(manifest, root))
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())

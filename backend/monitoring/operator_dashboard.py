"""Loopback-only, read-only operator dashboard.

This module deliberately uses only the Python standard library plus the
repository's existing DuckDB dependency.  It is a local operator view, not a
FastAPI route, an authentication system, or an action surface.
"""

from __future__ import annotations

import argparse
import html
import hmac
import json
import math
import os
import re
import secrets
import stat
from http.cookies import SimpleCookie
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from backend.discovery.local_dataset import _HAS_OPEN_DIR_FD, _open_relative_file


DEFAULT_REFRESH_SECONDS = 30
DEFAULT_EVENT_LIMIT = 200
MAX_EVENT_LIMIT = 500
MAX_DRIFT_BYTES = 256 * 1024
TRUSTED_STATE_NAME = "state.db"
DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[2]


def _trusted_root(repo_root: Path | None = None) -> Path:
    """Explicit argument, then the operator's root override, then this checkout."""

    if repo_root is not None:
        return repo_root.resolve()
    override = os.environ.get("MARKETOS_STATE_ROOT") or os.environ.get("MARKETOS_ROOT")
    # Resolve the default from this module rather than the caller's cwd.  The
    # launcher is commonly invoked from an operator shell whose cwd is not the
    # checkout, but the dashboard must retain one deterministic trusted root.
    return Path(override).resolve() if override else DEFAULT_REPO_ROOT


def resolve_trusted_state_path(raw: str | os.PathLike[str] | None, *, repo_root: Path | None = None) -> Path:
    """Resolve the operator-selected state location at server startup.

    HTTP requests cannot select a path. Absolute operator paths may live
    outside the repository. Relative paths are resolved against the repository.
    """

    root = _trusted_root(repo_root)
    trusted = root / "state" / TRUSTED_STATE_NAME
    value = raw if raw is not None else os.environ.get("STATE_PATH") or str(trusted)
    if not isinstance(value, (str, os.PathLike)) or not str(value) or "\x00" in str(value):
        raise ValueError("invalid state path")
    # Either separator works, so a path written on Windows cannot smuggle "..".
    normalized = str(value).strip().replace("\\", "/")
    if not normalized or (os.name != "nt" and re.match(r"^[a-zA-Z]:", normalized)):
        raise ValueError("invalid state path")
    candidate = Path(normalized)
    if ".." in candidate.parts or not candidate.name or candidate.name == ".":
        raise ValueError("invalid state path")
    if not candidate.is_absolute():
        candidate = root / candidate
        try:
            candidate.relative_to(root)
        except ValueError:
            raise ValueError("invalid relative state path") from None
    _assert_no_symlink_components(candidate, root=Path(candidate.anchor))
    return candidate.resolve(strict=False)


def _assert_no_symlink_components(path: Path, *, root: Path) -> None:
    """Reject symlinks in every existing component below the trusted root."""

    try:
        relative = path.absolute().relative_to(root.absolute())
    except ValueError as exc:
        raise ValueError("path is outside the trusted repository root") from exc
    current = root.absolute()
    for component in relative.parts:
        current /= component
        is_junction = getattr(current, "is_junction", lambda: False)()
        if current.is_symlink() or is_junction:
            raise ValueError("symlink components are not allowed")


def _safe_float(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _open_without_links(path: Path) -> int:
    """Open a report without following a link swapped in after it was checked."""

    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    if not _HAS_OPEN_DIR_FD or not hasattr(os, "O_NOFOLLOW"):
        return os.open(path, flags)
    # Walk from the grandparent so a swapped parent directory is refused too.
    directory_flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | os.O_NOFOLLOW
    anchor = path.parent.parent
    return _open_relative_file(str(anchor), path.relative_to(anchor).parts, directory_flags, flags)


def _read_report_file(path: Path) -> dict[str, Any]:
    descriptor = None
    try:
        _assert_no_symlink_components(path, root=path.parent.parent)
        before = os.stat(path, follow_symlinks=False)
        if not stat.S_ISREG(before.st_mode) or path.is_symlink():
            return {}
        descriptor = _open_without_links(path)
        after = os.fstat(descriptor)
        if not stat.S_ISREG(after.st_mode) or not os.path.samestat(before, after) or after.st_size > MAX_DRIFT_BYTES:
            return {}
        chunks: list[bytes] = []
        total = 0
        while total <= MAX_DRIFT_BYTES:
            chunk = os.read(descriptor, MAX_DRIFT_BYTES - total + 1)
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
            if total > MAX_DRIFT_BYTES:
                return {}
        value = json.loads(b"".join(chunks).decode("utf-8"))
    except (OSError, UnicodeError, ValueError, json.JSONDecodeError):
        return {}
    finally:
        if descriptor is not None:
            try:
                os.close(descriptor)
            except OSError:
                pass
    return value if isinstance(value, dict) else {}


def _read_drift_report(state_path: Path, *, root: Path | None = None) -> dict[str, Any]:
    """Return the report for the selected state file.

    The checkout's own database keeps the previous order (repository root, then
    state/). Another database prefers the report beside it; the checkout's
    state/ report is not used for it.
    """

    directories = [state_path.parent]
    if root is not None:
        directories = [root, root / "state"] if state_path.parent == root / "state" else [state_path.parent, root]
    for directory in directories:
        report = _read_report_file(directory / "drift_report.json")
        if report:
            return report
    return {}


def _display_path(state_path: Path, root: Path) -> str:
    try:
        return str(state_path.relative_to(root))
    except ValueError:
        return state_path.name


def load_dashboard_data(
    state_path: Path, *, limit: int = DEFAULT_EVENT_LIMIT, repo_root: Path | None = None
) -> dict[str, Any]:
    """Read bounded dashboard data without exposing database errors."""

    bounded_limit = max(50, min(int(limit), MAX_EVENT_LIMIT))
    root = _trusted_root(repo_root)
    source = _display_path(state_path, root)
    empty: dict[str, Any] = {
        "available": False,
        "state_exists": False,
        "source": source,
        "rows": [],
        "meta": {},
        "edges": [],
        "drift": _read_drift_report(state_path, root=root),
    }
    try:
        _assert_no_symlink_components(state_path, root=state_path.parent.parent)
    except ValueError:
        return empty
    if not state_path.is_file() or state_path.is_symlink():
        return empty
    empty["state_exists"] = True

    connection = None
    descriptor = None
    try:
        import duckdb

        # DuckDB can only open by path. Pin the checked file and discard the
        # result unless the path still names it once DuckDB has opened it.
        descriptor = os.open(
            state_path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        )
        connection = duckdb.connect(str(state_path), read_only=True)
        _assert_no_symlink_components(state_path, root=state_path.parent.parent)
        if not os.path.samestat(os.fstat(descriptor), os.lstat(state_path)):
            return empty
        events_readable = True
        try:
            rows = connection.execute(
                """
                SELECT id, roas, prediction, error, pred_width, interval_conf,
                       cost, revenue, env_regime, env_trend
                FROM event_log ORDER BY id DESC LIMIT ?
                """,
                [bounded_limit],
            ).fetchall()
        except Exception:
            rows = []
            events_readable = False
        try:
            meta_row = connection.execute(
                """
                SELECT capital, regime, detected_regime, energy_fatigue,
                       energy_load, total_cycles, env_trend, env_regime, saved_at
                FROM system_meta ORDER BY saved_at DESC LIMIT 1
                """
            ).fetchone()
        except Exception:
            meta_row = None
        try:
            edges = connection.execute(
                "SELECT parent, child, weight FROM graph_edges ORDER BY ABS(weight) DESC LIMIT 20"
            ).fetchall()
        except Exception:
            edges = []
        return {
            "available": True,
            "state_exists": True,
            "events_readable": events_readable,
            "source": source,
            "rows": [
                {
                    "id": row[0], "roas": row[1], "prediction": row[2],
                    "error": row[3], "pred_width": row[4], "interval_conf": row[5],
                    "cost": row[6], "revenue": row[7], "env_regime": row[8],
                    "env_trend": row[9],
                }
                for row in reversed(rows)
            ],
            "meta": dict(zip(
                ("capital", "regime", "detected_regime", "energy_fatigue", "energy_load", "total_cycles", "env_trend", "env_regime", "saved_at"),
                meta_row,
            )) if meta_row else {},
            "edges": [{"parent": row[0], "child": row[1], "weight": row[2]} for row in edges],
            "drift": _read_drift_report(state_path, root=root),
        }
    except Exception:
        return empty
    finally:
        if connection is not None:
            try:
                connection.close()
            except Exception:
                pass
        if descriptor is not None:
            try:
                os.close(descriptor)
            except OSError:
                pass


def _text(value: Any) -> str:
    return html.escape("—" if value is None else str(value), quote=True)


def _number(value: Any, digits: int = 4) -> str:
    number = _safe_float(value)
    return "—" if number is None else _text(f"{number:.{digits}f}")


def _moving_average(values: list[Any], window: int = 20) -> list[float | None]:
    numbers = [_safe_float(value) for value in values]
    result: list[float | None] = []
    for index, value in enumerate(numbers):
        if value is None:
            result.append(None)
            continue
        recent = [item for item in numbers[max(0, index - window + 1):index + 1] if item is not None]
        if recent:
            result.append(sum(recent) / len(recent))
    return result


def _chart(
    title: str,
    values: list[Any],
    *,
    ids: list[Any] | None = None,
    empty: str = "No data available.",
    width: int = 640,
    height: int = 160,
) -> str:
    points = [(index, number) for index, value in enumerate(values) if (number := _safe_float(value)) is not None]
    if not points:
        return f'<section class="panel"><h3>{_text(title)}</h3><p class="empty">{_text(empty)}</p></section>'
    low, high = min(value for _, value in points), max(value for _, value in points)
    span = high - low or 1.0
    runs: list[list[str]] = []
    dots = []
    previous = -2
    for index, value in points:
        padding = 8
        x = width / 2 if len(values) == 1 else padding + index * (width - 2 * padding) / max(1, len(values) - 1)
        y = height - ((value - low) / span) * (height - 20) - 10
        if index != previous + 1:
            runs.append([])
        runs[-1].append(f"{x:.1f},{y:.1f}")
        label = f"event {ids[index]}: " if ids else ""
        dots.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="#67e8f9"><title>{_text(label)}{_number(value)}</title></circle>'
        )
        previous = index
    lines = [
        f'<polyline points="{" ".join(run)}" fill="none" stroke="#67e8f9" stroke-width="2" />'
        for run in runs if len(run) > 1
    ]
    scale = f"min {low:.4f}, max {high:.4f}"
    if ids:
        scale += f", events {ids[points[0][0]]} to {ids[points[-1][0]]}"
    return (
        f'<section class="panel"><h3>{_text(title)}</h3>'
        f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{_text(title)} chart">'
        f'{"".join(lines)}{"".join(dots)}'
        f'</svg><p class="empty">{_text(scale)}</p></section>'
    )


def _table(title: str, headers: list[str], rows: list[list[Any]]) -> str:
    head = "".join(f"<th>{_text(value)}</th>" for value in headers)
    body = "".join("<tr>" + "".join(f"<td>{_text(value)}</td>" for value in row) + "</tr>" for row in rows)
    if not body:
        body = f'<tr><td colspan="{len(headers)}" class="empty">No data available.</td></tr>'
    return f'<section class="panel"><h3>{_text(title)}</h3><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></section>'


def render_dashboard(
    data: dict[str, Any], *, nonce: str, window: int = DEFAULT_EVENT_LIMIT, refresh_seconds: int = DEFAULT_REFRESH_SECONDS
) -> str:
    """Render all dashboard views using escaped values and no action controls."""

    rows = data.get("rows") if isinstance(data.get("rows"), list) else []
    meta = data.get("meta") if isinstance(data.get("meta"), dict) else {}
    edges = data.get("edges") if isinstance(data.get("edges"), list) else []
    drift = data.get("drift") if isinstance(data.get("drift"), dict) else {}
    ids = [row.get("id") for row in rows if isinstance(row, dict)]
    roas = [row.get("roas") for row in rows if isinstance(row, dict)]
    errors = [row.get("error") for row in rows if isinstance(row, dict)]
    widths = [row.get("pred_width") for row in rows if isinstance(row, dict)]
    costs = [row.get("cost") for row in rows if isinstance(row, dict)]
    trends = [row.get("env_trend") for row in rows if isinstance(row, dict)]
    regime_rows = [[row.get("env_regime"), row.get("env_trend")] for row in rows[-20:] if isinstance(row, dict)]
    regime_counts: dict[str, int] = {}
    for row in rows:
        if isinstance(row, dict):
            regime = str(row.get("env_regime") or "unknown")
            regime_counts[regime] = regime_counts.get(regime, 0) + 1
    regime_count_rows = [[name, count] for name, count in sorted(regime_counts.items())]
    edge_rows = [[edge.get("parent"), edge.get("child"), _number(edge.get("weight"))] for edge in edges if isinstance(edge, dict)]
    event_rows = [
        [row.get("id"), _number(row.get("roas")), _number(row.get("prediction")), _number(row.get("error")),
         _number(row.get("cost")), _number(row.get("revenue")), _number(row.get("pred_width")),
         _number(row.get("interval_conf")), row.get("env_regime"), row.get("env_trend")]
        for row in rows[-20:] if isinstance(row, dict)
    ]
    valid_errors = [abs(number) for value in errors if (number := _safe_float(value)) is not None]
    avg_abs_error = sum(valid_errors) / len(valid_errors) if valid_errors else None
    absolute_errors = [abs(number) if (number := _safe_float(value)) is not None else None for value in errors]
    roas_ma20 = _moving_average(roas)
    drift_columns = drift.get("columns") if isinstance(drift.get("columns"), dict) else {}
    flags = [info.get("drifted") if isinstance(info, dict) else None for info in drift_columns.values()]
    drift_share = _safe_float(drift.get("share_drifted"))
    if drift.get("any_drift") is True or any(flag is True for flag in flags) or (drift_share is not None and drift_share > 0):
        drift_status = "drifted"
    elif flags and all(flag is False for flag in flags) and (drift.get("any_drift") is None or drift.get("any_drift") is False):
        drift_status = "no drift among assessed columns"
    else:
        drift_status = "unavailable"
    drift_rows = []
    for name, info in (drift.get("columns") or {}).items() if isinstance(drift.get("columns"), dict) else []:
        if isinstance(info, dict):
            flag = info.get("drifted")
            drift_rows.append([name, info.get("p_value"), "Yes" if flag is True else "No" if flag is False else None])
    state_message = ""
    if not data.get("available") or not rows:
        state_message = "Live state is unavailable or empty; no measurements are shown. "
        if not data.get("available"):
            state_message += (
                "The state database could not be read."
                if data.get("state_exists")
                else "No state DB found at the configured location. Run scripts/run_cycles.py first."
            )
        elif data.get("events_readable") is False:
            state_message += "Could not read event_log from the state database."
        else:
            state_message += "Event log is empty; the system has not run yet."
    source_message = f"Showing last {len(rows)} events from {data['source']}" if data.get("source") else ""
    drift_hint = "" if drift else "No drift report found. Generate one with scripts/drift_report.py --out drift_report.json."
    total_cycles = meta.get("total_cycles")
    if isinstance(total_cycles, int):
        total_cycles = f"{total_cycles:,}"
    capital = _safe_float(meta.get("capital"))
    detected_regime = meta.get("detected_regime")
    if isinstance(detected_regime, str):
        detected_regime = detected_regime.capitalize()
    options = "".join(
        f'<option value="{size}"{" selected" if window == size else ""}>{size}</option>'
        for size in range(50, MAX_EVENT_LIMIT + 1, 50)
    )
    refresh_url = f"/?window={int(window)}"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta http-equiv="refresh" content="{max(5, int(refresh_seconds))};url=/?window={window}">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>MarketOS operator dashboard</title>
<style>body{{background:#0b1020;color:#e5e7eb;font:14px system-ui;margin:0;padding:24px}}h1{{margin-top:0}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:12px}}.panel{{background:#111827;border:1px solid #374151;border-radius:8px;padding:14px;overflow:auto}}.metric{{font-size:24px;color:#67e8f9}}.empty{{color:#9ca3af}}svg{{width:100%;height:160px;background:#0f172a}}table{{border-collapse:collapse;width:100%}}th,td{{border-bottom:1px solid #374151;padding:6px;text-align:left;white-space:nowrap}}a{{color:#67e8f9}}</style></head>
<body><h1>MarketOS — Local Operator Dashboard</h1><p>Read-only loopback view. Auto-refreshes every {max(5, int(refresh_seconds))} seconds. <a href="{refresh_url}">Refresh now</a></p>
<p class="empty">{_text(state_message)}</p><p class="empty">{_text(source_message)}</p><label for="window">Event window: </label><select id="window" onchange="location.href='/?window='+this.value">{options}</select><div class="grid">
<section class="panel"><h3>Avg ROAS</h3><div class="metric">{_number(sum((_safe_float(value) or 0.0) for value in roas) / len([value for value in roas if _safe_float(value) is not None]) if any(_safe_float(value) is not None for value in roas) else None)}</div></section>
<section class="panel"><h3>Total cycles</h3><div class="metric">{_text(total_cycles)}</div></section>
<section class="panel"><h3>Capital</h3><div class="metric">{_text(None if capital is None else f"${capital:,.2f}")}</div></section>
<section class="panel"><h3>Detected regime</h3><div class="metric">{_text(detected_regime)}</div></section>
<section class="panel"><h3>Avg |prediction error|</h3><div class="metric">{_number(avg_abs_error)}</div></section>
</div><div class="grid">{_chart("ROAS over time", roas, ids=ids)}{_chart("Prediction error (signed)", errors, ids=ids)}{_chart("Absolute prediction error", absolute_errors, ids=ids)}{_chart("Prediction interval width", widths, ids=ids, empty="Conformal intervals not yet available (need ≥30 events for MAPIE).")}{_chart("Cost per decision", costs, ids=ids)}</div>
<div class="grid">{_chart("ROAS moving average (20)", roas_ma20, ids=ids)}{_chart("Environment trend", trends, ids=ids)}{_table("Environment regime counts", ["Regime", "Count"], regime_count_rows)}</div>
<div class="grid">{_table("Environment regime and trend", ["Regime", "Trend"], regime_rows)}{_table("Causal graph — top edges", ["Feature", "Target", "Weight"], edge_rows)}</div>
<section class="panel"><h3>Drift summary</h3><p>Status: {_text(drift_status)}; events: {_text(drift.get("total_events"))}; drifted share: {_text(f"{drift_share * 100:.1f}%" if drift_share is not None else None)}</p><p class="empty">{_text(drift_hint)}</p></section>
{_table("Drift detection", ["Feature", "P-value", "Drifted"], drift_rows)}
{_table("Latest 20 events", ["ID", "ROAS", "Prediction", "Error", "Cost", "Revenue", "Prediction interval width", "Interval confidence", "Environment regime", "Environment trend"], event_rows)}
<section class="panel"><h3>System metadata</h3><pre>{_text(json.dumps(meta, sort_keys=True, default=str, indent=2))}</pre></section>
</body><script>if (location.search) history.replaceState({{}}, document.title, "{refresh_url}");</script></html>"""


class OperatorDashboardHandler(BaseHTTPRequestHandler):
    server: "OperatorDashboardServer"

    def do_GET(self) -> None:  # noqa: N802 - stdlib handler API
        parsed = urlsplit(self.path)
        query = parse_qs(parsed.query)
        host = (self.headers.get("Host") or "").split(":", 1)[0].lower()
        if host not in {"127.0.0.1", "localhost"}:
            self._send(HTTPStatus.FORBIDDEN, "forbidden")
            return
        supplied = query.get("auth", [""])[0]
        cookie = SimpleCookie(self.headers.get("Cookie", ""))
        cookie_nonce = cookie.get("marketos_dashboard_nonce")
        supplied_cookie = cookie_nonce.value if cookie_nonce else ""
        authorized_by_query = bool(supplied) and hmac.compare_digest(supplied, self.server.session_nonce)
        authorized_by_cookie = bool(supplied_cookie) and hmac.compare_digest(supplied_cookie, self.server.session_nonce)
        if not authorized_by_query and not authorized_by_cookie:
            self._send(HTTPStatus.FORBIDDEN, "forbidden")
            return
        if parsed.path not in {"/", "/index.html"}:
            self._send(HTTPStatus.NOT_FOUND, "not found")
            return
        try:
            window = int(query.get("window", [str(DEFAULT_EVENT_LIMIT)])[0])
        except (TypeError, ValueError):
            window = DEFAULT_EVENT_LIMIT
        window = max(50, min(window, MAX_EVENT_LIMIT))
        body = render_dashboard(
            load_dashboard_data(self.server.state_path, limit=window, repo_root=self.server.repo_root),
            nonce=self.server.session_nonce,
            window=window,
        )
        # Renewed on every authorized view: the hour limits an idle browser, so
        # an open, auto-refreshing dashboard does not lock itself out.
        headers = {
            "Set-Cookie": (
                f"marketos_dashboard_nonce={self.server.session_nonce}; Path=/; HttpOnly; SameSite=Strict; Max-Age=3600"
            )
        }
        self._send(HTTPStatus.OK, body, content_type="text/html; charset=utf-8", headers=headers)

    def _send(
        self,
        status: HTTPStatus,
        body: str,
        *,
        content_type: str = "text/plain; charset=utf-8",
        headers: dict[str, str] | None = None,
    ) -> None:
        payload = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'self'",
        )
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, _format: str, *_args: Any) -> None:
        return


class OperatorDashboardServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, address: tuple[str, int], state_path: Path, session_nonce: str, repo_root: Path):
        super().__init__(address, OperatorDashboardHandler)
        self.repo_root = repo_root
        self.state_path = state_path
        self.session_nonce = session_nonce


def create_server(*, state_path: str | os.PathLike[str] | None = None, port: int = 0, repo_root: Path | None = None, session_nonce: str | None = None) -> OperatorDashboardServer:
    resolved = resolve_trusted_state_path(state_path, repo_root=repo_root)
    if not 0 <= int(port) <= 65535:
        raise ValueError("port must be between 0 and 65535")
    return OperatorDashboardServer(
        ("127.0.0.1", int(port)), resolved, session_nonce or secrets.token_urlsafe(32), _trusted_root(repo_root)
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the read-only MarketOS operator dashboard on loopback")
    parser.add_argument("--state-path", default=None, help="operator-configured database path (default: repository state/state.db)")
    parser.add_argument("--port", type=int, default=0, help="loopback port; 0 chooses an ephemeral port")
    args = parser.parse_args(argv)
    server = create_server(state_path=args.state_path, port=args.port)
    host, port = server.server_address
    print(f"Operator dashboard: http://{host}:{port}/?auth={server.session_nonce}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        return 0
    finally:
        server.server_close()
    return 0


__all__ = ["create_server", "load_dashboard_data", "main", "render_dashboard", "resolve_trusted_state_path"]

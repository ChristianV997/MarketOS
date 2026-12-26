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
import secrets
from http.cookies import SimpleCookie
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit


DEFAULT_REFRESH_SECONDS = 30
DEFAULT_EVENT_LIMIT = 200
MAX_EVENT_LIMIT = 500
MAX_DRIFT_BYTES = 256 * 1024
TRUSTED_STATE_NAME = "state.db"


def resolve_trusted_state_path(raw: str | os.PathLike[str] | None, *, repo_root: Path | None = None) -> Path:
    """Resolve the only state location accepted by the local dashboard.

    HTTP requests cannot select a path.  The CLI/environment value is confined
    to the repository's ``state/state.db`` location so a browser cannot turn
    this diagnostic server into an arbitrary-file reader.
    """

    root = (repo_root or Path.cwd()).resolve()
    trusted = root / "state" / TRUSTED_STATE_NAME
    _assert_no_symlink_components(trusted, root=root)
    candidate = Path(raw or os.environ.get("STATE_PATH", str(trusted)))
    if not candidate.is_absolute():
        candidate = root / candidate
    _assert_no_symlink_components(candidate, root=root)
    if candidate.resolve(strict=False) != trusted.resolve(strict=False):
        raise ValueError("state path must be the repository state/state.db file")
    return trusted.resolve(strict=False)


def _assert_no_symlink_components(path: Path, *, root: Path) -> None:
    """Reject symlinks in every existing component below the trusted root."""

    try:
        relative = path.absolute().relative_to(root.absolute())
    except ValueError as exc:
        raise ValueError("path is outside the trusted repository root") from exc
    current = root.absolute()
    for component in relative.parts:
        current /= component
        if current.is_symlink():
            raise ValueError("symlink components are not allowed")


def _safe_float(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _read_drift_report(state_path: Path) -> dict[str, Any]:
    path = state_path.parent / "drift_report.json"
    try:
        _assert_no_symlink_components(path, root=state_path.parent.parent)
        if not path.is_file() or path.stat().st_size > MAX_DRIFT_BYTES:
            return {}
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def load_dashboard_data(state_path: Path, *, limit: int = DEFAULT_EVENT_LIMIT) -> dict[str, Any]:
    """Read bounded dashboard data without exposing database errors."""

    bounded_limit = max(50, min(int(limit), MAX_EVENT_LIMIT))
    empty: dict[str, Any] = {
        "available": False,
        "rows": [],
        "meta": {},
        "edges": [],
        "drift": _read_drift_report(state_path),
    }
    try:
        _assert_no_symlink_components(state_path, root=state_path.parent.parent)
    except ValueError:
        return empty
    if not state_path.is_file() or state_path.is_symlink():
        return empty

    connection = None
    try:
        import duckdb

        connection = duckdb.connect(str(state_path), read_only=True)
        _assert_no_symlink_components(state_path, root=state_path.parent.parent)
        rows = connection.execute(
            """
            SELECT id, roas, prediction, error, pred_width, interval_conf,
                   cost, revenue, env_regime, env_trend
            FROM event_log ORDER BY id DESC LIMIT ?
            """,
            [bounded_limit],
        ).fetchall()
        meta_row = connection.execute(
            """
            SELECT capital, regime, detected_regime, energy_fatigue,
                   energy_load, total_cycles, env_trend, env_regime, saved_at
            FROM system_meta ORDER BY saved_at DESC LIMIT 1
            """
        ).fetchone()
        edges = connection.execute(
            "SELECT parent, child, weight FROM graph_edges ORDER BY ABS(weight) DESC LIMIT 20"
        ).fetchall()
        return {
            "available": True,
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
            "drift": _read_drift_report(state_path),
        }
    except Exception:
        return empty
    finally:
        if connection is not None:
            try:
                connection.close()
            except Exception:
                pass


def _text(value: Any) -> str:
    return html.escape("—" if value is None else str(value), quote=True)


def _number(value: Any, digits: int = 4) -> str:
    number = _safe_float(value)
    return "—" if number is None else _text(f"{number:.{digits}f}")


def _chart(title: str, values: list[Any], *, width: int = 640, height: int = 160) -> str:
    points: list[float] = [number for value in values if (number := _safe_float(value)) is not None]
    if not points:
        return f'<section class="panel"><h3>{_text(title)}</h3><p class="empty">No data available.</p></section>'
    low, high = min(points), max(points)
    span = high - low or 1.0
    coordinates = [
        f"{index * (width / max(1, len(points) - 1)):.1f},{height - ((value - low) / span) * (height - 20) - 10:.1f}"
        for index, value in enumerate(points)
    ]
    return (
        f'<section class="panel"><h3>{_text(title)}</h3>'
        f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{_text(title)} chart">'
        f'<polyline points="{" ".join(coordinates)}" fill="none" stroke="#67e8f9" stroke-width="2" />'
        "</svg></section>"
    )


def _table(title: str, headers: list[str], rows: list[list[Any]]) -> str:
    head = "".join(f"<th>{_text(value)}</th>" for value in headers)
    body = "".join("<tr>" + "".join(f"<td>{_text(value)}</td>" for value in row) + "</tr>" for row in rows)
    if not body:
        body = f'<tr><td colspan="{len(headers)}" class="empty">No data available.</td></tr>'
    return f'<section class="panel"><h3>{_text(title)}</h3><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></section>'


def render_dashboard(data: dict[str, Any], *, nonce: str, refresh_seconds: int = DEFAULT_REFRESH_SECONDS) -> str:
    """Render all dashboard views using escaped values and no action controls."""

    rows = data.get("rows") if isinstance(data.get("rows"), list) else []
    meta = data.get("meta") if isinstance(data.get("meta"), dict) else {}
    edges = data.get("edges") if isinstance(data.get("edges"), list) else []
    drift = data.get("drift") if isinstance(data.get("drift"), dict) else {}
    roas = [row.get("roas") for row in rows if isinstance(row, dict)]
    errors = [row.get("error") for row in rows if isinstance(row, dict)]
    widths = [row.get("pred_width") for row in rows if isinstance(row, dict)]
    costs = [row.get("cost") for row in rows if isinstance(row, dict)]
    regime_rows = [[row.get("env_regime"), row.get("env_trend")] for row in rows[-20:] if isinstance(row, dict)]
    edge_rows = [[edge.get("parent"), edge.get("child"), _number(edge.get("weight"))] for edge in edges if isinstance(edge, dict)]
    event_rows = [[row.get("id"), _number(row.get("roas")), _number(row.get("prediction")), _number(row.get("error")), _number(row.get("cost")), _number(row.get("revenue"))] for row in rows[-20:] if isinstance(row, dict)]
    drift_rows = []
    for name, info in (drift.get("columns") or {}).items() if isinstance(drift.get("columns"), dict) else []:
        if isinstance(info, dict):
            drift_rows.append([name, info.get("p_value"), "Yes" if info.get("drifted") else "No"])
    state_message = "Live state is unavailable or empty; no measurements are shown." if not data.get("available") or not rows else ""
    refresh_url = "/"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta http-equiv="refresh" content="{max(5, int(refresh_seconds))}">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>MarketOS operator dashboard</title>
<style>body{{background:#0b1020;color:#e5e7eb;font:14px system-ui;margin:0;padding:24px}}h1{{margin-top:0}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:12px}}.panel{{background:#111827;border:1px solid #374151;border-radius:8px;padding:14px;overflow:auto}}.metric{{font-size:24px;color:#67e8f9}}.empty{{color:#9ca3af}}svg{{width:100%;height:160px;background:#0f172a}}table{{border-collapse:collapse;width:100%}}th,td{{border-bottom:1px solid #374151;padding:6px;text-align:left;white-space:nowrap}}a{{color:#67e8f9}}</style></head>
<body><h1>MarketOS — Local Operator Dashboard</h1><p>Read-only loopback view. Auto-refreshes every {max(5, int(refresh_seconds))} seconds. <a href="{refresh_url}">Refresh now</a></p>
<p class="empty">{_text(state_message)}</p><div class="grid">
<section class="panel"><h3>Avg ROAS</h3><div class="metric">{_number(sum((_safe_float(value) or 0.0) for value in roas) / len([value for value in roas if _safe_float(value) is not None]) if any(_safe_float(value) is not None for value in roas) else None)}</div></section>
<section class="panel"><h3>Total cycles</h3><div class="metric">{_text(meta.get("total_cycles"))}</div></section>
<section class="panel"><h3>Capital</h3><div class="metric">{_number(meta.get("capital"), 2)}</div></section>
<section class="panel"><h3>Detected regime</h3><div class="metric">{_text(meta.get("detected_regime"))}</div></section>
</div><div class="grid">{_chart("ROAS over time", roas)}{_chart("Prediction error", errors)}{_chart("Prediction interval width", widths)}{_chart("Cost per decision", costs)}</div>
<div class="grid">{_table("Environment regime and trend", ["Regime", "Trend"], regime_rows)}{_table("Causal graph — top edges", ["Feature", "Target", "Weight"], edge_rows)}</div>
{_table("Drift detection", ["Feature", "P-value", "Drifted"], drift_rows)}
{_table("Latest 20 events", ["ID", "ROAS", "Prediction", "Error", "Cost", "Revenue"], event_rows)}
<section class="panel"><h3>System metadata</h3><pre>{_text(json.dumps(meta, sort_keys=True, default=str, indent=2))}</pre></section>
</body><script>if (location.search) history.replaceState({{}}, document.title, "/");</script></html>"""


class OperatorDashboardHandler(BaseHTTPRequestHandler):
    server: "OperatorDashboardServer"

    def do_GET(self) -> None:  # noqa: N802 - stdlib handler API
        query = parse_qs(urlsplit(self.path).query)
        supplied = query.get("auth", [""])[0]
        cookie = SimpleCookie(self.headers.get("Cookie", ""))
        cookie_nonce = cookie.get("marketos_dashboard_nonce")
        supplied_cookie = cookie_nonce.value if cookie_nonce else ""
        authorized_by_query = bool(supplied) and hmac.compare_digest(supplied, self.server.session_nonce)
        authorized_by_cookie = bool(supplied_cookie) and hmac.compare_digest(supplied_cookie, self.server.session_nonce)
        if not authorized_by_query and not authorized_by_cookie:
            self._send(HTTPStatus.FORBIDDEN, "forbidden")
            return
        if urlsplit(self.path).path not in {"/", "/index.html"}:
            self._send(HTTPStatus.NOT_FOUND, "not found")
            return
        body = render_dashboard(load_dashboard_data(self.server.state_path), nonce=self.server.session_nonce)
        headers = {}
        if authorized_by_query:
            headers["Set-Cookie"] = (
                f"marketos_dashboard_nonce={self.server.session_nonce}; Path=/; HttpOnly; SameSite=Strict; Max-Age=3600"
            )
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
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, _format: str, *_args: Any) -> None:
        return


class OperatorDashboardServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, address: tuple[str, int], state_path: Path, session_nonce: str):
        super().__init__(address, OperatorDashboardHandler)
        self.state_path = state_path
        self.session_nonce = session_nonce


def create_server(*, state_path: str | os.PathLike[str] | None = None, port: int = 0, repo_root: Path | None = None, session_nonce: str | None = None) -> OperatorDashboardServer:
    resolved = resolve_trusted_state_path(state_path, repo_root=repo_root)
    if not 0 <= int(port) <= 65535:
        raise ValueError("port must be between 0 and 65535")
    return OperatorDashboardServer(("127.0.0.1", int(port)), resolved, session_nonce or secrets.token_urlsafe(32))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the read-only MarketOS operator dashboard on loopback")
    parser.add_argument("--state-path", default=None, help="trusted repository state/state.db path")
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

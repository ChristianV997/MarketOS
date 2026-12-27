from __future__ import annotations

from pathlib import Path
import sys
from types import SimpleNamespace
from threading import Thread
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener, urlopen

import pytest

from backend.monitoring.operator_dashboard import create_server, render_dashboard, resolve_trusted_state_path
from backend.monitoring.operator_dashboard import _chart, _moving_average, _read_drift_report, load_dashboard_data


def test_state_path_is_confined_to_trusted_repository_location(tmp_path: Path):
    state = tmp_path / "state" / "state.db"
    assert resolve_trusted_state_path("state/state.db", repo_root=tmp_path) == state.resolve()

    with pytest.raises(ValueError):
        resolve_trusted_state_path("../outside.db", repo_root=tmp_path)

    outside = tmp_path / "outside"
    outside.mkdir()
    try:
        (tmp_path / "state").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("native symlink creation is unavailable")
    with pytest.raises(ValueError):
        resolve_trusted_state_path("state/state.db", repo_root=tmp_path)


def test_default_state_root_does_not_depend_on_caller_cwd(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    expected = (Path(__file__).parents[1] / "state" / "state.db").resolve()
    assert resolve_trusted_state_path(None) == expected


def test_operator_can_configure_external_state_without_browser_selector(tmp_path: Path, monkeypatch):
    external = tmp_path / "service-data" / "state.db"
    root = tmp_path / "repo"
    root.mkdir()
    monkeypatch.setenv("STATE_PATH", str(external))
    assert resolve_trusted_state_path(None, repo_root=root) == external.resolve()
    assert resolve_trusted_state_path(external, repo_root=root) == external.resolve()
    with pytest.raises(ValueError):
        resolve_trusted_state_path("../state.db", repo_root=root)
    server = create_server(repo_root=root, port=0, session_nonce="test-token")
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    try:
        with urlopen(f"http://{host}:{port}/?auth=test-token&state_path=/other/state.db", timeout=2) as response:
            assert response.status == 200
        assert server.state_path == external.resolve()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


@pytest.mark.parametrize("drift", [{}, {"columns": {}}, {"any_drift": False, "columns": {}},
                                  {"columns": {"x": {"p_value": 0.4}}}])
def test_incomplete_drift_is_unavailable(drift):
    rendered = render_dashboard({"drift": drift}, nonce="unused")
    assert "Status: unavailable" in rendered
    assert "Status: no drift" not in rendered


def test_drift_status_requires_observed_flags():
    rendered = render_dashboard({"drift": {"columns": {"x": {"drifted": False}}}}, nonce="unused")
    assert "no drift among assessed columns" in rendered
    assert "Status: no drift;" not in rendered
    assert "Status: drifted" in render_dashboard({"drift": {"columns": {"x": {"drifted": True}}}}, nonce="unused")


def test_chart_preserves_gaps_and_draws_singletons():
    chart = _chart("series", [1, None, 3])
    assert "<polyline" not in chart
    assert chart.count("<circle") == 2
    assert 'cx="8.0"' in chart and 'cx="632.0"' in chart
    assert 'cx="320.0"' in _chart("singleton", [1])
    assert _moving_average([1, None, 3]) == [1.0, None, 2.0]


def test_latest_events_include_uncertainty_and_environment():
    rendered = render_dashboard({"rows": [{"id": 1, "pred_width": 0.75, "interval_conf": 0.93,
                                            "env_regime": "growth", "env_trend": "upward"}]}, nonce="unused")
    for value in ("Prediction interval width", "Interval confidence", "0.7500", "0.9300", "growth", "upward"):
        assert value in rendered


@pytest.mark.parametrize("path", ["../outside.db", "state/../../outside.db", "bad\x00path"])
def test_state_path_rejects_untrusted_inputs_without_echo(tmp_path: Path, path: str):
    with pytest.raises(ValueError) as error:
        resolve_trusted_state_path(path, repo_root=tmp_path)
    assert path not in str(error.value)


@pytest.mark.parametrize("path", ["marketos.db", "custom/state.db", "state/other.db"])
def test_operator_configured_paths_are_not_limited_to_default_name(tmp_path: Path, monkeypatch, path):
    expected = (tmp_path / path).resolve()
    assert resolve_trusted_state_path(path, repo_root=tmp_path) == expected
    monkeypatch.setenv("STATE_PATH", str(expected))
    assert resolve_trusted_state_path(None, repo_root=tmp_path) == expected
    assert resolve_trusted_state_path(expected, repo_root=tmp_path) == expected


def test_state_file_and_drift_symlink_escape_are_rejected(tmp_path: Path):
    state_dir = tmp_path / "state"
    state_dir.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "state.db").write_bytes(b"outside")
    (outside / "drift_report.json").write_text('{"status":"outside"}', encoding="utf-8")
    try:
        (state_dir / "state.db").symlink_to(outside / "state.db")
        (state_dir / "drift_report.json").symlink_to(outside / "drift_report.json")
    except OSError:
        pytest.skip("native symlink creation is unavailable")
    with pytest.raises(ValueError):
        resolve_trusted_state_path("state/state.db", repo_root=tmp_path)
    assert _read_drift_report(state_dir / "state.db") == {}


def test_rendered_dashboard_escapes_values_and_has_no_action_controls():
    rendered = render_dashboard(
        {
            "available": True,
            "rows": [{"id": "<script>", "roas": 1.2, "error": "</td><script>alert(1)</script>"}],
            "meta": {"detected_regime": "<unsafe>"},
            "edges": [],
            "drift": {"share_drifted": 0.25, "columns": {"x": {"drifted": True}}},
        },
        nonce="opaque-token",
        window=50,
    )
    assert "&lt;script&gt;" in rendered
    assert "<script>alert(1)</script>" not in rendered
    assert "Cycle" not in rendered and "Pause" not in rendered and "Resume" not in rendered
    assert "opaque-token" not in rendered
    assert "history.replaceState" in rendered
    assert "Avg |prediction error|" in rendered
    assert "ROAS moving average" in rendered
    assert "Environment regime counts" in rendered
    assert "Drift summary" in rendered
    assert "Prediction error (signed)" in rendered
    assert "Absolute prediction error" in rendered
    assert "Environment trend" in rendered
    assert "25.0%" in rendered
    assert "window=50" in rendered


@pytest.mark.parametrize("window", [50, 100, 200, 500])
def test_refresh_and_history_keep_selected_window_without_bootstrap_token(window):
    rendered = render_dashboard({}, nonce="private-token", window=window)
    assert f'content="30;url=/?window={window}"' in rendered
    assert f'<a href="/?window={window}">Refresh now</a>' in rendered
    assert f'history.replaceState({{}}, document.title, "/?window={window}")' in rendered
    assert "private-token" not in rendered


def test_server_requires_session_token_and_returns_empty_state(tmp_path: Path):
    server = create_server(repo_root=tmp_path, port=0, session_nonce="test-token")
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    try:
        with pytest.raises(HTTPError) as error:
            urlopen(f"http://{host}:{port}/", timeout=2)
        assert error.value.code == 403
        with urlopen(f"http://{host}:{port}/?auth=test-token", timeout=2) as response:
            body = response.read().decode("utf-8")
        assert response.status == 200
        assert "Live state is unavailable" in body
        assert response.headers["Set-Cookie"].startswith("marketos_dashboard_nonce=test-token;")
        assert response.headers["Referrer-Policy"] == "no-referrer"
        assert "default-src 'none'" in response.headers["Content-Security-Policy"]
        opener = build_opener(HTTPCookieProcessor())
        with opener.open(f"http://{host}:{port}/?auth=test-token", timeout=2):
            pass
        with opener.open(f"http://{host}:{port}/", timeout=2) as cookie_response:
            assert cookie_response.status == 200
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_server_rejects_untrusted_host_header(tmp_path: Path):
    server = create_server(repo_root=tmp_path, port=0, session_nonce="test-token")
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    try:
        request = __import__("urllib.request", fromlist=["Request"]).Request(
            f"http://{host}:{port}/?auth=test-token", headers={"Host": "evil.example"}
        )
        with pytest.raises(HTTPError) as error:
            urlopen(request, timeout=2)
        assert error.value.code == 403
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_missing_optional_table_does_not_hide_event_rows(tmp_path: Path, monkeypatch):
    state = tmp_path / "state" / "state.db"
    state.parent.mkdir()
    state.write_bytes(b"synthetic")

    class Result:
        def __init__(self, rows=(), row=None):
            self.rows = rows
            self.row = row

        def fetchall(self):
            return list(self.rows)

        def fetchone(self):
            return self.row

    class Connection:
        def execute(self, query, _params=None):
            if "FROM event_log" in query:
                return Result(rows=[(1, 1.2, 1.0, -0.2, None, None, 3.0, 4.0, "research", "up")])
            if "FROM system_meta" in query:
                raise RuntimeError("optional table unavailable")
            return Result(rows=[])

        def close(self):
            return None

    monkeypatch.setitem(sys.modules, "duckdb", SimpleNamespace(connect=lambda *_args, **_kwargs: Connection()))
    data = load_dashboard_data(state)
    assert data["available"] is True
    assert len(data["rows"]) == 1
    assert data["meta"] == {}


def test_drift_path_replacement_fails_closed(tmp_path: Path, monkeypatch):
    state = tmp_path / "state" / "state.db"
    state.parent.mkdir()

    def reject_replaced_path(*_args, **_kwargs):
        raise ValueError("symlink components are not allowed")

    monkeypatch.setattr("backend.monitoring.operator_dashboard._assert_no_symlink_components", reject_replaced_path)
    assert _read_drift_report(state) == {}


def test_oversized_drift_report_fails_closed(tmp_path: Path):
    state = tmp_path / "state" / "state.db"
    state.parent.mkdir()
    (state.parent / "drift_report.json").write_text("{" + "x" * (256 * 1024) + "}", encoding="utf-8")
    assert _read_drift_report(state) == {}


def test_mvp_launcher_points_to_supported_dashboard():
    launcher = (Path(__file__).parents[1] / "run_mvp.sh").read_text(encoding="utf-8")
    assert "python scripts/run_operator_dashboard.py" in launcher
    assert "streamlit run backend/monitoring/streamlit_dashboard.py" not in launcher


@pytest.mark.parametrize("external", [False, True])
def test_dashboard_reads_real_duckdb_without_modifying_state(tmp_path: Path, external: bool):
    import duckdb

    root = tmp_path / "repo"
    root.mkdir()
    state = tmp_path / "service-data" / "state.db" if external else root / "state" / "state.db"
    state.parent.mkdir()
    connection = duckdb.connect(str(state))
    try:
        connection.execute("CREATE TABLE event_log (id INTEGER, roas DOUBLE, prediction DOUBLE, error DOUBLE, "
                           "pred_width DOUBLE, interval_conf DOUBLE, cost DOUBLE, revenue DOUBLE, "
                           "env_regime VARCHAR, env_trend VARCHAR)")
        connection.execute("INSERT INTO event_log VALUES (1, 2, 1, 1, 0.5, 0.9, 3, 6, 'growth', 'up')")
        connection.execute("CREATE TABLE system_meta (capital DOUBLE, regime VARCHAR, detected_regime VARCHAR, "
                           "energy_fatigue DOUBLE, energy_load DOUBLE, total_cycles INTEGER, env_trend VARCHAR, "
                           "env_regime VARCHAR, saved_at VARCHAR)")
        connection.execute("INSERT INTO system_meta VALUES (100, 'growth', 'growth', 0, 0, 1, 'up', 'growth', '2026')")
        connection.execute("CREATE TABLE graph_edges (parent VARCHAR, child VARCHAR, weight DOUBLE)")
        connection.execute("INSERT INTO graph_edges VALUES ('a', 'b', 0.5)")
    finally:
        connection.close()
    before = state.read_bytes()
    resolved = resolve_trusted_state_path(state, repo_root=root)
    data = load_dashboard_data(resolved, limit=50)
    assert data["available"] is True
    assert data["rows"][0]["roas"] == 2
    assert data["meta"]["total_cycles"] == 1
    assert data["edges"] == [{"parent": "a", "child": "b", "weight": 0.5}]
    assert state.read_bytes() == before


# ── Coverage ported from tests/test_streamlit_dashboard.py (#557) ─────────────


def _write_state(path: Path, *, total_cycles: int = 120) -> None:
    import duckdb

    path.parent.mkdir(parents=True, exist_ok=True)
    connection = duckdb.connect(str(path))
    try:
        connection.execute("CREATE TABLE event_log (id INTEGER, roas DOUBLE, prediction DOUBLE, error DOUBLE, "
                           "pred_width DOUBLE, interval_conf DOUBLE, cost DOUBLE, revenue DOUBLE, "
                           "env_regime VARCHAR, env_trend DOUBLE)")
        connection.execute("INSERT INTO event_log VALUES (1, 2.5, 2.4, 0.1, 0.3, 0.95, 10, 25, 'growth', 0.1)")
        connection.execute("CREATE TABLE system_meta (capital DOUBLE, regime VARCHAR, detected_regime VARCHAR, "
                           "energy_fatigue DOUBLE, energy_load DOUBLE, total_cycles INTEGER, env_trend DOUBLE, "
                           "env_regime VARCHAR, saved_at VARCHAR)")
        connection.execute("INSERT INTO system_meta VALUES (50000, 'growth', 'growth', 0.1, 0.2, ?, 0.1, "
                           "'growth', '2026')", [total_cycles])
        connection.execute("CREATE TABLE graph_edges (parent VARCHAR, child VARCHAR, weight DOUBLE)")
        connection.execute("INSERT INTO graph_edges VALUES ('cpa', 'roas', 0.85)")
    finally:
        connection.close()


def _symlink_or_skip(link: Path, target: Path) -> None:
    try:
        link.symlink_to(target, target_is_directory=target.is_dir())
    except (OSError, NotImplementedError):
        pytest.skip("native symlink creation is unavailable")


def _assert_nothing_from_state(data: dict) -> None:
    assert data["available"] is False
    assert data["rows"] == [] and data["edges"] == [] and data["meta"] == {}


def _swap_after_path_check(monkeypatch, checked: Path, swap) -> None:
    """Run ``swap`` once, right after the dashboard has checked ``checked``."""
    import backend.monitoring.operator_dashboard as dashboard

    real_check = dashboard._assert_no_symlink_components
    done = []

    def check_then_swap(path, *, root):
        real_check(path, root=root)
        if not done and Path(path) == checked:
            done.append(True)
            swap()

    monkeypatch.setattr(dashboard, "_assert_no_symlink_components", check_then_swap)


def test_drift_report_swapped_for_outside_symlink_is_not_read(tmp_path: Path, monkeypatch):
    state = tmp_path / "app" / "state" / "state.db"
    state.parent.mkdir(parents=True)
    report = state.parent / "drift_report.json"
    report.write_text('{"total_events": 1}', encoding="utf-8")
    outside = tmp_path / "outside.json"
    outside.write_text('{"canary": "outside-root"}', encoding="utf-8")

    def swap():
        report.unlink()
        _symlink_or_skip(report, outside)

    _swap_after_path_check(monkeypatch, report, swap)
    assert _read_drift_report(state) == {}


def test_drift_parent_directory_swapped_for_symlink_is_not_read(tmp_path: Path, monkeypatch):
    state = tmp_path / "app" / "state" / "state.db"
    state.parent.mkdir(parents=True)
    report = state.parent / "drift_report.json"
    report.write_text('{"total_events": 1}', encoding="utf-8")
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "drift_report.json").write_text('{"canary": "outside-root"}', encoding="utf-8")

    def swap():
        state.parent.rename(tmp_path / "moved")
        _symlink_or_skip(state.parent, outside)

    _swap_after_path_check(monkeypatch, report, swap)
    assert _read_drift_report(state) == {}


def test_state_db_swapped_for_outside_symlink_is_not_read(tmp_path: Path, monkeypatch):
    state = tmp_path / "app" / "state" / "state.db"
    outside = tmp_path / "outside.db"
    _write_state(state)
    _write_state(outside, total_cycles=999)

    def swap():
        state.unlink()
        _symlink_or_skip(state, outside)

    _swap_after_path_check(monkeypatch, state, swap)
    _assert_nothing_from_state(load_dashboard_data(state))


@pytest.mark.parametrize("replacement_is_symlink", [True, False])
def test_state_db_swapped_while_being_opened_is_discarded(
    tmp_path: Path, monkeypatch, replacement_is_symlink: bool
):
    import duckdb

    state = tmp_path / "app" / "state" / "state.db"
    outside = tmp_path / "outside.db"
    _write_state(state)
    _write_state(outside, total_cycles=999)
    real_connect = duckdb.connect

    def swap_then_connect(path, *args, **kwargs):
        if replacement_is_symlink:
            state.unlink()
            _symlink_or_skip(state, outside)
        else:
            outside.replace(state)
        return real_connect(path, *args, **kwargs)

    monkeypatch.setattr(duckdb, "connect", swap_then_connect)
    _assert_nothing_from_state(load_dashboard_data(state))


def test_operator_external_state_is_rendered_over_http(tmp_path: Path, monkeypatch):
    external = tmp_path / "service-data" / "state.db"
    _write_state(external)
    monkeypatch.setenv("STATE_PATH", str(external))
    server = create_server(repo_root=tmp_path / "repo", port=0, session_nonce="test-token")
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    try:
        with urlopen(f"http://{host}:{port}/?auth=test-token", timeout=5) as response:
            body = response.read().decode("utf-8")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
    assert '<h3>Total cycles</h3><div class="metric">120</div>' in body
    # The operator can see which file the numbers come from, without its directory.
    assert "Showing last 1 events from state.db" in body
    assert str(external.parent) not in body


@pytest.mark.parametrize("path", [
    "..\\outside.db", "state\\..\\..\\outside.db", "a/b/../../../../etc/passwd", "C:\\Windows\\System32\\cmd.exe",
    "", "   ", ".",
])
def test_traversal_variants_and_empty_paths_are_rejected(tmp_path: Path, monkeypatch, path):
    if path == "C:\\Windows\\System32\\cmd.exe" and sys.platform == "win32":
        pytest.skip("a drive path is a real absolute path on Windows")
    monkeypatch.delenv("STATE_PATH", raising=False)
    with pytest.raises(ValueError):
        resolve_trusted_state_path(path, repo_root=tmp_path)


def test_separator_variants_and_invalid_types(tmp_path: Path):
    expected = (tmp_path / "state" / "state.db").resolve()
    for variant in ("state\\state.db", "state//state.db", "state/\\state.db", " state/state.db "):
        assert resolve_trusted_state_path(variant, repo_root=tmp_path) == expected
    with pytest.raises(ValueError):
        resolve_trusted_state_path(12345, repo_root=tmp_path)  # type: ignore[arg-type]
    canary = "CANARY_TOKEN_987654321_SECRET"
    with pytest.raises(ValueError) as error:
        resolve_trusted_state_path(f"../../{canary}.db", repo_root=tmp_path)
    assert canary not in str(error.value)


@pytest.mark.parametrize("variable", ["MARKETOS_STATE_ROOT", "MARKETOS_ROOT"])
def test_root_override_environment_is_honoured(tmp_path: Path, monkeypatch, variable):
    monkeypatch.delenv("STATE_PATH", raising=False)
    monkeypatch.delenv("MARKETOS_STATE_ROOT", raising=False)
    monkeypatch.delenv("MARKETOS_ROOT", raising=False)
    monkeypatch.setenv(variable, str(tmp_path))
    assert resolve_trusted_state_path(None) == (tmp_path / "state" / "state.db").resolve()


def test_directory_and_missing_state_are_unavailable(tmp_path: Path):
    state = tmp_path / "state" / "state.db"
    state.parent.mkdir()
    _assert_nothing_from_state(load_dashboard_data(state))
    state.mkdir()
    _assert_nothing_from_state(load_dashboard_data(state))


# ── Read features the Streamlit view had ──────────────────────────────────────


def _write_report(path: Path, events: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('{"total_events": %d}' % events, encoding="utf-8")


def test_repository_root_drift_report_keeps_precedence_for_default_state(tmp_path: Path, monkeypatch):
    """state/drift_report.json is tracked in git, so a fresh root report must win."""
    monkeypatch.setenv("MARKETOS_STATE_ROOT", str(tmp_path))
    state = tmp_path / "state" / "state.db"
    _write_report(tmp_path / "state" / "drift_report.json", 5)
    assert load_dashboard_data(state)["drift"] == {"total_events": 5}
    _write_report(tmp_path / "drift_report.json", 77)
    assert load_dashboard_data(state)["drift"] == {"total_events": 77}


def test_external_state_prefers_its_own_drift_report(tmp_path: Path, monkeypatch):
    repo = tmp_path / "repo"
    monkeypatch.setenv("MARKETOS_STATE_ROOT", str(repo))
    state = tmp_path / "service" / "state.db"
    state.parent.mkdir()
    # The checkout's state/ report describes the checkout's own database.
    _write_report(repo / "state" / "drift_report.json", 1000)
    assert load_dashboard_data(state)["drift"] == {}
    _write_report(repo / "drift_report.json", 77)
    assert load_dashboard_data(state)["drift"] == {"total_events": 77}
    _write_report(state.parent / "drift_report.json", 5)
    assert load_dashboard_data(state)["drift"] == {"total_events": 5}


def test_every_event_window_step_is_selectable():
    rendered = render_dashboard({}, nonce="unused", window=150)
    for value in range(50, 501, 50):
        assert f'<option value="{value}"' in rendered
    assert '<option value="150" selected>' in rendered


def test_charts_show_scale_and_point_values():
    rows = [{"id": 7, "roas": 1.25}, {"id": 9, "roas": 3.5}]
    rendered = render_dashboard({"available": True, "rows": rows}, nonce="unused")
    assert "min 1.2500, max 3.5000, events 7 to 9" in rendered
    assert "<title>event 9: 3.5000</title>" in rendered
    assert "<title><script>" not in render_dashboard({"rows": [{"id": "<script>", "roas": 1}]}, nonce="unused")


def test_empty_states_say_what_to_do():
    assert "No state DB found" in render_dashboard({"available": False, "state_exists": False}, nonce="unused")
    assert "could not be read" in render_dashboard({"available": False, "state_exists": True}, nonce="unused")
    assert "Event log is empty" in render_dashboard({"available": True, "rows": []}, nonce="unused")
    unreadable = render_dashboard({"available": True, "rows": [], "events_readable": False}, nonce="unused")
    assert "Could not read event_log" in unreadable and "Event log is empty" not in unreadable
    empty = render_dashboard({}, nonce="unused")
    assert "scripts/drift_report.py" in empty
    assert "Conformal intervals not yet available" in empty


def test_headline_metrics_are_formatted():
    rendered = render_dashboard(
        {"meta": {"total_cycles": 12000, "capital": 50000.0, "detected_regime": "growth"}}, nonce="unused"
    )
    for value in (">12,000<", ">$50,000.00<", ">Growth<"):
        assert value in rendered


def test_cookie_is_renewed_so_an_open_dashboard_does_not_expire(tmp_path: Path):
    server = create_server(repo_root=tmp_path, port=0, session_nonce="test-token")
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    try:
        request = Request(f"http://{host}:{port}/", headers={"Cookie": "marketos_dashboard_nonce=test-token"})
        with urlopen(request, timeout=2) as response:
            assert "Max-Age=3600" in (response.headers["Set-Cookie"] or "")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_state_saved_by_the_orchestrator_serializer_is_displayed(tmp_path: Path):
    """The queries must match the real schema, not only a test fixture."""
    from backend.core.db_serializer import save
    from backend.core.state import SystemState

    system = SystemState()
    system.total_cycles = 3
    system.event_log.log_batch([{"roas": 2.0, "cost": 1.0, "revenue": 2.0, "env_regime": "growth", "env_trend": 0.2}])
    state = tmp_path / "state" / "state.db"
    save(system, str(state))
    data = load_dashboard_data(state)
    assert data["rows"][0]["roas"] == 2.0
    assert data["meta"]["total_cycles"] == 3

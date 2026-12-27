"""Operator-gated endpoint probes and URL credential stripping for the smoke scripts.

Every request goes to a throwaway loopback server; no external network.
"""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from scripts import deployment_smoke_check as smoke
from scripts.local_mvp_smoke import sanitize_smoke_report

GATED = ("/api/events/readiness", "/api/events/timeline", "/api/commerce-mvp/public-run")
TOKEN = "fixture-operator-token-value"


@pytest.fixture
def backend(monkeypatch):
    for name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        monkeypatch.delenv(name, raising=False)
    state = {"mode": "identity", "seen": []}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _reply(self, status, payload, headers=()):
            body = json.dumps(payload).encode()
            self.send_response(status)
            for name, value in headers:
                self.send_header(name, value)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _handle(self):
            self.rfile.read(int(self.headers.get("Content-Length") or 0))
            auth = self.headers.get("Authorization")
            path = self.path
            state["seen"].append((path, auth))
            if path == "/redirected":
                return self._reply(200, {"ok": True})
            if path not in GATED:
                return self._reply(200, {"ok": True})
            mode = state["mode"]
            if mode == "redirect" and path == "/api/events/readiness":
                return self._reply(302, {}, [("Location", "/redirected")])
            if mode == "open" or (mode != "reject" and auth == f"Bearer {TOKEN}"):
                return self._reply(200, {"status": "blocked", "echo": TOKEN, "read_only": True})
            if mode == "unconfigured":
                return self._reply(503, {"detail": {"code": "identity_provider_unavailable"}})
            if mode == "broken":
                return self._reply(503, {"detail": "upstream down"})
            code = "invalid_credentials" if auth else "missing_credentials"
            return self._reply(401, {"detail": {"code": code}})

        do_GET = do_POST = _handle

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    state["url"] = f"http://127.0.0.1:{server.server_address[1]}"
    yield state
    server.shutdown()
    server.server_close()


def _probe(backend, **environ):
    report = smoke.build_report(environ=environ, backend_url=backend["url"])
    results = {item["endpoint"]: item for item in report["backend_endpoints"]}
    check = next(item for item in report["checks"] if item["name"] == "operator_endpoints")
    return report, results, check


@pytest.mark.parametrize("mode", ["identity", "unconfigured"])
def test_identity_refusal_without_token_is_gated_not_verified(backend, mode):
    backend["mode"] = mode
    report, results, check = _probe(backend)
    assert [results[path]["status"] for path in GATED] == ["gated"] * 3
    assert check["status"] == "gated"
    assert results["/health"]["status"] == "passed"
    assert all(auth is None for _, auth in backend["seen"])
    # The only thing left incomplete is the empty test environment.
    assert not any(item["status"] == "failed" for item in results.values())
    assert any("MARKETOS_OPERATOR_TOKEN" in action for action in report["next_actions"])


def test_token_is_sent_only_to_gated_endpoints_and_never_printed(backend):
    report, results, check = _probe(backend, MARKETOS_OPERATOR_TOKEN=TOKEN)
    assert check["status"] == "passed"
    assert [results[path]["status"] for path in GATED] == ["passed"] * 3
    assert {path: auth for path, auth in backend["seen"]} == {
        "/health": None,
        "/ready": None,
        **{path: f"Bearer {TOKEN}" for path in GATED},
    }
    assert TOKEN not in json.dumps(report)
    assert TOKEN not in smoke.markdown_report(report)


@pytest.mark.parametrize(
    ("mode", "environ"),
    [("reject", {"MARKETOS_OPERATOR_TOKEN": TOKEN}), ("open", {}), ("broken", {})],
)
def test_unexpected_operator_answers_fail(backend, mode, environ):
    backend["mode"] = mode
    report, results, check = _probe(backend, **environ)
    assert [results[path]["status"] for path in GATED] == ["failed"] * 3
    assert check["status"] == "failed"
    assert report["status"] != "passed"
    assert TOKEN not in json.dumps(report)


def test_token_does_not_follow_a_redirect(backend):
    backend["mode"] = "redirect"
    _probe(backend, MARKETOS_OPERATOR_TOKEN=TOKEN)
    assert ("/redirected", None) in backend["seen"]


@pytest.mark.parametrize(
    ("url", "allowed"),
    [
        ("https://api.example.test", True),
        ("http://127.0.0.1:8000", True),
        ("http://localhost:8000", True),
        ("http://api.example.test", False),
        ("ftp://127.0.0.1", False),
    ],
)
def test_token_requires_https_or_loopback(url, allowed):
    assert smoke._may_send_token(url) is allowed


@pytest.mark.parametrize(
    "value",
    [
        "https://user:pa@ssw0rd-tail@host.test/path",
        "https://first.test,https://user:pa@ssw0rd-tail@host.test/path",
    ],
)
def test_url_credentials_containing_at_sign_are_fully_stripped(value):
    for clean in (smoke._safe_url_value(value), sanitize_smoke_report(f"warning: {value}", secret_values=())):
        assert "ssw0rd" not in clean and "user" not in clean
        assert "host.test/path" in clean


@pytest.mark.parametrize("prefix", ["", "failed to load "])
def test_tokens_inside_url_strings_are_redacted(prefix):
    stripe = "sk_" + "live_syntheticfixture000"
    github = "gh" + "p_" + "a" * 36
    for value in (
        f"{prefix}https://supplier.test/feed/{stripe}/{github}",
        f"{prefix}https://a.test/ok and https://user:pw@b.test/{stripe}?session=abc",
    ):
        clean = sanitize_smoke_report(value, secret_values=())
        assert stripe not in clean and github not in clean
        assert "user:pw" not in clean and "session=abc" not in clean
        assert "[redacted]" in clean

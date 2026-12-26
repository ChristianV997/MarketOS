"""Synthetic regression tests for independent, server-scoped live streams."""
from __future__ import annotations

import asyncio
import importlib
import json
import sys
from types import SimpleNamespace

import pytest

import api.ws as api_ws
from backend.identity.http import get_token_verifier, get_workspace_repository
from backend.identity.principal import VerifiedPrincipal
from backend.identity.roles import CLIENT_VIEWER, INTERNAL_OPERATOR
from backend.identity.workspaces import WorkspaceAccess
from backend.ws.stream import WebSocketStream

broker_module = importlib.import_module("backend.pubsub.broker")
ISSUER = "https://issuer.fixture"
A = VerifiedPrincipal(ISSUER, "operator-a")
B = VerifiedPrincipal(ISSUER, "operator-b")
VIEWER = VerifiedPrincipal(ISSUER, "viewer")


def access(principal, workspace, role=INTERNAL_OPERATOR):
    return WorkspaceAccess(principal.issuer, principal.subject, workspace, "internal", workspace, role)


ACCESS_A = access(A, "workspace-a")
ACCESS_B = access(B, "workspace-b")
MEMBERS = (ACCESS_A, ACCESS_B, access(VIEWER, "workspace-a", CLIENT_VIEWER))


class Verifier:
    def verify(self, token):
        return {"a": A, "b": B, "viewer": VIEWER}[token]


class Repository:
    def memberships_for(self, principal):
        return tuple(m for m in MEMBERS if (m.issuer, m.subject) == (principal.issuer, principal.subject))


class Socket:
    def __init__(self, token):
        self.app = SimpleNamespace(dependency_overrides={
            get_token_verifier: Verifier, get_workspace_repository: Repository,
        })
        self.headers = {"sec-websocket-protocol": f"{api_ws.EVENTS_PROTOCOL}, bearer.{token}"}
        self.accepted = asyncio.Event()
        self.stop = asyncio.Event()
        self.frames = []
        self.closes = []

    async def accept(self, subprotocol=None):
        assert subprotocol == api_ws.EVENTS_PROTOCOL
        self.accepted.set()

    async def receive(self):
        await self.stop.wait()
        return {"type": "websocket.disconnect", "code": 1000}

    async def send_text(self, value):
        self.frames.append(json.loads(value))

    async def close(self, code):
        self.closes.append(code)
        self.stop.set()


@pytest.fixture
def broker(monkeypatch):
    instance = broker_module.PubSubBroker()
    monkeypatch.setattr(broker_module, "broker", instance)
    monkeypatch.setattr(api_ws, "ws_stream", WebSocketStream(heartbeat_s=1000, idle_sleep_s=0.001))
    # Keep the test entirely in memory; do not touch the runtime replay store.
    monkeypatch.setitem(sys.modules, "core.stream", SimpleNamespace(publish=lambda _: None))
    store = importlib.import_module("backend.runtime.replay_store").runtime_replay_store
    monkeypatch.setattr(store, "append", lambda _: None)
    return instance


async def wait_frames(sockets, counts):
    async def ready():
        while any(len(s.frames) < n for s, n in zip(sockets, counts)):
            await asyncio.sleep(0.001)
    await asyncio.wait_for(ready(), timeout=5)


def test_simultaneous_authenticated_sessions_do_not_cross_consume_or_trust_payload(broker):
    async def scenario():
        broker.publish("fixture", {"label": "before-connect"}, workspace_access=ACCESS_A)
        sockets = [Socket("a"), Socket("a"), Socket("b")]
        tasks = [asyncio.create_task(api_ws.event_stream(s)) for s in sockets]
        try:
            await asyncio.wait_for(asyncio.gather(*(s.accepted.wait() for s in sockets)), 5)
            broker.publish("fixture", {"label": "untrusted", "workspace_id": "workspace-b"})
            broker.publish("fixture", {"label": "a1", "workspace_id": "workspace-b"}, workspace_access=ACCESS_A)
            broker.publish("fixture", {"label": "b1"}, workspace_access=ACCESS_B)
            broker.publish("fixture", {"label": "a2"}, workspace_access=ACCESS_A)
            await wait_frames(sockets, [2, 2, 1])
            await asyncio.sleep(0.02)
            assert [[f["label"] for f in s.frames] for s in sockets] == [["a1", "a2"], ["a1", "a2"], ["b1"]]
            assert all(f["workspace_id"] == "workspace-a" for s in sockets[:2] for f in s.frames)
            assert sockets[2].frames[0]["workspace_id"] == "workspace-b"
            # Legacy consumers still see their own queue; sockets never drain it.
            assert len(broker.consume()) == 5
        finally:
            for s in sockets:
                s.stop.set()
            await asyncio.wait_for(asyncio.gather(*tasks), 5)
        assert not broker._workspace_subscriptions

    asyncio.run(scenario())


@pytest.mark.parametrize("token", ["viewer", "unknown"])
def test_denied_identity_never_subscribes(broker, token):
    async def scenario():
        s = Socket(token)
        await api_ws.event_stream(s)
        assert s.closes == [1008]
        assert not s.accepted.is_set() and not s.frames
        assert not broker._workspace_subscriptions

    asyncio.run(scenario())


def test_invalid_access_and_slow_subscriber_fail_closed(broker):
    with pytest.raises(ValueError):
        broker.publish("fixture", {}, workspace_access={"workspace_id": "workspace-a"})
    with pytest.raises(ValueError):
        broker.subscribe_workspace(access(A, "../invalid"))
    sid, sub = broker.subscribe_workspace(ACCESS_A, capacity=1)
    broker.publish("fixture", {"label": "first"}, workspace_access=ACCESS_A)
    broker.publish("fixture", {"label": "second"}, workspace_access=ACCESS_A)
    assert sub.overflow.is_set()
    broker.unsubscribe_workspace(sid)
    assert not broker._workspace_subscriptions

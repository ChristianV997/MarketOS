"""Synthetic regression for #475: independent delivery and server attribution."""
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
from backend.pubsub.broker import LiveSubscription, LiveSubscriptionOverflow, PubSubBroker
from backend.ws.stream import WebSocketStream

ISSUER = "https://issuer.fixture"


def access(subject, workspace, role=INTERNAL_OPERATOR):
    return WorkspaceAccess(ISSUER, subject, workspace, "internal", "fixture", role)


class Verifier:
    def verify(self, token):
        if token not in ("a", "b", "viewer"):
            raise ValueError("unknown fixture")
        return VerifiedPrincipal(ISSUER, token)


class Repository:
    def memberships_for(self, principal):
        return [
            m for m in (
                access("a", "ws-a"),
                access("b", "ws-b"),
                access("viewer", "ws-a", CLIENT_VIEWER),
            )
            if m.subject == principal.subject and m.issuer == principal.issuer
        ]


class Socket:
    def __init__(self, token):
        self.headers = {"sec-websocket-protocol": f"{api_ws.EVENTS_PROTOCOL}, bearer.{token}"}
        self.query_params = {"workspace_id": "ws-b"}
        self.app = SimpleNamespace(dependency_overrides={
            get_token_verifier: Verifier,
            get_workspace_repository: Repository,
        })
        self.accepted = asyncio.Event()
        self.incoming = asyncio.Queue()
        self.sent = asyncio.Queue()
        self.closed = []

    async def accept(self, subprotocol=None):
        assert subprotocol == api_ws.EVENTS_PROTOCOL
        self.accepted.set()

    async def close(self, code):
        self.closed.append(code)

    async def send_text(self, text):
        await self.sent.put(json.loads(text))

    async def receive(self):
        return await self.incoming.get()


@pytest.fixture
def broker(monkeypatch):
    # No Redis, filesystem replay store or network is touched by publish.
    instance = PubSubBroker()
    module = importlib.import_module("backend.pubsub.broker")
    monkeypatch.setattr(module, "broker", instance)
    monkeypatch.setitem(sys.modules, "core.stream", SimpleNamespace(publish=lambda _: None))
    monkeypatch.setitem(sys.modules, "backend.runtime.replay_store", SimpleNamespace(
        runtime_replay_store=SimpleNamespace(append=lambda _: None),
    ))
    monkeypatch.setattr(api_ws, "ws_stream", WebSocketStream(heartbeat_s=60, idle_sleep_s=0.001))
    return instance


def test_concurrent_authorized_sockets_do_not_consume_each_others_events(broker):
    async def scenario():
        sockets = [Socket("a"), Socket("b"), Socket("a")]
        tasks = [asyncio.create_task(api_ws.event_stream(ws)) for ws in sockets]
        try:
            await asyncio.wait_for(asyncio.gather(*(ws.accepted.wait() for ws in sockets)), 3)
            # A payload selector alone is not authority; even a conflicting selector
            # on a scoped event cannot change its destination or wire attribution.
            broker.publish("fixture", {"workspace_id": "ws-a", "marker": "unscoped"})
            broker.publish("fixture", {"workspace_id": "ws-a", "marker": "b1"},
                           workspace_access=access("b", "ws-b"))
            broker.publish("fixture", {"marker": "a1"}, workspace_access=access("a", "ws-a"))
            broker.publish("fixture", {"marker": "b2"}, workspace_access=access("b", "ws-b"))
            frames = [
                [await asyncio.wait_for(ws.sent.get(), 3) for _ in range(count)]
                for ws, count in zip(sockets, (1, 2, 1))
            ]
            assert [[f["marker"] for f in group] for group in frames] == [["a1"], ["b1", "b2"], ["a1"]]
            assert [[f["workspace_id"] for f in group] for group in frames] == [
                ["ws-a"], ["ws-b", "ws-b"], ["ws-a"],
            ]
            assert all(ws.sent.empty() for ws in sockets)
        finally:
            for ws in sockets:
                await ws.incoming.put({"type": "websocket.disconnect"})
            await asyncio.wait_for(asyncio.gather(*tasks), 3)
        assert not broker._live_subscriptions

    asyncio.run(scenario())


def test_denied_identity_never_subscribes(broker):
    async def scenario():
        for token in ("viewer", "unknown"):
            ws = Socket(token)
            await asyncio.wait_for(api_ws.event_stream(ws), 3)
            assert ws.closed == [1008]
            assert not ws.accepted.is_set()
            assert not broker._live_subscriptions

    asyncio.run(scenario())


def test_scoped_events_never_reach_legacy_sinks(broker, monkeypatch):
    legacy = []
    monkeypatch.setattr(sys.modules["core.stream"], "publish", legacy.append)
    monkeypatch.setattr(sys.modules["backend.runtime.replay_store"].runtime_replay_store, "append", legacy.append)
    broker.subscribe(legacy.append)
    subscription = broker.subscribe_live(access("a", "ws-a"))
    try:
        broker.publish("fixture", {"workspace_id": "ws-b"}, workspace_access=access("a", "ws-a"))
        event, = subscription.drain()
        assert event.workspace_id == event.payload["workspace_id"] == "ws-a"
        assert broker.consume() == []
        assert len(broker.replay) == 0
        assert legacy == []
    finally:
        broker.unsubscribe_live(subscription)


@pytest.mark.parametrize("invalid", ["ws-a", {"workspace_id": "ws-a"}, access("a", "../bad")])
def test_publish_and_subscribe_reject_non_membership_scope(broker, invalid):
    with pytest.raises(ValueError):
        broker.subscribe_live(invalid)
    with pytest.raises(ValueError):
        broker.publish("fixture", {}, workspace_access=invalid)


def test_slow_subscription_overflows_without_affecting_other_buffers():
    slow = LiveSubscription("ws-a", capacity=1)
    fast = LiveSubscription("ws-a", capacity=2)
    from backend.pubsub.broker import EventEnvelope

    for i in range(2):
        env = EventEnvelope(str(i), "fixture", 0, "fixture", {}, workspace_id="ws-a")
        slow._push(env)
        fast._push(env)
    with pytest.raises(LiveSubscriptionOverflow):
        slow.drain()
    assert [env.event_id for env in fast.drain()] == ["0", "1"]


def test_overflow_closes_socket_and_releases_subscription(broker):
    async def scenario():
        ws = Socket("a")
        task = asyncio.create_task(api_ws.event_stream(ws))
        await asyncio.wait_for(ws.accepted.wait(), 3)
        subscription, = broker._live_subscriptions
        subscription._capacity = 1
        for _ in range(2):
            broker.publish("fixture", {}, workspace_access=access("a", "ws-a"))
        await asyncio.wait_for(task, 3)
        assert ws.closed == [1013]
        assert not broker._live_subscriptions

    asyncio.run(scenario())


# -- internal system events ---------------------------------------------------

def test_system_events_reach_only_internal_operator_workspaces(broker):
    client = WorkspaceAccess(ISSUER, "c", "ws-client", "client_service", "fixture", INTERNAL_OPERATOR)
    operator_sub = broker.subscribe_live(access("a", "ws-a"))
    client_sub = broker.subscribe_live(client)

    broker.publish("fixture", {"marker": "unscoped"})
    broker.publish("fixture", {"marker": "payload-flag", "system": True, "system_event": True})
    broker.publish("fixture", {"marker": "foreign"}, workspace_access=access("b", "ws-b"))
    broker.publish("fixture", {"marker": "system"}, system_event=True)

    assert [env.payload["marker"] for env in operator_sub.drain()] == ["system"]
    assert client_sub.drain() == []


def test_system_event_cannot_also_be_workspace_scoped(broker):
    with pytest.raises(ValueError):
        broker.publish("fixture", {}, workspace_access=access("a", "ws-a"), system_event=True)


def test_authorized_socket_receives_task_inventory_without_workspace_or_env_metadata(broker, monkeypatch):
    from backend.runtime import task_inventory

    registry = task_inventory.TaskRegistry()
    registry.register(
        "static_task", kind="loop", description="static", module="m",
        env_required="FIXTURE_SECRET_ENV", workspace="ws-client-fixture", path="/fixture/state.db",
    )
    registry.heartbeat("dynamic-client-name", status="ok")
    registry.heartbeat("static_task", status="client@example.test")
    monkeypatch.setattr(task_inventory, "task_registry", registry)

    async def scenario():
        ws = Socket("a")
        task = asyncio.create_task(api_ws.event_stream(ws))
        try:
            await asyncio.wait_for(ws.accepted.wait(), 3)
            task_inventory.publish_task_inventory()
            frame = await asyncio.wait_for(ws.sent.get(), 3)
        finally:
            await ws.incoming.put({"type": "websocket.disconnect"})
            await asyncio.wait_for(task, 3)
        return frame

    frame = asyncio.run(scenario())
    assert frame["type"] == "task_inventory"
    assert [t["name"] for t in frame["tasks"]] == ["static_task"]
    assert frame["tasks"][0]["last_status"] == "unknown"
    assert frame["summary"]["total"] == 1
    text = json.dumps(frame)
    for leak in ("ws-client-fixture", "FIXTURE_SECRET_ENV", "/fixture/state.db", "dynamic-client-name",
                 "client@example.test", "workspace"):
        assert leak not in text


def test_operator_receives_ticks_but_never_the_snapshot(broker):
    from backend.runtime.state import RuntimeSnapshot

    client = WorkspaceAccess(ISSUER, "c", "ws-client", "client_service", "fixture", INTERNAL_OPERATOR)
    operator_sub = broker.subscribe_live(access("a", "ws-a"))
    client_sub = broker.subscribe_live(client)

    broker.emit_snapshot(RuntimeSnapshot(capital=912.0, top_signals=[{"product": "secret"}]))
    broker.emit_tick("RESEARCH", avg_roas=1.7, capital=912.0, win_rate=0.5, signal_count=3, source="api")

    tick, = operator_sub.drain()
    assert set(tick.payload) == {
        "type", "phase", "avg_roas", "capital", "win_rate", "signal_count", "ts",
        "source", "sequence_id", "replay_hash",
    }
    assert client_sub.drain() == []

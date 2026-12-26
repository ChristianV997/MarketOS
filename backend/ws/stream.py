"""backend.ws.stream — workspace-scoped WebSocket stream.

Delivery is scoped to the server-resolved workspace of each connection:

- Replay is not offered to scoped sessions. The replay stores are global and cannot
  yet filter by workspace, so reading them would expose other workspaces' events.
- Each session has its own bounded subscription. Only independently attributed
  envelopes are routed; payload workspace fields never confer authority.
- Internal operator sessions also receive envelopes the server publisher marked as
  system events. Every other unscoped envelope is dropped.
- A missing or malformed scope is refused with 1008 before ``accept()``.

Heartbeat frames carry only a timestamp and are sent to every accepted session.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from contextlib import suppress
from typing import Any

from backend.identity.repository import OWNER_TYPE
from backend.pubsub.broker import LiveSubscriptionOverflow, workspace_id_from_access

_log = logging.getLogger(__name__)

_HEARTBEAT_S = 30.0
_IDLE_SLEEP_S = 0.1
_POLICY_VIOLATION = 1008


async def _wait_for_disconnect(ws: Any) -> None:
    while True:
        message = await ws.receive()
        if message["type"] == "websocket.disconnect":
            return


class WebSocketStream:
    """One WebSocket session, delivering only envelopes in its workspace scope."""

    def __init__(
        self,
        heartbeat_s: float = _HEARTBEAT_S,
        idle_sleep_s: float = _IDLE_SLEEP_S,
    ):
        self._heartbeat_s = heartbeat_s
        self._idle_sleep_s = idle_sleep_s

    async def handle(self, ws: Any, *, subprotocol: str | None = None, access: Any = None) -> None:
        """Accept a scoped session and stream its workspace's live events until disconnect.

        ``access`` must be the ``WorkspaceAccess`` the server resolved for the verified
        principal. Anything else is refused with 1008 before ``accept()``. No client
        value is read here: the workspace comes only from ``access``.
        """
        try:
            scope = workspace_id_from_access(access)
        except ValueError:
            await ws.close(code=_POLICY_VIOLATION)
            return

        from backend.pubsub.broker import broker

        subscription = broker.subscribe_live(access)
        disconnected = None
        try:
            await ws.accept(subprotocol=subprotocol)
            disconnected = asyncio.create_task(_wait_for_disconnect(ws))
            last_hb = time.monotonic()
            while not disconnected.done():
                try:
                    envelopes = subscription.drain()
                except LiveSubscriptionOverflow:
                    await ws.close(code=1013)
                    return

                for env in envelopes:
                    # Defense in depth: never consult payload for attribution.
                    system_frame = (
                        env.workspace_id is None
                        and getattr(env, "system", False) is True
                        and access.workspace_type == OWNER_TYPE
                    )
                    if env.workspace_id == scope or system_frame:
                        await ws.send_text(env.envelope_json())

                now = time.monotonic()
                if now - last_hb >= self._heartbeat_s:
                    await ws.send_text(json.dumps({
                        "type": "heartbeat",
                        "ts": time.time(),
                    }))
                    last_hb = now

                if not envelopes:
                    await asyncio.wait({disconnected}, timeout=self._idle_sleep_s)
        except Exception as exc:
            _log.debug("ws_session_ended error_type=%s", type(exc).__name__)
        finally:
            broker.unsubscribe_live(subscription)
            if disconnected is not None:
                disconnected.cancel()
                with suppress(asyncio.CancelledError, Exception):
                    await disconnected


ws_stream = WebSocketStream()

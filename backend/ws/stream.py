"""backend.ws.stream — workspace-scoped WebSocket stream.

Delivery is scoped to the server-resolved workspace of each connection:

- Replay is not offered to scoped sessions. The replay stores are global and cannot
  yet filter by workspace, so reading them would expose other workspaces' events.
- Each session owns a bounded subscription. Only explicitly server-scoped
  publications enter it; payload workspace tags are not authority.
- A missing or malformed scope is refused with 1008 before ``accept()``.

Heartbeat frames carry only a timestamp and are sent to every accepted session.
"""
from __future__ import annotations

import asyncio
import json
import logging
import queue
import time
from typing import Any

from backend.identity.workspaces import server_workspace_id

_log = logging.getLogger(__name__)

_HEARTBEAT_S = 30.0
_IDLE_SLEEP_S = 0.1
_POLICY_VIOLATION = 1008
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
        scope = server_workspace_id(access)
        if scope is None:
            await ws.close(code=_POLICY_VIOLATION)
            return

        from backend.pubsub.broker import broker

        subscription_id, subscription = broker.subscribe_workspace(access)
        disconnected = None
        try:
            await ws.accept(subprotocol=subprotocol)
            disconnected = asyncio.create_task(ws.receive())
            last_hb = time.time()
            while not disconnected.done():
                if subscription.overflow.is_set():
                    await ws.close(code=1013)
                    return
                for _ in range(256):
                    try:
                        env = subscription.pending.get_nowait()
                    except queue.Empty:
                        break
                    if env.workspace_id == scope:
                        await ws.send_text(env.envelope_json())

                now = time.time()
                if now - last_hb >= self._heartbeat_s:
                    await ws.send_text(json.dumps({"type": "heartbeat", "ts": now}))
                    last_hb = now
                await asyncio.wait({disconnected}, timeout=self._idle_sleep_s)
            if disconnected.result().get("type") != "websocket.disconnect":
                await ws.close(code=_POLICY_VIOLATION)
        except Exception:
            _log.debug("ws_session_ended", exc_info=True)
        finally:
            broker.unsubscribe_workspace(subscription_id)
            if disconnected is not None:
                disconnected.cancel()
                await asyncio.gather(disconnected, return_exceptions=True)


ws_stream = WebSocketStream()

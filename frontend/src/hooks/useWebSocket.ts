import { useCallback, useEffect, useRef, useState } from "react";
import { resolveSocketUrl } from "../lib/apiBase.ts";
import { onAuthTokenProviderChange, readAuthToken } from "../lib/authToken.ts";
import type { RuntimeEnvelope, WsEvent } from "../types";

// The backend route is `/ws` (api/ws.py). A browser cannot set Authorization on
// a WebSocket handshake, so the token travels as a subprotocol and only when one
// exists; the server refuses every connection without it.
const EVENTS_PROTOCOL = "marketos.events.v1";

export type LiveStatus = "connecting" | "live" | "reconnecting" | "signed_out" | "unavailable";

export const LIVE_STATUS_LABEL: Record<LiveStatus, string> = {
  connecting: "connecting",
  live: "live",
  reconnecting: "reconnecting",
  signed_out: "not signed in",
  unavailable: "unavailable",
};

const RECONNECT_MS = [1000, 2000, 4000, 8000, 16000];
const MAX_RECONNECT_ATTEMPTS = RECONNECT_MS.length;
const FLUSH_MS = 50;
const MAX_BATCH = 32;

function normalizeEvent(data: RuntimeEnvelope): WsEvent {
  if (data.payload && typeof data.payload === "object") {
    return {
      ...data.payload,
      event_id: data.event_id,
      replay_hash: data.replay_hash,
      sequence_id: data.sequence_id,
      source: data.source,
      event_version: data.event_version,
      correlation_id: data.correlation_id,
      type: String(data.type),
      ts: Number(data.ts ?? Date.now() / 1000),
    } as WsEvent;
  }

  return data as WsEvent;
}

export function useWebSocket(onMessage: (e: WsEvent) => void) {
  const [status, setStatus] = useState<LiveStatus>("connecting");
  const wsRef = useRef<WebSocket | null>(null);
  const attemptsRef = useRef(0);
  const queueRef = useRef<WsEvent[]>([]);
  const flushTimerRef = useRef<number | null>(null);
  const reconnectTimerRef = useRef<number | null>(null);
  const activeRef = useRef(true);
  const generationRef = useRef(0);
  const onMessageRef = useRef(onMessage);
  onMessageRef.current = onMessage;

  const clearReconnectTimer = useCallback(() => {
    if (reconnectTimerRef.current !== null) {
      window.clearTimeout(reconnectTimerRef.current);
      reconnectTimerRef.current = null;
    }
  }, []);

  const clearQueuedEvents = useCallback(() => {
    queueRef.current = [];
    if (flushTimerRef.current !== null) {
      window.clearTimeout(flushTimerRef.current);
      flushTimerRef.current = null;
    }
  }, []);

  const flushQueue = useCallback(() => {
    const queued = queueRef.current.splice(0, MAX_BATCH);

    if (!queued.length) {
      return;
    }

    queued.sort((a, b) => {
      const sa = typeof (a as RuntimeEnvelope).sequence_id === "number"
        ? Number((a as RuntimeEnvelope).sequence_id)
        : Number.MAX_SAFE_INTEGER;

      const sb = typeof (b as RuntimeEnvelope).sequence_id === "number"
        ? Number((b as RuntimeEnvelope).sequence_id)
        : Number.MAX_SAFE_INTEGER;

      return sa - sb;
    });

    for (const event of queued) {
      onMessageRef.current(event);
    }
  }, []);

  const scheduleFlush = useCallback(() => {
    if (flushTimerRef.current !== null) {
      return;
    }

    flushTimerRef.current = window.setTimeout(() => {
      flushTimerRef.current = null;
      flushQueue();
    }, FLUSH_MS);
  }, [flushQueue]);

  const connect = useCallback(async () => {
    if (!activeRef.current || wsRef.current?.readyState === WebSocket.OPEN) {
      return;
    }

    clearReconnectTimer();
    const generation = ++generationRef.current;
    const token = await readAuthToken();
    if (!activeRef.current) {
      return;
    }
    // A newer connect or a sign out happened while waiting for the token.
    if (generation !== generationRef.current) {
      return;
    }
    if (!token) {
      setStatus("signed_out");
      return;
    }

    let ws: WebSocket;
    try {
      ws = new WebSocket(resolveSocketUrl("/ws", location.href), [EVENTS_PROTOCOL, `bearer.${token}`]);
    } catch {
      // The browser's error text quotes the protocol list, so it is dropped.
      setStatus("unavailable");
      return;
    }
    wsRef.current = ws;

    ws.onopen = () => {
      if (!activeRef.current || wsRef.current !== ws) {
        return;
      }
      setStatus("live");
      attemptsRef.current = 0;
    };

    ws.onmessage = (ev) => {
      if (!activeRef.current || wsRef.current !== ws) {
        return;
      }
      try {
        const raw = JSON.parse(ev.data) as RuntimeEnvelope;
        queueRef.current.push(normalizeEvent(raw));
        scheduleFlush();
      } catch {
        // malformed frames are ignored to preserve runtime continuity
      }
    };

    ws.onclose = (event) => {
      if (!activeRef.current || wsRef.current !== ws) {
        return;
      }
      wsRef.current = null;
      // 1008 is the server's policy refusal; asking again cannot succeed.
      if (event.code === 1008 || attemptsRef.current >= MAX_RECONNECT_ATTEMPTS) {
        setStatus("unavailable");
        return;
      }
      setStatus("reconnecting");
      const delay = RECONNECT_MS[attemptsRef.current];
      attemptsRef.current += 1;
      clearReconnectTimer();
      reconnectTimerRef.current = window.setTimeout(() => {
        reconnectTimerRef.current = null;
        void connect();
      }, delay);
    };

    ws.onerror = () => ws.close();
  }, [clearReconnectTimer, scheduleFlush]);

  // Drops the socket, buffered frames, and any pending attempt without reporting a close.
  const disconnect = useCallback(() => {
    generationRef.current += 1;
    clearReconnectTimer();
    clearQueuedEvents();
    const ws = wsRef.current;
    wsRef.current = null;
    ws?.close();
  }, [clearReconnectTimer, clearQueuedEvents]);

  useEffect(() => {
    activeRef.current = true;
    attemptsRef.current = 0;

    void connect();
    const unsubscribe = onAuthTokenProviderChange(() => {
      disconnect();
      attemptsRef.current = 0;
      setStatus("connecting");
      void connect();
    });

    return () => {
      activeRef.current = false;
      unsubscribe();
      disconnect();
      if (flushTimerRef.current !== null) {
        window.clearTimeout(flushTimerRef.current);
        flushTimerRef.current = null;
      }
    };
  }, [connect, disconnect]);

  useEffect(() => {
    const interval = window.setInterval(() => {
      flushQueue();
    }, FLUSH_MS);

    return () => window.clearInterval(interval);
  }, [flushQueue]);

  return { connected: status === "live", status };
}

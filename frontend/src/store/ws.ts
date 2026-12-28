import { create } from "zustand";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyData = any;

interface WsState {
  snapshot: AnyData | null;
  capitalHistory: [number, number][];
  roasHistory: [number, number][];
  lastWorker: string | null;
  lastWorkerStatus: string | null;
  taskInventory: AnyData | null;
  handleMessage: (msg: AnyData) => void;
  reset: () => void;
}

export const useWsStore = create<WsState>((set) => ({
  snapshot: null,
  capitalHistory: [],
  roasHistory: [],
  lastWorker: null,
  lastWorkerStatus: null,
  taskInventory: null,

  reset: () =>
    set({
      snapshot: null,
      capitalHistory: [],
      roasHistory: [],
      lastWorker: null,
      lastWorkerStatus: null,
      taskInventory: null,
    }),

  handleMessage: (msg) =>
    set((s) => {
      // /ws sends flat envelopes: the event's fields sit beside `type`.
      const data = msg.data ?? msg;
      switch (msg.type) {
        case "snapshot":
          return { snapshot: data };
        case "tick": {
          const ts = Date.now();
          const capital = data.capital ?? 0;
          const roas    = data.avg_roas ?? 0;
          return {
            capitalHistory: [...s.capitalHistory.slice(-199), [ts, capital]] as [number, number][],
            roasHistory:    [...s.roasHistory.slice(-199),    [ts, roas]]    as [number, number][],
          };
        }
        case "worker":
          return {
            lastWorker: data.worker ?? data.worker_id ?? data.name ?? data.phase ?? "worker",
            lastWorkerStatus: data.status ?? null,
          };
        case "task_inventory":
          return { taskInventory: data };
        default:
          return {};
      }
    }),
}));

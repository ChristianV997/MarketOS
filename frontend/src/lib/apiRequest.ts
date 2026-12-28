/**
 * The one request helper for the MarketOS API: resolves the configured base,
 * attaches the bearer token when there is one, and words failures honestly.
 */
import { joinApiPath, resolveApiBaseUrl } from "./apiBase.ts";
import { readAuthToken } from "./authToken.ts";

const REFUSALS: Record<number, string> = {
  401: "not signed in",
  403: "not permitted",
  503: "service unavailable",
};

export function describeStatus(status: number): string {
  return REFUSALS[status] ? `${status}, ${REFUSALS[status]}` : String(status);
}

export class ApiRequestError extends Error {
  status: number;
  constructor(status: number, path: string, message = `${describeStatus(status)}: ${path}`) {
    super(message);
    this.name = "ApiRequestError";
    this.status = status;
  }
}

/** True when the server refused the caller (or cannot verify callers), so retrying is pointless. */
export function isAccessRefusal(error: unknown): boolean {
  return error instanceof ApiRequestError && error.status in REFUSALS;
}

const UNAVAILABLE_POLL_MS = 60_000;

/**
 * A `refetchInterval` that does not keep asking a server that refused. 401 and 403
 * stop the polling; opening the screen again or changing session asks once more.
 * 503 can clear by itself (a server starting up), so it is asked again, slowly.
 */
export function pollEvery(ms: number) {
  return ({ state: { error } }: { state: { error: unknown } }): number | false => {
    if (!isAccessRefusal(error)) return ms;
    return (error as ApiRequestError).status === 503 ? Math.max(ms, UNAVAILABLE_POLL_MS) : false;
  };
}

/** Text for an operator control whose request failed. Never claims the action ran. */
export function describeActionFailure(error: unknown): string {
  if (!(error instanceof ApiRequestError)) {
    return "No response from the server. The action was not confirmed.";
  }
  const reason = REFUSALS[error.status];
  return reason
    ? `${reason[0].toUpperCase()}${reason.slice(1)} (HTTP ${error.status}). The action did not happen.`
    : `Request failed (HTTP ${error.status}). The action was not confirmed.`;
}

/** A read with no answer after this long is a failure, not a screen that loads for ever. */
export const READ_TIMEOUT_MS = 30_000;

/**
 * True for a read that hit the time limit. It has already kept the screen
 * waiting, so it is not tried again straight away; a polling screen asks again.
 */
export function isReadTimeout(error: unknown): boolean {
  return (error as { name?: unknown } | null)?.name === "TimeoutError";
}

/**
 * A polling read's signal: the caller's cancel plus the time limit. Reads only,
 * because giving up on an action would not stop it running.
 */
export function readSignal(cancel?: AbortSignal): AbortSignal | undefined {
  if (typeof AbortSignal.any !== "function") return cancel;
  const timeout = AbortSignal.timeout(READ_TIMEOUT_MS);
  return cancel ? AbortSignal.any([cancel, timeout]) : timeout;
}

/** `path` is always relative to the API base, so the token cannot reach another host. */
export async function apiFetch(path: string, init: RequestInit = {}): Promise<Response> {
  if (!/^\/(?![/\\])/.test(path)) throw new Error("API path must start with a single '/'");
  const token = await readAuthToken();
  const headers = new Headers(init.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  return fetch(joinApiPath(resolveApiBaseUrl(), path), {
    ...init,
    headers,
    ...(token ? { redirect: "error" as const } : {}),
  });
}

export async function apiJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await apiFetch(path, init);
  if (!response.ok) throw new ApiRequestError(response.status, path);
  return (await response.json()) as T;
}

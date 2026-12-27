/** Shared API base URL resolution for frontend HTTP clients (#213 authority). */

export function resolveApiBaseUrl(): string {
  const env = (import.meta as ImportMeta & { env?: Record<string, string | undefined> }).env ?? {};
  const base = env.VITE_API_BASE_URL ?? env.VITE_API_URL ?? "";
  return base.replace(/\/$/, "");
}

export function joinApiPath(baseUrl: string, path: string): string {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  return `${baseUrl}${normalizedPath}`;
}

/** WebSocket URL on the same API base as the HTTP calls; same origin as the page when no base is set. */
export function resolveSocketUrl(path: string, pageUrl: string, baseUrl = resolveApiBaseUrl()): string {
  const url = new URL(joinApiPath(baseUrl, path), pageUrl);
  url.protocol = url.protocol === "https:" || url.protocol === "wss:" ? "wss:" : "ws:";
  return url.href;
}

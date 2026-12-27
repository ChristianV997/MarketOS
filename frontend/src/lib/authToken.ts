/**
 * The one place the frontend gets the operator's bearer token.
 *
 * Nothing in this repository issues tokens yet, so the default provider returns
 * null and requests go out without credentials. A future login calls
 * `setAuthTokenProvider`. The token is read per request and is never stored,
 * logged or put in a URL.
 */
export type AuthTokenProvider = () => string | null | Promise<string | null>;

const SIGNED_OUT: AuthTokenProvider = () => null;
let provider = SIGNED_OUT;
const listeners = new Set<() => void>();

export function setAuthTokenProvider(next: AuthTokenProvider | null): void {
  provider = next ?? SIGNED_OUT;
  listeners.forEach((listener) => listener());
}

/** Runs `listener` after sign in or sign out. Returns the unsubscribe function. */
export function onAuthTokenProviderChange(listener: () => void): () => void {
  listeners.add(listener);
  return () => { listeners.delete(listener); };
}

export async function readAuthToken(): Promise<string | null> {
  try {
    const token = await provider();
    // Visible ASCII only: a header API would otherwise quote a bad value in its error.
    return typeof token === "string" && /^[\x21-\x7e]+$/.test(token) ? token : null;
  } catch {
    return null;
  }
}

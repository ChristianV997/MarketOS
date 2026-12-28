/**
 * lib/posthog — thin, default-off product-analytics wrapper.
 *
 * Gated behind VITE_POSTHOG_KEY, absent by default (matching the
 * credential-presence-is-the-opt-in convention every other MarketOS
 * integration uses — e.g. FIRECRAWL_API_KEY in
 * backend/adapters/alibaba_trends.py). When no key is configured, posthog-js
 * is never imported or downloaded, every exported function is a no-op, and no
 * network call is made.
 */
const KEY = import.meta.env.VITE_POSTHOG_KEY as string | undefined;
const HOST = (import.meta.env.VITE_POSTHOG_HOST as string) || "https://us.i.posthog.com";

type PosthogClient = {
  init: (key: string, config: Record<string, unknown>) => void;
  capture: (name: string, properties?: Record<string, unknown>) => void;
};

let client: PosthogClient | null = null;
let loading: Promise<PosthogClient | null> | null = null;

function ensureClient(): Promise<PosthogClient | null> {
  if (!KEY) return Promise.resolve(null);
  if (client) return Promise.resolve(client);
  if (!loading) {
    loading = import("posthog-js")
      .then((mod) => {
        const sdk = mod.default;
        sdk.init(KEY, {
          api_host: HOST,
          capture_pageview: false, // captured manually on route change
          autocapture: false,      // explicit events only — no blanket click/DOM capture
        });
        client = sdk;
        return sdk;
      })
      .catch(() => null);
  }
  return loading;
}

export function initPosthog(): void {
  if (!KEY) return;
  void ensureClient();
}

export function capturePageview(path: string): void {
  if (!KEY) return;
  if (client) {
    client.capture("$pageview", { $current_url: path });
    return;
  }
  void ensureClient().then((sdk) => sdk?.capture("$pageview", { $current_url: path }));
}

export function captureEvent(name: string, properties?: Record<string, unknown>): void {
  if (!KEY) return;
  if (client) {
    client.capture(name, properties);
    return;
  }
  void ensureClient().then((sdk) => sdk?.capture(name, properties));
}

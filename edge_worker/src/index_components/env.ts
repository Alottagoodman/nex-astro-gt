export interface EdgeRateLimiter {
  limit(options: { key: string }): Promise<{ success: boolean }>;
}

export interface Env {
  ASTRO_SESSION: DurableObjectNamespace;

  ENVIRONMENT?: string;
  ALLOWED_ORIGINS?: string;
  TUNNEL_DO_NAME?: string;
  ENABLE_EDGE_CACHE?: string;
  API_AUTH_REQUIRED?: string;
  REQUEST_TIMEOUT_MS?: string;

  // Provision via `wrangler secret put`
  TUNNEL_AUTH_SECRET?: string;
  MASTER_API_KEYS?: string;      // Comma-separated static commercial keys (e.g. "nx_live_abc,nx_live_def")
  RAPIDAPI_PROXY_SECRET?: string; // X-RapidAPI-Proxy-Secret for RapidAPI marketplace traffic

  API_KEYS_KV?: KVNamespace;
  RATE_LIMITER?: EdgeRateLimiter;
}

export function isFlagEnabled(value: string | undefined, fallback: boolean): boolean {
  if (value === undefined) return fallback;
  return value.trim().toLowerCase() === "true";
}

export function parseBoundedInt(value: string | undefined, fallback: number, min: number, max: number): number {
  if (!value) return fallback;
  const parsed = Number.parseInt(value, 10);
  if (!Number.isFinite(parsed)) return fallback;
  return Math.min(max, Math.max(min, parsed));
}

import { Env, isFlagEnabled } from "./env";

const CACHE_TTL_SECONDS = 3600;
const CACHE_SWR_SECONDS = 86400;

function isCacheableRead(request: Request, env: Env): boolean {
  if (!isFlagEnabled(env.ENABLE_EDGE_CACHE, true)) return false;
  if (request.method !== "GET") return false;
  const { pathname } = new URL(request.url);
  return pathname === "/v1/chart" || pathname === "/v1/ephemeris";
}

export async function lookupEdgeCache(request: Request, env: Env): Promise<Response | null> {
  if (!isCacheableRead(request, env)) return null;
  const cached = await caches.default.match(new Request(request.url, { method: "GET" }));
  if (!cached) return null;
  const headers = new Headers(cached.headers);
  headers.set("X-Nex-Edge-Cache", "HIT");
  return new Response(cached.body, { status: cached.status, statusText: cached.statusText, headers });
}

export async function storeInEdgeCache(
  request: Request,
  response: Response,
  env: Env,
  ctx: ExecutionContext
): Promise<Response> {
  if (!isCacheableRead(request, env) || response.status !== 200) return response;
  const clone = response.clone();
  const headers = new Headers(clone.headers);
  headers.set("Cache-Control", `public, max-age=${CACHE_TTL_SECONDS}, stale-while-revalidate=${CACHE_SWR_SECONDS}`);
  headers.set("X-Nex-Edge-Cache", "MISS");
  const cacheable = new Response(clone.body, { status: clone.status, statusText: clone.statusText, headers });
  ctx.waitUntil(caches.default.put(new Request(request.url, { method: "GET" }), cacheable.clone()));
  return cacheable;
}

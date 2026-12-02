import { verifyApiAccess } from "./api_auth";
import { lookupEdgeCache, storeInEdgeCache } from "./edge_cache";
import { Env } from "./env";
import { constantTimeEquals } from "./security_headers";

const TUNNEL_PATHS = new Set(["/tunnel-ws", "/_tunnel", "/tunnel"]);

function isTunnelAuthorized(request: Request, env: Env): boolean {
  const secret = env.TUNNEL_AUTH_SECRET?.trim();
  if (!secret) return true;
  const candidate = (request.headers.get("X-Tunnel-Secret") ?? "").trim();
  return candidate.length > 0 && constantTimeEquals(candidate, secret);
}

function getAstroStub(env: Env): DurableObjectStub {
  const id = env.ASTRO_SESSION.idFromName(env.TUNNEL_DO_NAME ?? "nex-astro-primary-origin");
  return env.ASTRO_SESSION.get(id);
}

export async function routeEdgeRequest(request: Request, env: Env, ctx: ExecutionContext): Promise<Response> {
  const { pathname } = new URL(request.url);

  if (pathname === "/_edge/health" || pathname === "/v1/health") {
    if (pathname === "/_edge/health") {
      return Response.json({ status: "ok", edge: "nex-astro-edge", auth_required: env.API_AUTH_REQUIRED ?? "true" });
    }
  }

  // 1. Origin reverse-tunnel WebSocket registration
  if (TUNNEL_PATHS.has(pathname) && (request.headers.get("Upgrade") ?? "").toLowerCase() === "websocket") {
    if (!isTunnelAuthorized(request, env)) {
      return Response.json({ error: "Unauthorized origin tunnel" }, { status: 401 });
    }
    return getAstroStub(env).fetch(request);
  }

  // 2. Fail-closed API-Key / RapidAPI auth on /v1/* (except /v1/health)
  if (pathname.startsWith("/v1/") && pathname !== "/v1/health") {
    const auth = await verifyApiAccess(request, env);
    if (!auth.authorized) {
      return Response.json(
        { error: "Unauthorized", message: "Provide a valid X-API-Key or Bearer token." },
        { status: 401 }
      );
    }
    if (env.RATE_LIMITER) {
      const { success } = await env.RATE_LIMITER.limit({ key: auth.keyIdentifier });
      if (!success) {
        return Response.json({ error: "Rate limit exceeded" }, { status: 429 });
      }
    }
  }

  // 3. Edge SWR Cache for deterministic GET /v1/chart & /v1/ephemeris
  const cached = await lookupEdgeCache(request, env);
  if (cached) return cached;

  // 4. Forward through Hibernating Durable Object -> M1/VPS origin
  const doResponse = await getAstroStub(env).fetch(request);
  return storeInEdgeCache(request, doResponse, env, ctx);
}

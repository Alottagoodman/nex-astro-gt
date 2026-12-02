import { Env } from "./env";

const ALLOW_METHODS = "GET, POST, OPTIONS";
const ALLOW_HEADERS = "Content-Type, Authorization, X-API-Key, X-Tunnel-Secret, X-RapidAPI-Proxy-Secret";

export function buildCorsHeaders(request: Request, env: Env): Record<string, string> {
  const configured = (env.ALLOWED_ORIGINS ?? "*").trim();
  const reqOrigin = request.headers.get("Origin");
  const origin = configured === "*" ? (reqOrigin ?? "*") : configured.split(",").map((s) => s.trim()).includes(reqOrigin ?? "") ? (reqOrigin ?? "*") : (configured.split(",")[0]?.trim() ?? "null");
  return {
    "Access-Control-Allow-Origin": origin,
    "Access-Control-Allow-Methods": ALLOW_METHODS,
    "Access-Control-Allow-Headers": ALLOW_HEADERS,
    "Access-Control-Max-Age": "86400",
    Vary: "Origin",
  };
}

export function handleCorsPreflight(request: Request, env: Env): Response {
  return new Response(null, { status: 204, headers: buildCorsHeaders(request, env) });
}

export function attachCorsHeaders(response: Response, request: Request, env: Env): Response {
  const headers = new Headers(response.headers);
  for (const [k, v] of Object.entries(buildCorsHeaders(request, env))) headers.set(k, v);
  return new Response(response.body, { status: response.status, statusText: response.statusText, headers });
}

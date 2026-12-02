import { Env, isFlagEnabled } from "./env";
import { constantTimeEquals } from "./security_headers";

export interface AuthResult {
  authorized: boolean;
  keyIdentifier: string;
}

function extractApiKey(request: Request): string {
  const direct = request.headers.get("X-API-Key");
  if (direct) return direct.trim();
  const auth = request.headers.get("Authorization");
  if (auth && auth.toLowerCase().startsWith("bearer ")) return auth.slice(7).trim();
  return "";
}

export async function verifyApiAccess(request: Request, env: Env): Promise<AuthResult> {
  if (!isFlagEnabled(env.API_AUTH_REQUIRED, true)) {
    return { authorized: true, keyIdentifier: "public" };
  }

  // 1. RapidAPI Marketplace Proxy Secret
  const rapidSecret = env.RAPIDAPI_PROXY_SECRET?.trim();
  const reqRapid = request.headers.get("X-RapidAPI-Proxy-Secret")?.trim() ?? "";
  if (rapidSecret && reqRapid && constantTimeEquals(reqRapid, rapidSecret)) {
    const rapidUser = request.headers.get("X-RapidAPI-User") ?? "rapidapi";
    return { authorized: true, keyIdentifier: `rapid:${rapidUser}` };
  }

  // 2. Direct Commercial API Key (KV or MASTER_API_KEYS secret)
  const candidate = extractApiKey(request);
  if (!candidate) return { authorized: false, keyIdentifier: "anonymous" };

  if (env.API_KEYS_KV) {
    const record = await env.API_KEYS_KV.get(`key:${candidate}`);
    if (record !== null) {
      return { authorized: true, keyIdentifier: `kv:${candidate.slice(0, 12)}` };
    }
  }

  const staticKeys = (env.MASTER_API_KEYS ?? "").split(",").map((k) => k.trim()).filter(Boolean);
  for (const validKey of staticKeys) {
    if (constantTimeEquals(candidate, validKey)) {
      return { authorized: true, keyIdentifier: `key:${candidate.slice(0, 12)}` };
    }
  }

  return { authorized: false, keyIdentifier: "invalid" };
}

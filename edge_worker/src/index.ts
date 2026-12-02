import { attachCorsHeaders, buildCorsHeaders, handleCorsPreflight } from "./index_components/cors";
import { Env } from "./index_components/env";
import { routeEdgeRequest } from "./index_components/router";
import { applySecurityHeaders } from "./index_components/security_headers";
import { AstroPortalDO } from "./durable_object";

export { AstroPortalDO, buildCorsHeaders };

export default {
  async fetch(request: Request, env: Env, ctx: ExecutionContext): Promise<Response> {
    if (request.method === "OPTIONS") {
      return handleCorsPreflight(request, env);
    }
    try {
      const response = await routeEdgeRequest(request, env, ctx);
      if (response.status === 101) return response;
      return attachCorsHeaders(applySecurityHeaders(response), request, env);
    } catch (err: unknown) {
      const detail = err instanceof Error ? err.message : "Unhandled edge gateway fault";
      const errResp = Response.json({ error: "Edge gateway failure", detail }, { status: 502 });
      return attachCorsHeaders(applySecurityHeaders(errResp), request, env);
    }
  },
} satisfies ExportedHandler<Env>;
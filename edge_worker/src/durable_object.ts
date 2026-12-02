import { DurableObject } from "cloudflare:workers";
import { Env } from "./index_components/env";
import {
  completeHibernatingSocketClose,
  ensureMaintenanceAlarm,
  handleMaintenanceAlarm,
  installZeroWakeAutoResponses,
} from "./durable_object_components/heartbeat_and_alarms";
import { OriginRegistry } from "./durable_object_components/origin_registry";
import { TunnelDispatcher } from "./durable_object_components/tunnel_dispatcher";
import { OriginSocketAttachment } from "./durable_object_components/types";

export class AstroPortalDO extends DurableObject<Env> {
  private readonly origins: OriginRegistry;
  private readonly dispatcher: TunnelDispatcher;

  constructor(ctx: DurableObjectState, env: Env) {
    super(ctx, env);
    this.origins = new OriginRegistry(ctx);
    this.dispatcher = new TunnelDispatcher(env);
    installZeroWakeAutoResponses(ctx);
  }

  override async fetch(request: Request): Promise<Response> {
    const url = new URL(request.url);
    if ((request.headers.get("Upgrade") ?? "").trim().toLowerCase() === "websocket") {
      await ensureMaintenanceAlarm(this.ctx);
      return this.origins.registerOriginSocket(request);
    }
    if (url.pathname === "/_edge/origin-status") {
      return Response.json(this.origins.getOriginStatusSummary());
    }
    const selected = this.origins.selectOriginLane();
    if (!selected) {
      return Response.json({ error: "Origin tunnel offline", status: "awaiting_origin" }, { status: 503 });
    }
    return this.dispatcher.forwardHttpRequest(request, selected.socket, selected.laneId);
  }

  override async webSocketMessage(ws: WebSocket, message: string | ArrayBuffer): Promise<void> {
    const text = typeof message === "string" ? message : new TextDecoder().decode(message);
    this.origins.touchActivity(ws);
    this.dispatcher.handleOriginResponseFrame(text);
  }

  override async webSocketClose(ws: WebSocket, code: number, reason: string): Promise<void> {
    const attachment = ws.deserializeAttachment() as OriginSocketAttachment | null;
    if (attachment?.role === "origin") {
      this.dispatcher.abortLaneRequests(attachment.laneId, reason || "closed");
    }
    completeHibernatingSocketClose(ws, code, reason);
  }

  override async webSocketError(ws: WebSocket, error: unknown): Promise<void> {
    const attachment = ws.deserializeAttachment() as OriginSocketAttachment | null;
    const detail = error instanceof Error ? error.message : "ws_error";
    if (attachment?.role === "origin") {
      this.dispatcher.abortLaneRequests(attachment.laneId, detail);
    }
    completeHibernatingSocketClose(ws, 1011, detail);
  }

  override async alarm(): Promise<void> {
    await handleMaintenanceAlarm(this.ctx);
  }
}

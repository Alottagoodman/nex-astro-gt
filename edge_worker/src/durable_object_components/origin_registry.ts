import { OriginSocketAttachment } from "./types";

export class OriginRegistry {
  private roundRobinCursor = 0;

  constructor(private readonly ctx: DurableObjectState) {}

  registerOriginSocket(request: Request): Response {
    const pair = new WebSocketPair();
    const [client, server] = [pair[0], pair[1]];
    if (!client || !server) return new Response("WebSocketPair allocation failed", { status: 500 });

    const laneId = new URL(request.url).searchParams.get("lane") ?? `lane-${crypto.randomUUID().slice(0, 8)}`;
    const now = Date.now();
    const attachment: OriginSocketAttachment = { role: "origin", laneId, connectedAt: now, lastActivityAt: now };

    this.ctx.acceptWebSocket(server, ["origin", `lane:${laneId}`]);
    server.serializeAttachment(attachment);
    return new Response(null, { status: 101, webSocket: client });
  }

  getActiveOriginSockets(): WebSocket[] {
    return this.ctx.getWebSockets("origin").filter((ws) => ws.readyState === WebSocket.OPEN);
  }

  selectOriginLane(): { socket: WebSocket; laneId: string } | null {
    const active = this.getActiveOriginSockets();
    if (active.length === 0) return null;
    const index = this.roundRobinCursor % active.length;
    this.roundRobinCursor = (this.roundRobinCursor + 1) >>> 0;
    const socket = active[index];
    if (!socket) return null;
    const meta = socket.deserializeAttachment() as OriginSocketAttachment | null;
    return { socket, laneId: meta?.laneId ?? `lane-${index}` };
  }

  touchActivity(ws: WebSocket): string {
    const existing = ws.deserializeAttachment() as OriginSocketAttachment | null;
    const laneId = existing?.laneId ?? "lane-default";
    ws.serializeAttachment({
      role: "origin",
      laneId,
      connectedAt: existing?.connectedAt ?? Date.now(),
      lastActivityAt: Date.now(),
    } satisfies OriginSocketAttachment);
    return laneId;
  }

  getOriginStatusSummary(): { connectedLanes: number; lanes: OriginSocketAttachment[] } {
    const sockets = this.getActiveOriginSockets();
    const lanes: OriginSocketAttachment[] = [];
    for (const ws of sockets) {
      const meta = ws.deserializeAttachment() as OriginSocketAttachment | null;
      if (meta) lanes.push(meta);
    }
    return { connectedLanes: sockets.length, lanes };
  }
}

import { Env, parseBoundedInt } from "../index_components/env";
import { PendingRequestSlot, TunnelHttpRequestFrame, TunnelHttpResponseFrame } from "./types";

const MAX_TUNNEL_BODY_BYTES = 20 * 1024 * 1024;

function arrayBufferToBase64(buffer: ArrayBuffer): string {
  const bytes = new Uint8Array(buffer);
  const parts: string[] = [];
  for (let i = 0; i < bytes.length; i += 0x8000) {
    parts.push(String.fromCharCode(...bytes.subarray(i, i + 0x8000)));
  }
  return btoa(parts.join(""));
}

function base64ToUint8Array(b64: string): Uint8Array {
  const binary = atob(b64);
  const out = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) out[i] = binary.charCodeAt(i);
  return out;
}

export class TunnelDispatcher {
  private readonly pending = new Map<string, PendingRequestSlot>();

  constructor(private readonly env: Env) {}

  async forwardHttpRequest(request: Request, originSocket: WebSocket, laneId: string): Promise<Response> {
    const url = new URL(request.url);
    const requestId = crypto.randomUUID();
    const rawBuffer = request.method !== "GET" && request.method !== "HEAD" ? await request.arrayBuffer() : new ArrayBuffer(0);
    if (rawBuffer.byteLength > MAX_TUNNEL_BODY_BYTES) {
      return Response.json({ error: "Payload exceeds tunnel cap (20 MiB)" }, { status: 413 });
    }

    const headersRecord: Record<string, string> = {};
    request.headers.forEach((v, k) => {
      if (k.toLowerCase() !== "host" && k.toLowerCase() !== "connection") headersRecord[k] = v;
    });

    const contentType = (request.headers.get("content-type") ?? "").toLowerCase();
    const isBinary = contentType.startsWith("image/") || contentType.includes("octet-stream") || contentType.includes("pdf");
    const encoded = rawBuffer.byteLength === 0 ? "" : isBinary ? arrayBufferToBase64(rawBuffer) : new TextDecoder().decode(rawBuffer);

    const frame: TunnelHttpRequestFrame = {
      type: "http_request",
      id: requestId,
      request_id: requestId,
      method: request.method,
      path: `${url.pathname}${url.search}`,
      headers: headersRecord,
      body: isBinary ? "" : encoded,
      body_b64: isBinary ? encoded : "",
      is_base64: isBinary,
      timestamp: Date.now(),
    };

    const timeoutMs = parseBoundedInt(this.env.REQUEST_TIMEOUT_MS, 45_000, 1_000, 180_000);
    return new Promise<Response>((resolve) => {
      const timerId = setTimeout(() => {
        this.pending.delete(requestId);
        resolve(Response.json({ error: "Origin tunnel timeout", request_id: requestId }, { status: 504 }));
      }, timeoutMs);

      this.pending.set(requestId, { requestId, laneId, resolve, timerId, createdAt: Date.now() });
      try {
        originSocket.send(JSON.stringify(frame));
      } catch (err: unknown) {
        clearTimeout(timerId);
        this.pending.delete(requestId);
        resolve(Response.json({ error: err instanceof Error ? err.message : "WS send error" }, { status: 502 }));
      }
    });
  }

  handleOriginResponseFrame(rawMessage: string): boolean {
    let frame: TunnelHttpResponseFrame;
    try {
      frame = JSON.parse(rawMessage) as TunnelHttpResponseFrame;
    } catch {
      return false;
    }
    const requestId = frame.request_id ?? frame.id;
    if (!requestId) return false;
    const slot = this.pending.get(requestId);
    if (!slot) return true;

    clearTimeout(slot.timerId);
    this.pending.delete(requestId);
    const headers = new Headers(frame.headers ?? {});
    headers.set("X-Nex-Origin-Lane", slot.laneId);

    if (frame.error) {
      slot.resolve(Response.json({ error: frame.error, request_id: requestId }, { status: 502 }));
      return true;
    }
    const payload = frame.is_base64 || frame.body_b64 ? base64ToUint8Array(frame.body_b64 ?? frame.body ?? "") : (frame.body ?? "");
    slot.resolve(new Response(payload, { status: typeof frame.status === "number" ? frame.status : 200, headers }));
    return true;
  }

  abortLaneRequests(laneId: string, reason: string): number {
    let aborted = 0;
    for (const [id, slot] of this.pending.entries()) {
      if (slot.laneId === laneId) {
        clearTimeout(slot.timerId);
        this.pending.delete(id);
        slot.resolve(Response.json({ error: "Origin lane disconnected", detail: reason, request_id: id }, { status: 503 }));
        aborted++;
      }
    }
    return aborted;
  }
}

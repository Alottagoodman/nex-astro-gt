const ALARM_INTERVAL_MS = 10 * 60 * 1000;

export function installZeroWakeAutoResponses(ctx: DurableObjectState): void {
  ctx.setWebSocketAutoResponse(new WebSocketRequestResponsePair("NEX_PING", "NEX_PONG"));
}

export async function ensureMaintenanceAlarm(ctx: DurableObjectState): Promise<void> {
  if ((await ctx.storage.getAlarm()) === null) {
    await ctx.storage.setAlarm(Date.now() + ALARM_INTERVAL_MS);
  }
}

export async function handleMaintenanceAlarm(ctx: DurableObjectState): Promise<void> {
  if (ctx.getWebSockets().length > 0) {
    await ctx.storage.setAlarm(Date.now() + ALARM_INTERVAL_MS);
  }
}

export function completeHibernatingSocketClose(ws: WebSocket, code: number, reason: string): void {
  try {
    ws.close(code >= 1000 && code <= 4999 ? code : 1000, reason.slice(0, 120));
  } catch {
    // Already closed
  }
}

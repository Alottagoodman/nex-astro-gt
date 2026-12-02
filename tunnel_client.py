#!/usr/bin/env python3
"""
tunnel_client.py - Outbound Multiplexed Reverse WebSocket Client for M1 -> Cloudflare DO.
Uses zero-wake NEX_PING/NEX_PONG keepalives and forwards HTTP frames to local FastAPI.
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import json
import logging
import os
import signal
from typing import Dict

import httpx
import websockets

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("nex-astro-tunnel")


class ReverseWSTunnelClient:
    def __init__(self, edge_ws_url: str, local_base_url: str, tunnel_secret: str, lanes: int = 2) -> None:
        self.edge_ws_url = edge_ws_url
        self.local_base_url = local_base_url.rstrip("/")
        self.tunnel_secret = tunnel_secret
        self.lanes = max(1, lanes)
        self._stop = asyncio.Event()

    def stop(self) -> None:
        self._stop.set()

    async def _handle_request(self, ws: websockets.WebSocketClientProtocol, http: httpx.AsyncClient, frame: dict) -> None:
        req_id = frame.get("request_id") or frame.get("id")
        method = frame.get("method", "GET")
        path = frame.get("path", "/")
        headers: Dict[str, str] = frame.get("headers") or {}
        raw_body = base64.b64decode(frame["body_b64"]) if frame.get("is_base64") and frame.get("body_b64") else (frame.get("body") or "").encode("utf-8")

        try:
            resp = await http.request(method, f"{self.local_base_url}{path}", headers=headers, content=raw_body, timeout=40.0)
            resp_headers = {k: v for k, v in resp.headers.items() if k.lower() not in ("content-length", "transfer-encoding", "connection")}
            is_bin = not resp.headers.get("content-type", "").startswith(("text/", "application/json"))
            out = {
                "type": "http_response",
                "request_id": req_id,
                "status": resp.status_code,
                "headers": resp_headers,
                "is_base64": is_bin,
                "body": "" if is_bin else resp.text,
                "body_b64": base64.b64encode(resp.content).decode("ascii") if is_bin else "",
            }
        except Exception as exc:
            out = {"type": "http_response", "request_id": req_id, "status": 502, "error": str(exc)}
        await ws.send(json.dumps(out))

    async def _run_lane(self, lane_idx: int) -> None:
        sep = "&" if "?" in self.edge_ws_url else "?"
        url = f"{self.edge_ws_url}{sep}lane=lane-{lane_idx}"
        headers = {"X-Tunnel-Secret": self.tunnel_secret} if self.tunnel_secret else {}
        async with httpx.AsyncClient() as http:
            while not self._stop.is_set():
                try:
                    async with websockets.connect(url, additional_headers=headers, max_size=24 * 1024 * 1024) as ws:
                        log.info("Lane %d connected to %s", lane_idx, url)

                        async def _hb() -> None:
                            while not self._stop.is_set():
                                await asyncio.sleep(25)
                                await ws.send("NEX_PING")

                        hb_task = asyncio.create_task(_hb())
                        try:
                            async for msg in ws:
                                if msg == "NEX_PONG":
                                    continue
                                frame = json.loads(msg)
                                if frame.get("type") == "http_request":
                                    asyncio.create_task(self._handle_request(ws, http, frame))
                        finally:
                            hb_task.cancel()
                except Exception as exc:
                    log.warning("Lane %d reconnecting after error: %s", lane_idx, exc)
                    await asyncio.sleep(2.0)

    async def run(self) -> None:
        await asyncio.gather(*(self._run_lane(i) for i in range(self.lanes)))


def main() -> None:
    p = argparse.ArgumentParser(description="NEX Astro GT Reverse WebSocket Tunnel Client")
    p.add_argument("--edge-url", default=os.environ.get("NEX_ASTRO_EDGE_URL", "ws://127.0.0.1:8787/tunnel-ws"))
    p.add_argument("--local-url", default=os.environ.get("NEX_ASTRO_LOCAL_URL", "http://127.0.0.1:23712"))
    p.add_argument("--secret", default=os.environ.get("TUNNEL_AUTH_SECRET", ""))
    p.add_argument("--lanes", type=int, default=2)
    args = p.parse_args()

    client = ReverseWSTunnelClient(args.edge_url, args.local_url, args.secret, lanes=args.lanes)
    loop = asyncio.new_event_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, client.stop)
    try:
        loop.run_until_complete(client.run())
    finally:
        loop.close()


if __name__ == "__main__":
    main()

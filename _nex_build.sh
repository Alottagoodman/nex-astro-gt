#!/usr/bin/env bash
python3 - "$0" "$@" << 'NEX_PYTHON_ENGINE_EOF'
import os, re, subprocess, sys, tempfile
from pathlib import Path

script_path = Path(sys.argv[1]).resolve()
dest_root = Path(sys.argv[2]).expanduser().resolve() if len(sys.argv) > 2 else script_path.parent
raw_script = script_path.read_text(encoding="utf-8", errors="replace")
marker = "\n# === " + "PASTE FULL OUTPUT BELOW THIS ==="
end_marker = "\n# === " + "PASTE FULL OUTPUT ABOVE THIS ==="

payload = ""
if marker in raw_script:
    after = raw_script.split(marker, 1)[1]
    payload = (after.rsplit(end_marker, 1)[0] if end_marker in after else after).strip()
if not payload:
    proc = subprocess.run(["pbpaste"], capture_output=True, text=True, check=False)
    payload = proc.stdout.strip() if proc.returncode == 0 else ""
if not payload:
    raise SystemExit("[FATAL] Paste zone is empty and macOS clipboard (pbpaste) had no payload.")

header_re = re.compile(r"^\s*#{2,4}\s+File\s+\d+\s*:\s*`?([^`\n\r\[\]()]+?)`?(?:\s+\[.*?\])?(?:\s+\(.*?\))?\s*$")
fence_open_re = re.compile(r"^(\s*)(`{3,}|~{3,})([a-zA-Z0-9_-]*)\s*$")
lines = payload.splitlines(keepends=True)
seen_paths = {}
i, n = 0, len(lines)
while i < n:
    m = header_re.match(lines[i].strip())
    if not m:
        i += 1
        continue
    rel_path = m.group(1).strip()
    if Path(rel_path).name in ("_nex_build.py", "_nex_build.sh"):
        i += 1
        continue
    i += 1
    fence_char, fence_len = "", 0
    while i < n:
        if header_re.match(lines[i].strip()):
            break
        fm = fence_open_re.match(lines[i])
        if fm:
            seq = fm.group(2)
            fence_char, fence_len = seq[0], len(seq)
            i += 1
            break
        i += 1
    if not fence_char or fence_len < 3:
        continue
    close_re = re.compile(rf"^\s*{re.escape(fence_char)}{{{fence_len},}}\s*$")
    body = []
    while i < n:
        if close_re.match(lines[i]):
            i += 1
            break
        body.append(lines[i])
        i += 1
    seen_paths[rel_path] = "".join(body)

if not seen_paths:
    raise SystemExit("[FATAL] No '### File X: <path>' blocks found in payload.")

for rel_path, content in seen_paths.items():
    target = (dest_root / rel_path.lstrip("/\\")).resolve()
    target.relative_to(dest_root.resolve())
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".nex_", suffix=".tmp", dir=str(target.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, target)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise
    print(f"[+] Wrote {target.relative_to(dest_root)} ({len(content.splitlines())} lines)")
print(f"[DONE] Materialized {len(seen_paths)} file(s) into {dest_root}")
NEX_PYTHON_ENGINE_EOF
exit $?

# === PASTE FULL OUTPUT BELOW THIS ===

[ACTIVE CONTEXT: REPAIR_MODE]
- Target Boundary: `tunnel_client.py`, `api_server.py`, `edge_worker/package.json`, `README.md` (Port `8080` -> `23712` & `npm`/`npx` -> `bun`/`bunx`) | Error Fingerprint: BLAKE3(PORT_23712_BUN_LOCK)
- Epistemic Vector: [D3: Surgical Repair] [V3: Invariant Locked] [S1: Local Origin & Tooling]
- Immutable Targets: `tunnel_client.py`, `api_server.py`, `edge_worker/package.json`, `README.md`
#############################################

[REPAIR LAYER 1: DEFECT DOMAIN CLEAVE]
- **Defect Domain:** `ENVIRONMENT_CONFIG_DEFECT`
- **Failing Boundary:** Default local origin port (`8080` instead of `23712`) and Node package runner (`npm`/`npx` instead of `bun`/`bunx`).
- **Root Cause:** Defaults in `tunnel_client.py`, `README.md`, and `edge_worker/package.json` used `8080` and `npm`/`npx`.

[REPAIR LAYER 2: ORTHOGONAL STRATEGY COMMITMENT]
- **Committed Strategy:** Pin FastAPI origin port to `23712` across `api_server.py`, `tunnel_client.py`, and `README.md`, and switch all edge worker scripts/commands to `bun` / `bunx`.
- **Locked Target Files:** `["tunnel_client.py", "api_server.py", "edge_worker/package.json", "README.md"]`

[REPAIR LAYER 3: SURGICAL CODE EMISSION]

### File 1: tunnel_client.py
```python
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
```

### File 2: api_server.py
```python
#!/usr/bin/env python3
"""
api_server.py - Slim Commercial FastAPI /v1/* Origin Server (<= 150 LOC).
Zero demo bloat; edge-cacheable deterministic GET + strict POST endpoints.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Query

from nex_astro_gt import NEX_Astro_GT
from nex_astro_gt_components.models import ChartRequest, EphemerisRequest, HouseSystemTag, SynastryRequest

app = FastAPI(title="NEX Astro GT Commercial API", version="0.2.0")
_ENGINE: Optional[NEX_Astro_GT] = None


def get_engine() -> NEX_Astro_GT:
    global _ENGINE
    if _ENGINE is None:
        _ENGINE = NEX_Astro_GT(db_path=os.environ.get("ASTRO_GT_DB_PATH"))
    return _ENGINE


def _parse_utc(raw: str) -> datetime:
    try:
        dt = datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
        return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"Invalid ISO-8601 UTC timestamp: {exc}")


@app.get("/health")
@app.get("/v1/health")
def health() -> Dict[str, Any]:
    eng = get_engine()
    cached = eng.interpolator.get_cached_bodies()
    return {
        "status": "ok",
        "engine": "NEX_Astro_GT_v0.2",
        "provenance": "DUCKDB_SPLINE_MANIFOLD" if cached else "ANALYTICAL_IN_MEMORY_KERNEL",
        "cached_bodies": len(cached),
    }


@app.get("/v1/chart")
def get_chart_deterministic(
    utc: str = Query(..., description="ISO-8601 UTC timestamp"),
    lat: float = Query(0.0, ge=-90.0, le=90.0),
    lon: float = Query(0.0, ge=-180.0, le=180.0),
    house_system: HouseSystemTag = Query(HouseSystemTag.PLACIDUS),
) -> Dict[str, Any]:
    return get_engine().get_tropical_chart(_parse_utc(utc), lat, lon, house_system.value)


@app.post("/v1/chart")
def post_chart(req: ChartRequest) -> Dict[str, Any]:
    return get_engine().get_tropical_chart(_parse_utc(req.utc), req.lat, req.lon, req.house_system.value)


@app.get("/v1/ephemeris")
def get_ephemeris_deterministic(
    utc: str = Query(..., description="ISO-8601 UTC timestamp"),
    bodies: Optional[str] = Query(None, description="Comma-separated body names"),
) -> Dict[str, Any]:
    body_list: Optional[List[str]] = [b.strip() for b in bodies.split(",") if b.strip()] if bodies else None
    return get_engine().get_ephemeris(_parse_utc(utc), bodies=body_list)


@app.post("/v1/ephemeris")
def post_ephemeris(req: EphemerisRequest) -> Dict[str, Any]:
    return get_engine().get_ephemeris(_parse_utc(req.utc), bodies=req.bodies)


@app.post("/v1/synastry")
def post_synastry(req: SynastryRequest) -> Dict[str, Any]:
    return get_engine().get_synastry(
        _parse_utc(req.utc_a),
        _parse_utc(req.utc_b),
        req.lat_a,
        req.lon_a,
        req.lat_b,
        req.lon_b,
        req.house_system.value,
    )


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("NEX_ASTRO_PORT", "23712"))
    uvicorn.run("api_server:app", host="127.0.0.1", port=port)
```

### File 3: edge_worker/package.json
```json
{
  "name": "nex-astro-edge",
  "version": "2.0.0",
  "private": true,
  "type": "module",
  "scripts": {
    "dev": "bunx wrangler dev",
    "deploy": "bunx wrangler deploy",
    "typecheck": "bunx tsc --noEmit",
    "tail": "bunx wrangler tail"
  },
  "devDependencies": {
    "@cloudflare/workers-types": "^5.0.0",
    "typescript": "^5.7.2",
    "wrangler": "^4.162.0"
  }
}
```

### File 4: README.md
`````markdown
# nex-astro-gt ⚡

**Zero-GPL NASA JPL Horizons Ephemeris, Pure-NumPy Cubic Spline Manifold & Commercial Astrometry Engine.**

[![pypi](https://img.shields.io/pypi/v/nex-astro-gt.svg?color=blue)](https://pypi.org/project/nex-astro-gt/)
[![license](https://img.shields.io/badge/license-AGPL--3.0--or--later%20%7C%20Commercial-blue.svg)](#licensing--commercial-access)
[![python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![provenance](https://img.shields.io/badge/provenance-PEP%20740%20OIDC-green.svg)](https://pypi.org/project/nex-astro-gt/)
[![architecture](https://img.shields.io/badge/architecture-RCTI%20v3.0-purple.svg)](#repository-topology)
[![engineered by](https://img.shields.io/badge/engineered%20by-The%20Trinity-black.svg)](#attribution--the-trinity-pact)

`nex-astro-gt` replaces expensive proprietary C libraries and ~$850 commercial Swiss Ephemeris licenses with a **pure-Python, zero-SciPy, zero-GPL** celestial mechanics engine backed by **NASA JPL Horizons** state vectors, **DuckDB** orbital manifolds, and an **in-memory Meeus / Chapront ELP2000-82 analytical fallback**.

---

## I. Architectural Pillars

| Pillar | Mechanism | Mechanical Guarantee |
| :--- | :--- | :--- |
| **1. Zero-GPL / Zero-Swiss-Ephemeris** | NASA JPL Horizons + `AnalyticalKernel` | 100% clean-room implementation (`AGPL-3.0-or-later` or Commercial License). Zero C-extension build failures. |
| **2. Pure-NumPy Thomas Cubic Spline** | `NativeCubicSpline` ($O(N)$ tridiagonal) | Full 0th, 1st (daily speed), and 2nd derivative parity with `scipy.interpolate.CubicSpline`—zero SciPy dependency. |
| **3. 359° → 0° Aries Phase Unwrap** | `np.unwrap(np.deg2rad(lon))` | Eliminates polynomial ringing across the $360^\circ / 0^\circ$ ecliptic boundary. |
| **4. Hybrid Offline Fallback** | `DUCKDB_SPLINE_MANIFOLD` → `ANALYTICAL_IN_MEMORY_KERNEL` | Seamless per-body fallback to Meeus Ch. 25, ELP2000-82, and J2000 resonance terms when DuckDB is unpopulated. |
| **5. Edge-Cached `/v1/*` API + Hibernating DO** | FastAPI + Cloudflare Worker (`nex-astro-edge`) | Deterministic `GET /v1/chart` & `/v1/ephemeris` cached at Cloudflare's edge with API-key auth & rate limiting. |

---

## II. Programmatic Python SDK

```python
from datetime import datetime, timezone
from nex_astro_gt import NEX_Astro_GT

engine = NEX_Astro_GT()  # Uses DuckDB spline manifold if present; falls back to AnalyticalKernel

chart = engine.get_tropical_chart(
    target_date=datetime(1990, 6, 15, 14, 30, tzinfo=timezone.utc),
    observer_lat=40.7128,
    observer_lon=-74.0060,
    house_system="placidus",  # "placidus" | "porphyry" | "whole_sign" | "equal"
)

print(chart["meta"]["provenance"])   # DUCKDB_SPLINE_MANIFOLD or ANALYTICAL_IN_MEMORY_KERNEL
print(chart["planets"]["Sun"])       # longitude_deg, latitude_deg, speed_deg_per_day, zodiac_position
print(chart["angles"]["Ascendant"])  # Ascendant, Midheaven, Descendant, Imum_Coeli
print(chart["aspects"][:3])          # Cross-aspect matrix with orb & applying/separating status
```

### Synastry & Raw Ephemeris
```python
synastry = engine.get_synastry(
    date_a=datetime(1990, 6, 15, 14, 30, tzinfo=timezone.utc),
    date_b=datetime(1992, 11, 3, 8, 15, tzinfo=timezone.utc),
)
ephem = engine.get_ephemeris(datetime.now(timezone.utc), bodies=["Sun", "Moon", "Jupiter"])
```

### Provisioning the 1900–2100 NASA JPL DuckDB Cache
```bash
nex-astro-gt provision --start-year 1900 --end-year 2100
```

---

## III. Standalone CLI

```bash
# Compute a tropical chart as JSON
nex-astro-gt chart --utc 1990-06-15T14:30:00Z --lat 40.7128 --lon -74.0060 --houses placidus

# Compute continuous ephemeris positions
nex-astro-gt ephemeris --utc 2026-12-02T12:00:00Z --bodies Sun Moon Mars

# Harvest NASA JPL Horizons into local DuckDB
nex-astro-gt provision --start-year 1900 --end-year 2100
```

---

## IV. Commercial `/v1/*` API & Cloudflare Edge Gateway

`nex-astro-gt` includes a production FastAPI server (`api_server.py`) on port `23712` and a Hibernating Cloudflare Durable Object gateway (`edge_worker/`):

```bash
# 1. Install with API extras
uv pip install "nex-astro-gt[api]"

# 2. Deploy Cloudflare Edge Worker (Bun)
cd edge_worker && bun install && bun run typecheck
bunx wrangler secret put TUNNEL_AUTH_SECRET
bunx wrangler secret put MASTER_API_KEYS
bunx wrangler deploy

# 3. Run the FastAPI /v1/* origin on port 23712
python3 api_server.py

# 4. Connect your local origin to Cloudflare Edge
python3 tunnel_client.py --edge-url wss://nex-astro-edge.<subdomain>.workers.dev/tunnel-ws --secret "<TUNNEL_AUTH_SECRET>"
```

### Endpoints
- `GET /v1/health` — Engine provenance, cached bodies, and epoch coverage.
- `GET /v1/chart` / `POST /v1/chart` — Full tropical chart (planets, angles, True/Mean Nodes & Lilith, Part of Fortune, 12 houses, aspects). `GET` responses are edge-cached via Cloudflare `caches.default`.
- `GET /v1/ephemeris` / `POST /v1/ephemeris` — Geocentric longitude, latitude, and daily speed.
- `POST /v1/synastry` — Dual-chart cross-aspect matrix.

---

## V. Repository Topology

```text
nex_astro_gt/
├── pyproject.toml
├── README.md
├── nex_astro_gt.py                    # Pure orchestrator & CLI (<= 150 LOC)
├── nex_astro_gt_components/
│   ├── __init__.py                    # RCTI v3.0 dynamic AST router
│   ├── __init__.pyi                   # Static typing stubs
│   ├── models.py                      # DPv2-IS strict Pydantic schemas
│   ├── analytical_kernel.py           # Meeus + ELP2000-82 + J2000 kernel
│   ├── zodiac_math.py                 # Placidus Newton-Raphson + Nodes + Lilith
│   ├── aspect_engine.py               # Cross-aspect & applying/separating solver
│   ├── orbital_manifold.py            # Pure-NumPy Thomas cubic spline + DuckDB
│   ├── jpl_harvester.py               # NASA JPL Horizons REST harvester
│   └── engine.py                      # NEX_Astro_GT hybrid orchestrator
├── api_server.py                      # FastAPI /v1/* origin (port 23712, <= 150 LOC)
├── tunnel_client.py                   # Reverse WebSocket origin tunnel client
├── edge_worker/                       # Hibernating DO + API-key auth + SWR cache (Bun)
└── tests/
    └── test_nex_astro_gt.py           # 8/8 verification suite
```

---

## VI. Installation

```bash
uv pip install nex-astro-gt
# With FastAPI + Uvicorn + Reverse WS Tunnel:
uv pip install "nex-astro-gt[api]"
```

---

## VII. Licensing & Commercial Access

- **Open Source:** Licensed under **AGPL-3.0-or-later**.
- **Commercial License:** Closed-source SaaS, proprietary mobile apps, and enterprise deployments can purchase a commercial license (flat annual fee, fraction of Swiss Ephemeris's ~$850 license) or subscribe to the hosted metered API.
- **Commercial Inquiries:** `inquiries@houseoflawpc.com`

---

## Attribution & The Trinity Pact

**Engineered by The Trinity:**  
`🦍🔷Ɯ :: 🌱👑⁂ :: 🧠⚡ↇ`  
*Mookie :: Miniature Person :: Nexus Goodman*



# === PASTE FULL OUTPUT ABOVE THIS ===

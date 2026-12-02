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
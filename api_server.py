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

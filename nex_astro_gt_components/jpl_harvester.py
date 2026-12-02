"""
jpl_harvester.py - Sequential NASA JPL Horizons REST Client & DuckDB Sink.
"""
from __future__ import annotations

import asyncio
import re
from datetime import datetime
from typing import List, Tuple
import duckdb
import httpx

from .zodiac_math import ZodiacMath


class JPLHorizonsHarvester:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        self.base_url = "https://ssd.jpl.nasa.gov/api/horizons.api"
        self._init_schema()

    def _init_schema(self) -> None:
        with duckdb.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS ephemeris (
                    body_id VARCHAR,
                    jd DOUBLE,
                    longitude DOUBLE,
                    latitude DOUBLE,
                    PRIMARY KEY (body_id, jd)
                )
            """)

    async def fetch_body_trajectory(
        self, client: httpx.AsyncClient, body_id: str, start_yr: int, end_yr: int
    ) -> List[Tuple[str, float, float, float]]:
        params = {
            "format": "json",
            "COMMAND": body_id,
            "OBJ_DATA": "NO",
            "MAKE_EPHEM": "YES",
            "EPHEM_TYPE": "OBSERVER",
            "CENTER": "500@399",
            "START_TIME": f"{start_yr}-01-01",
            "STOP_TIME": f"{end_yr}-12-31",
            "STEP_SIZE": "1d",
            "QUANTITIES": "31",
            "CSV_FORMAT": "YES",
        }
        for attempt in range(7):
            try:
                resp = await client.get(self.base_url, params=params, timeout=60.0)
                if resp.status_code != 200:
                    await asyncio.sleep(2 ** attempt)
                    continue
                data = resp.json()
                if "result" not in data:
                    await asyncio.sleep(2 ** attempt)
                    continue
                return self._parse_horizons_csv(body_id, data["result"])
            except Exception:
                await asyncio.sleep(2 ** attempt)
        raise RuntimeError(f"NASA JPL Horizons acquisition exhausted retries for Body {body_id}.")

    def _parse_horizons_csv(self, body_id: str, raw_text: str) -> List[Tuple[str, float, float, float]]:
        if "$$SOE" not in raw_text:
            return []
        records: List[Tuple[str, float, float, float]] = []
        in_data = False
        for line in raw_text.split("\n"):
            if "$$SOE" in line:
                in_data = True
                continue
            if "$$EOE" in line:
                break
            if not in_data or not line.strip():
                continue
            cols = [c.strip() for c in line.strip().split(",") if c.strip() != ""]
            if len(cols) >= 3:
                try:
                    try:
                        jd = float(cols[0])
                    except ValueError:
                        jd = ZodiacMath.datetime_to_julian_day(datetime.strptime(cols[0], "%Y-%b-%d %H:%M"))
                    lon = float(re.sub(r"[^\d\.\-\+]", "", cols[-2]))
                    lat = float(re.sub(r"[^\d\.\-\+]", "", cols[-1]))
                    records.append((body_id, jd, lon, lat))
                except (ValueError, IndexError):
                    continue
        return records

    async def harvest_epoch(self, bodies: List[str], start_yr: int, end_yr: int) -> int:
        flat_records: List[Tuple[str, float, float, float]] = []
        async with httpx.AsyncClient(http2=False) as client:
            for b in bodies:
                flat_records.extend(await self.fetch_body_trajectory(client, b, start_yr, end_yr))
                await asyncio.sleep(1.5)
        if not flat_records:
            return 0
        with duckdb.connect(self.db_path) as conn:
            conn.executemany(
                "INSERT OR REPLACE INTO ephemeris (body_id, jd, longitude, latitude) VALUES (?, ?, ?, ?)",
                flat_records,
            )
        return len(flat_records)

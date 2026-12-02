"""
engine.py - NEX_Astro_GT Master Hybrid Engine.
Bridges DuckDB Spline Manifolds with Pure In-Memory Analytical Fallback.
"""
from __future__ import annotations

import os
import sys
from datetime import datetime
from typing import Any, Dict, List, Optional

from .analytical_kernel import AnalyticalKernel
from .aspect_engine import AspectEngine
from .jpl_harvester import JPLHorizonsHarvester
from .orbital_manifold import OrbitalManifoldInterpolator
from .zodiac_math import ZodiacMath


class NEX_Astro_GT:
    BODY_MAP = {
        "10": "Sun", "301": "Moon", "199": "Mercury", "299": "Venus",
        "499": "Mars", "599": "Jupiter", "699": "Saturn", "799": "Uranus",
        "899": "Neptune", "999": "Pluto", "2060;": "Chiron", "1;": "Ceres",
        "2;": "Pallas", "3;": "Juno", "4;": "Vesta",
    }

    def __init__(self, db_path: Optional[str] = None) -> None:
        self.db_path = db_path or self._resolve_database_path()
        self.harvester = JPLHorizonsHarvester(self.db_path)
        self.interpolator = OrbitalManifoldInterpolator(self.db_path)

    @staticmethod
    def _resolve_database_path() -> str:
        env_path = os.environ.get("ASTRO_GT_DB_PATH")
        if env_path and os.path.exists(env_path):
            return env_path
        exe_db = os.path.join(os.path.dirname(sys.executable), "nex_astrometry_cache.duckdb")
        if os.path.exists(exe_db):
            return exe_db
        local_db = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nex_astrometry_cache.duckdb")
        return os.path.abspath(local_db)

    async def provision_epoch_data(self, start_year: int, end_year: int, bodies: Optional[List[str]] = None) -> int:
        count = await self.harvester.harvest_epoch(bodies or list(self.BODY_MAP.keys()), start_year, end_year)
        self.interpolator.refresh_cache()
        return count

    def get_ephemeris(self, target_date: datetime, bodies: Optional[List[str]] = None) -> Dict[str, Any]:
        jd = ZodiacMath.datetime_to_julian_day(target_date)
        cached = self.interpolator.get_cached_bodies()
        allowed = set(bodies) if bodies else None
        placements: Dict[str, Any] = {}
        provenance = "DUCKDB_SPLINE_MANIFOLD"

        for body_id, astro_name in self.BODY_MAP.items():
            if allowed and astro_name not in allowed:
                continue
            try:
                if body_id in cached:
                    lon, lat, speed = self.interpolator.evaluate_position(body_id, jd)
                else:
                    raise ValueError("Body not cached")
            except Exception:
                lon, lat, speed = AnalyticalKernel.evaluate_geocentric_body(astro_name, jd)
                provenance = "ANALYTICAL_IN_MEMORY_KERNEL"

            placements[astro_name] = {
                "longitude_deg": round(lon, 6),
                "latitude_deg": round(lat, 6),
                "speed_deg_per_day": round(speed, 6),
                "is_retrograde": speed < 0.0,
                "zodiac_sign": ZodiacMath.get_sign(lon),
                "zodiac_position": ZodiacMath.format_degree(lon),
            }

        return {
            "meta": {"engine": "NEX_Astro_GT_v0.2", "provenance": provenance, "julian_day": round(jd, 6), "utc_timestamp": target_date.isoformat()},
            "planets": placements,
        }

    def get_tropical_chart(
        self, target_date: datetime, observer_lat: float = 0.0, observer_lon: float = 0.0, house_system: str = "placidus"
    ) -> Dict[str, Any]:
        ephem = self.get_ephemeris(target_date)
        jd = ephem["meta"]["julian_day"]
        planets = ephem["planets"]
        eps_deg = ZodiacMath.compute_obliquity(jd)

        nodes = ZodiacMath.compute_lunar_nodes(jd)
        apogees = ZodiacMath.compute_lunar_apogee_lilith(jd)
        angles_raw = ZodiacMath.compute_angles(jd, observer_lat, observer_lon)
        angles = {
            k: {"longitude_deg": round(v, 6), "zodiac_sign": ZodiacMath.get_sign(v), "zodiac_position": ZodiacMath.format_degree(v)}
            for k, v in angles_raw.items() if k != "RAMC"
        }

        asc_raw = angles_raw["Ascendant"]
        fortune_deg = ZodiacMath.compute_part_of_fortune(
            asc_raw, planets.get("Sun", {}).get("longitude_deg", 0.0), planets.get("Moon", {}).get("longitude_deg", 0.0)
        )
        points = {
            "True_North_Node": {"longitude_deg": round(nodes["True_North_Node"], 6), "zodiac_sign": ZodiacMath.get_sign(nodes["True_North_Node"]), "zodiac_position": ZodiacMath.format_degree(nodes["True_North_Node"])},
            "True_South_Node": {"longitude_deg": round(nodes["True_South_Node"], 6), "zodiac_sign": ZodiacMath.get_sign(nodes["True_South_Node"]), "zodiac_position": ZodiacMath.format_degree(nodes["True_South_Node"])},
            "Mean_North_Node": {"longitude_deg": round(nodes["Mean_North_Node"], 6), "zodiac_sign": ZodiacMath.get_sign(nodes["Mean_North_Node"]), "zodiac_position": ZodiacMath.format_degree(nodes["Mean_North_Node"])},
            "Mean_South_Node": {"longitude_deg": round(nodes["Mean_South_Node"], 6), "zodiac_sign": ZodiacMath.get_sign(nodes["Mean_South_Node"]), "zodiac_position": ZodiacMath.format_degree(nodes["Mean_South_Node"])},
            "True_Lilith": {"longitude_deg": round(apogees["True_Lilith"], 6), "zodiac_sign": ZodiacMath.get_sign(apogees["True_Lilith"]), "zodiac_position": ZodiacMath.format_degree(apogees["True_Lilith"])},
            "Mean_Lilith": {"longitude_deg": round(apogees["Mean_Lilith"], 6), "zodiac_sign": ZodiacMath.get_sign(apogees["Mean_Lilith"]), "zodiac_position": ZodiacMath.format_degree(apogees["Mean_Lilith"])},
            "Part_of_Fortune": {"longitude_deg": round(fortune_deg, 6), "zodiac_sign": ZodiacMath.get_sign(fortune_deg), "zodiac_position": ZodiacMath.format_degree(fortune_deg)},
            "Nodal_Wobble_Arcmin": round(nodes["Nodal_Wobble_Deg"] * 60.0, 2),
        }

        house_res = ZodiacMath.compute_houses(asc_raw, angles_raw["Midheaven"], angles_raw["RAMC"], observer_lat, eps_deg, system=house_system)
        houses = {
            f"House_{h}": {"cusp_longitude_deg": round(c, 6), "zodiac_sign": ZodiacMath.get_sign(c), "zodiac_position": ZodiacMath.format_degree(c)}
            for h, c in house_res["cusps"].items()
        }
        return {
            "meta": {
                "engine": "NEX_Astro_GT_v0.2",
                "provenance": ephem["meta"]["provenance"],
                "license": "AGPL-3.0-or-later / Commercial",
                "julian_day": jd,
                "utc_timestamp": target_date.isoformat(),
                "observer": {"latitude": observer_lat, "longitude": observer_lon},
                "house_system": house_res["system"],
                "polar_fallback_invoked": house_res["polar_fallback_invoked"],
                "fallback_reason": house_res["fallback_reason"],
            },
            "planets": planets,
            "angles": angles,
            "points": points,
            "houses": houses,
            "aspects": AspectEngine.evaluate_aspects(planets),
        }

    def get_synastry(
        self,
        date_a: datetime,
        date_b: datetime,
        lat_a: float = 0.0,
        lon_a: float = 0.0,
        lat_b: float = 0.0,
        lon_b: float = 0.0,
        house_system: str = "placidus",
    ) -> Dict[str, Any]:
        chart_a = self.get_tropical_chart(date_a, lat_a, lon_a, house_system)
        chart_b = self.get_tropical_chart(date_b, lat_b, lon_b, house_system)
        return {
            "chart_a": chart_a,
            "chart_b": chart_b,
            "cross_aspects": AspectEngine.evaluate_cross_aspects(chart_a["planets"], chart_b["planets"]),
        }

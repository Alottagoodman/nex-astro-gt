"""
aspect_engine.py - Angular Harmonic Aspects, Orb Deviations & Applying/Separating.
"""
from __future__ import annotations

from typing import Any, Dict, List


class AspectEngine:
    ASPECT_DEFINITIONS = [
        {"name": "Conjunction", "angle": 0.0, "default_orb": 8.0},
        {"name": "Sextile", "angle": 60.0, "default_orb": 6.0},
        {"name": "Square", "angle": 90.0, "default_orb": 7.0},
        {"name": "Trine", "angle": 120.0, "default_orb": 8.0},
        {"name": "Opposition", "angle": 180.0, "default_orb": 8.0},
        {"name": "Quincunx", "angle": 150.0, "default_orb": 3.0},
    ]

    @staticmethod
    def evaluate_aspects(placements: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
        body_names = [k for k, v in placements.items() if "speed_deg_per_day" in v]
        aspects_list: List[Dict[str, Any]] = []
        n = len(body_names)
        for i in range(n):
            for j in range(i + 1, n):
                b1, b2 = body_names[i], body_names[j]
                lon1, lon2 = placements[b1]["longitude_deg"], placements[b2]["longitude_deg"]
                spd1, spd2 = placements[b1]["speed_deg_per_day"], placements[b2]["speed_deg_per_day"]
                diff = abs(lon1 - lon2) % 360.0
                dist = 360.0 - diff if diff > 180.0 else diff

                for asp in AspectEngine.ASPECT_DEFINITIONS:
                    target_angle = asp["angle"]
                    orb = abs(dist - target_angle)
                    if orb <= asp["default_orb"]:
                        dt = 1.0 / 24.0
                        diff_next = abs(((lon1 + spd1 * dt) % 360.0) - ((lon2 + spd2 * dt) % 360.0)) % 360.0
                        next_dist = 360.0 - diff_next if diff_next > 180.0 else diff_next
                        aspects_list.append({
                            "body_1": b1,
                            "body_2": b2,
                            "aspect": asp["name"],
                            "target_angle": target_angle,
                            "actual_distance": round(dist, 4),
                            "orb_degrees": round(orb, 4),
                            "is_applying": bool(abs(next_dist - target_angle) < orb),
                        })
        return aspects_list

    @staticmethod
    def evaluate_cross_aspects(
        placements_a: Dict[str, Dict[str, Any]],
        placements_b: Dict[str, Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        bodies_a = [k for k, v in placements_a.items() if "longitude_deg" in v]
        bodies_b = [k for k, v in placements_b.items() if "longitude_deg" in v]
        aspects: List[Dict[str, Any]] = []
        for b1 in bodies_a:
            lon1 = placements_a[b1]["longitude_deg"]
            for b2 in bodies_b:
                lon2 = placements_b[b2]["longitude_deg"]
                diff = abs(lon1 - lon2) % 360.0
                dist = 360.0 - diff if diff > 180.0 else diff
                for asp in AspectEngine.ASPECT_DEFINITIONS:
                    orb = abs(dist - asp["angle"])
                    if orb <= asp["default_orb"]:
                        aspects.append({
                            "body_a": b1,
                            "body_b": b2,
                            "aspect": asp["name"],
                            "target_angle": asp["angle"],
                            "actual_distance": round(dist, 4),
                            "orb_degrees": round(orb, 4),
                        })
        return aspects

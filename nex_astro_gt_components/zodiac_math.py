"""
zodiac_math.py - First-Principles Astrometry:
- Placidus Newton-Raphson Semi-Arc Solver with Circumpolar Polar Fallback
- Delaunay-Perturbed True & Mean Lunar Nodes / Black Moon Lilith
- Placidus, Porphyry, Whole Sign, Equal Houses & Part of Fortune
"""
from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any, Dict, Tuple


class ZodiacMath:
    SIGNS = [
        "Aries", "Taurus", "Gemini", "Cancer",
        "Leo", "Virgo", "Libra", "Scorpio",
        "Sagittarius", "Capricorn", "Aquarius", "Pisces",
    ]

    @staticmethod
    def datetime_to_julian_day(dt: datetime) -> float:
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        else:
            dt = dt.astimezone(timezone.utc)
        y, m, d = dt.year, dt.month, dt.day
        if m <= 2:
            y -= 1
            m += 12
        A = math.floor(y / 100)
        B = 2 - A + math.floor(A / 4)
        time_frac = (dt.hour + dt.minute / 60.0 + dt.second / 3600.0 + dt.microsecond / 3.6e9) / 24.0
        return math.floor(365.25 * (y + 4716)) + math.floor(30.6001 * (m + 1)) + d + time_frac + B - 1524.5

    @staticmethod
    def get_sign(longitude: float) -> str:
        return ZodiacMath.SIGNS[int((longitude % 360.0) // 30)]

    @staticmethod
    def format_degree(longitude: float) -> str:
        norm = longitude % 360.0
        sign = ZodiacMath.get_sign(norm)
        rem = norm % 30.0
        deg = int(rem)
        minute = int((rem - deg) * 60.0)
        sec = int(round(((rem - deg) * 60.0 - minute) * 60.0))
        if sec == 60:
            sec = 0
            minute += 1
        if minute == 60:
            minute = 0
            deg += 1
        return f"{deg:02d}° {sign} {minute:02d}' {sec:02d}\""

    @staticmethod
    def compute_obliquity(jd: float) -> float:
        T = (jd - 2451545.0) / 36525.0
        return 23.43929111 - (46.8150 * T) / 3600.0 - (0.00059 * T**2) / 3600.0 + (0.001813 * T**3) / 3600.0

    @staticmethod
    def compute_lunar_nodes(jd: float) -> Dict[str, float]:
        T = (jd - 2451545.0) / 36525.0
        D = 297.8501921 + 445267.1114034 * T - 0.0018819 * T**2 + (T**3) / 545868.0
        M = 357.5291092 + 35999.0502909 * T - 0.0001536 * T**2 + (T**3) / 24490000.0
        F = 93.2720950 + 483202.0175233 * T - 0.0036539 * T**2 - (T**3) / 3526000.0
        omega_mean = 125.04452 - 1934.136261 * T + 0.0020708 * T**2 + (T**3) / 450000.0

        delta_omega = (
            -1.4979 * math.sin(math.radians(2.0 * (D - F)))
            - 0.1500 * math.sin(math.radians(M))
            - 0.1226 * math.sin(math.radians(2.0 * D))
            + 0.1176 * math.sin(math.radians(2.0 * F))
            - 0.0801 * math.sin(math.radians(2.0 * (D - M)))
        )
        mean_north = omega_mean % 360.0
        true_north = (omega_mean + delta_omega) % 360.0
        return {
            "Mean_North_Node": mean_north,
            "Mean_South_Node": (mean_north + 180.0) % 360.0,
            "True_North_Node": true_north,
            "True_South_Node": (true_north + 180.0) % 360.0,
            "Nodal_Wobble_Deg": round(delta_omega, 6),
        }

    @staticmethod
    def compute_lunar_apogee_lilith(jd: float) -> Dict[str, float]:
        T = (jd - 2451545.0) / 36525.0
        mean_apogee = (83.3532465 + 4069.0137287 * T - 0.0103200 * T**2 - (T**3) / 80053.0) % 360.0
        D = 297.8501921 + 445267.1114034 * T
        M = 357.5291092 + 35999.0502909 * T
        M_prime = 134.9633964 + 477198.8675055 * T

        delta_apogee = (
            12.98 * math.sin(math.radians(2.0 * (D - mean_apogee)))
            + 2.50 * math.sin(math.radians(2.0 * D))
            - 1.44 * math.sin(math.radians(2.0 * (D - M_prime)))
            - 0.62 * math.sin(math.radians(M))
        )
        return {
            "Mean_Lilith": mean_apogee,
            "True_Lilith": (mean_apogee + delta_apogee) % 360.0,
            "Apogee_Evection_Deg": round(delta_apogee, 6),
        }

    @staticmethod
    def compute_angles(jd: float, lat_deg: float, lon_deg: float) -> Dict[str, float]:
        T = (jd - 2451545.0) / 36525.0
        eps_rad = math.radians(ZodiacMath.compute_obliquity(jd))
        gmst_deg = 280.46061837 + 360.98564736629 * (jd - 2451545.0) + 0.000387933 * T**2 - (T**3) / 38710000.0
        ramc_deg = (gmst_deg + lon_deg) % 360.0
        ramc_rad, lat_rad = math.radians(ramc_deg), math.radians(lat_deg)

        mc_deg = math.degrees(math.atan2(math.sin(ramc_rad), math.cos(ramc_rad) * math.cos(eps_rad))) % 360.0
        y = math.cos(ramc_rad)
        x = -math.sin(ramc_rad) * math.cos(eps_rad) - math.tan(lat_rad) * math.sin(eps_rad)
        asc_deg = math.degrees(math.atan2(y, x)) % 360.0

        return {
            "Ascendant": asc_deg,
            "Midheaven": mc_deg,
            "Descendant": (asc_deg + 180.0) % 360.0,
            "Imum_Coeli": (mc_deg + 180.0) % 360.0,
            "RAMC": ramc_deg,
        }

    @staticmethod
    def _ecliptic_to_equatorial(lon_rad: float, eps_rad: float) -> Tuple[float, float]:
        delta = math.asin(max(-1.0, min(1.0, math.sin(eps_rad) * math.sin(lon_rad))))
        alpha = math.atan2(math.sin(lon_rad) * math.cos(eps_rad), math.cos(lon_rad)) % (2.0 * math.pi)
        return alpha, delta

    @staticmethod
    def _solve_placidus_cusp(
        target_f: float, is_diurnal: bool, ramc_rad: float, eps_rad: float, lat_rad: float, seed_lon_deg: float
    ) -> float:
        raic_rad = (ramc_rad + math.pi) % (2.0 * math.pi)
        lambda_val = math.radians(seed_lon_deg)
        for _ in range(25):
            alpha, delta = ZodiacMath._ecliptic_to_equatorial(lambda_val, eps_rad)
            tan_phi_tan_delta = math.tan(lat_rad) * math.tan(delta)
            if abs(tan_phi_tan_delta) >= 1.0:
                return seed_lon_deg
            diurnal_semi = math.acos(-tan_phi_tan_delta)
            nocturnal_semi = math.pi - diurnal_semi
            target_alpha = (ramc_rad + target_f * diurnal_semi) % (2.0 * math.pi) if is_diurnal else (raic_rad - target_f * nocturnal_semi) % (2.0 * math.pi)
            f_val = (alpha - target_alpha + math.pi) % (2.0 * math.pi) - math.pi
            if abs(f_val) < 1e-8:
                return math.degrees(lambda_val) % 360.0

            h = 1e-5
            alpha_h, delta_h = ZodiacMath._ecliptic_to_equatorial(lambda_val + h, eps_rad)
            tan_h = math.tan(lat_rad) * math.tan(delta_h)
            if abs(tan_h) >= 1.0:
                return seed_lon_deg
            d_semi_h = math.acos(-tan_h)
            target_alpha_h = (ramc_rad + target_f * d_semi_h) if is_diurnal else (raic_rad - target_f * (math.pi - d_semi_h))
            f_val_h = (alpha_h - (target_alpha_h % (2.0 * math.pi)) + math.pi) % (2.0 * math.pi) - math.pi
            f_prime = (f_val_h - f_val) / h
            if abs(f_prime) < 1e-12:
                break
            lambda_val = (lambda_val - f_val / f_prime) % (2.0 * math.pi)
        return math.degrees(lambda_val) % 360.0

    @staticmethod
    def compute_houses(
        asc_deg: float, mc_deg: float, ramc_deg: float, lat_deg: float, eps_deg: float, system: str = "placidus"
    ) -> Dict[str, Any]:
        system_lower = system.lower()
        cusps: Dict[int, float] = {}
        if system_lower == "whole_sign":
            sign_start = math.floor(asc_deg / 30.0) * 30.0
            for i in range(12):
                cusps[i + 1] = (sign_start + i * 30.0) % 360.0
        elif system_lower == "equal":
            for i in range(12):
                cusps[i + 1] = (asc_deg + i * 30.0) % 360.0
        elif system_lower == "porphyry":
            ic_deg = (mc_deg + 180.0) % 360.0
            d1 = ((asc_deg - mc_deg) % 360.0) / 3.0
            d2 = ((ic_deg - asc_deg) % 360.0) / 3.0
            cusps[10], cusps[11], cusps[12] = mc_deg, (mc_deg + d1) % 360.0, (mc_deg + 2.0 * d1) % 360.0
            cusps[1], cusps[2], cusps[3] = asc_deg, (asc_deg + d2) % 360.0, (asc_deg + 2.0 * d2) % 360.0
            cusps[4], cusps[5], cusps[6] = ic_deg, (cusps[11] + 180.0) % 360.0, (cusps[12] + 180.0) % 360.0
            cusps[7], cusps[8], cusps[9] = (asc_deg + 180.0) % 360.0, (cusps[2] + 180.0) % 360.0, (cusps[3] + 180.0) % 360.0
        else:
            if abs(lat_deg) >= 66.5:
                porph = ZodiacMath.compute_houses(asc_deg, mc_deg, ramc_deg, lat_deg, eps_deg, system="porphyry")
                return {
                    "cusps": porph["cusps"],
                    "system": "placidus",
                    "polar_fallback_invoked": True,
                    "fallback_reason": f"Polar latitude ({lat_deg}°) exceeds Placidus semi-arc boundary (66.5°). Fell back to Porphyry.",
                }
            porph = ZodiacMath.compute_houses(asc_deg, mc_deg, ramc_deg, lat_deg, eps_deg, system="porphyry")["cusps"]
            ramc_rad, eps_rad, lat_rad = math.radians(ramc_deg), math.radians(eps_deg), math.radians(lat_deg)
            cusps[10] = mc_deg
            cusps[11] = ZodiacMath._solve_placidus_cusp(1.0 / 3.0, True, ramc_rad, eps_rad, lat_rad, porph[11])
            cusps[12] = ZodiacMath._solve_placidus_cusp(2.0 / 3.0, True, ramc_rad, eps_rad, lat_rad, porph[12])
            cusps[1] = asc_deg
            cusps[2] = ZodiacMath._solve_placidus_cusp(2.0 / 3.0, False, ramc_rad, eps_rad, lat_rad, porph[2])
            cusps[3] = ZodiacMath._solve_placidus_cusp(1.0 / 3.0, False, ramc_rad, eps_rad, lat_rad, porph[3])
            cusps[4] = (mc_deg + 180.0) % 360.0
            cusps[5] = (cusps[11] + 180.0) % 360.0
            cusps[6] = (cusps[12] + 180.0) % 360.0
            cusps[7] = (asc_deg + 180.0) % 360.0
            cusps[8] = (cusps[2] + 180.0) % 360.0
            cusps[9] = (cusps[3] + 180.0) % 360.0
        return {"cusps": cusps, "system": system_lower, "polar_fallback_invoked": False, "fallback_reason": None}

    @staticmethod
    def compute_part_of_fortune(asc_deg: float, sun_deg: float, moon_deg: float) -> float:
        is_day = ((sun_deg - asc_deg) % 360.0) > 180.0
        return (asc_deg + moon_deg - sun_deg) % 360.0 if is_day else (asc_deg + sun_deg - moon_deg) % 360.0

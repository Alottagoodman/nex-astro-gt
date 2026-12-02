"""
analytical_kernel.py - Hardened In-Memory Analytical Celestial Mechanics Kernel.
- Jean Meeus Ch. 25 Tropical Solar Engine (Venus/Jupiter Perturbations)
- Truncated Chapront ELP2000-82 Lunar Theory
- J2000.0 Dynamical Vector Subtraction with Single-Pass Date Precession
- Minor Bodies: Pluto, Chiron, Ceres, Pallas, Juno, Vesta
"""
from __future__ import annotations

import math
from typing import Tuple


class AnalyticalKernel:
    PLANETARY_ELEMENTS = {
        "Mercury": {
            "base": [0.38709843, 0.20563661, 7.00559432, 252.25166724, 77.45771895, 48.33961819],
            "rates": [0.00000000, 0.00002123, -0.00590158, 149472.67486623, 0.15940013, -0.12214182],
        },
        "Venus": {
            "base": [0.72332102, 0.00676399, 3.39777545, 181.97970850, 131.76755713, 76.67261496],
            "rates": [-0.00000026, -0.00005107, 0.00043494, 58517.81560260, 0.05679648, -0.27274174],
        },
        "Mars": {
            "base": [1.52371243, 0.09336511, 1.85181869, -4.56813164, -23.91744784, 49.71320984],
            "rates": [0.00000097, 0.00009149, -0.00724757, 19140.29934243, 0.45223625, -0.26852431],
        },
        "Jupiter": {
            "base": [5.20248019, 0.04853590, 1.29861416, 34.33479152, 14.27495244, 100.29282654],
            "rates": [-0.00002864, 0.00018026, -0.00322699, 3034.90371757, 0.18199196, 0.13024619],
        },
        "Saturn": {
            "base": [9.54149883, 0.05550825, 2.49424102, 50.07571329, 92.86136063, 113.63998702],
            "rates": [-0.00003065, -0.00032044, 0.00451969, 1222.11494724, 0.54179478, -0.25015002],
        },
        "Uranus": {
            "base": [19.18797948, 0.04685740, 0.77298127, 314.20276625, 172.43404441, 73.96250215],
            "rates": [-0.00020455, -0.00001550, -0.00180155, 428.49512595, 0.09266985, 0.05739699],
        },
        "Neptune": {
            "base": [30.06952752, 0.00895439, 1.77005520, 304.22289287, 46.68158724, 131.78635853],
            "rates": [0.00006447, 0.00000818, 0.00022400, 218.46515314, 0.01009938, -0.00606302],
        },
        "Pluto": {
            "base": [39.48686035, 0.24885238, 17.14104260, 238.96535011, 224.09702598, 110.30167986],
            "rates": [0.00449751, 0.00006016, 0.00000501, 145.18042903, -0.00968827, -0.00809981],
        },
        "Chiron": {"base": [13.700, 0.383, 6.93, 120.0, 339.6, 209.3], "rates": [0.0, 0.0, 0.0, 710.0, 0.1, 0.0]},
        "Ceres": {"base": [2.767, 0.076, 10.59, 150.0, 73.1, 80.3], "rates": [0.0, 0.0, 0.0, 7810.0, 0.2, -0.1]},
        "Pallas": {"base": [2.772, 0.231, 34.84, 180.0, 310.2, 173.1], "rates": [0.0, 0.0, 0.0, 7790.0, 0.1, -0.2]},
        "Juno": {"base": [2.670, 0.256, 12.98, 200.0, 248.1, 169.9], "rates": [0.0, 0.0, 0.0, 8240.0, 0.2, -0.1]},
        "Vesta": {"base": [2.362, 0.089, 7.14, 220.0, 150.6, 103.8], "rates": [0.0, 0.0, 0.0, 9900.0, 0.2, -0.1]},
    }

    RESONANCE_TERMS = {
        "Jupiter": [(-0.3314, 2, -5, 67.6), (0.0628, 1, -2, 23.7), (-0.0436, 0, 1, 14.3), (0.0383, 2, -4, 43.1)],
        "Saturn": [(0.8122, -2, 5, -67.6), (-0.1706, -1, 2, -23.7), (0.1488, 0, 1, 114.3), (-0.0874, -2, 4, -43.1)],
        "Uranus": [(0.0892, 0, 1, 0.0), (0.0543, 0, 2, 0.0)],
        "Neptune": [(0.0421, 0, 1, 0.0)],
        "Pluto": [(0.3500, 0, 0, 0.0)],
    }

    MOON_LONGITUDE_SERIES = [
        (6.288774, 0, 0, 1, 0), (1.274027, 2, 0, -1, 0), (0.658314, 2, 0, 0, 0),
        (0.213618, 0, 0, 2, 0), (-0.185116, 0, 1, 0, 0), (-0.114332, 0, 0, 0, 2),
        (0.058793, 2, 0, -2, 0), (0.057066, 2, -1, -1, 0), (0.053322, 2, 0, 1, 0),
        (0.045758, 2, -1, 0, 0), (-0.040923, 0, 1, -1, 0), (-0.034720, 1, 0, 0, 0),
        (-0.030383, 0, 1, 1, 0), (0.015327, 2, 0, 0, -2), (-0.012528, 2, 1, -1, 0),
        (0.010980, 2, 1, 0, 0), (0.010675, 4, 0, -1, 0), (0.010034, 0, 0, 3, 0),
        (0.008548, 4, 0, -2, 0), (-0.007888, 2, -1, 1, 0), (-0.006766, 1, 0, 1, 0),
        (-0.005163, 1, 0, -1, 0), (0.004987, 2, 0, -3, 0), (0.004036, 2, 0, 2, 0),
        (0.003861, 4, 0, 0, 0),
    ]

    MOON_LATITUDE_SERIES = [
        (5.128122, 0, 0, 0, 1), (0.280602, 0, 0, 1, 1), (0.277693, 0, 0, 1, -1),
        (0.173238, 2, 0, 0, -1), (0.055413, 2, 0, -1, 1), (0.046271, 2, 0, -1, -1),
        (0.032573, 2, 0, 0, 1), (0.017198, 0, 0, 2, 1), (0.009266, 2, 0, 1, -1),
        (0.008822, 0, 0, 2, -1), (0.008216, 2, -1, 0, -1), (0.004324, 2, 0, -2, -1),
        (0.004200, 2, 0, 1, 1),
    ]

    @staticmethod
    def _solve_kepler(M_rad: float, e: float) -> float:
        E = M_rad
        for _ in range(25):
            f = E - e * math.sin(E) - M_rad
            if abs(f) < 1e-12:
                break
            E -= f / (1.0 - e * math.cos(E))
        return E

    @staticmethod
    def compute_earth_sun_j2000(T: float) -> Tuple[float, float, float, float]:
        precession_deg = 1.396971 * T + 0.000308 * (T ** 2)
        L0 = 280.46646 + 36000.76983 * T + 0.0003032 * (T ** 2)
        M = 357.52911 + 35999.05029 * T - 0.0001537 * (T ** 2)
        M_rad = math.radians(M % 360.0)
        e = 0.016708634 - 0.000042037 * T - 0.0000001267 * (T ** 2)

        C = (
            (1.914602 - 0.004817 * T - 0.000014 * (T ** 2)) * math.sin(M_rad)
            + (0.019993 - 0.000101 * T) * math.sin(2.0 * M_rad)
            + 0.000289 * math.sin(3.0 * M_rad)
        )
        true_long = L0 + C
        A1 = math.radians(299.10 + 407.09 * T)
        A2 = math.radians(157.84 + 72001.53 * T)
        A3 = math.radians(267.54 + 71998.73 * T)
        A4 = math.radians(315.6 + 893.3 * T)
        perturbations = 0.0048 * math.cos(A1) + 0.0055 * math.cos(A2) + 0.0072 * math.cos(A3) + 0.0018 * math.sin(A4)

        omega = math.radians(125.04 - 1934.136 * T)
        sun_apparent_lon_date = (true_long + perturbations - 0.00569 - 0.00478 * math.sin(omega)) % 360.0
        radius_au = 1.000001018 * (1.0 - e * e) / (1.0 + e * math.cos(math.radians(M + C)))

        sun_geometric_j2000 = (true_long + perturbations - precession_deg) % 360.0
        earth_helio_lon_j2000 = math.radians((sun_geometric_j2000 + 180.0) % 360.0)
        return radius_au * math.cos(earth_helio_lon_j2000), radius_au * math.sin(earth_helio_lon_j2000), 0.0, sun_apparent_lon_date

    @staticmethod
    def compute_heliocentric_3d(body: str, T: float) -> Tuple[float, float, float]:
        elem = AnalyticalKernel.PLANETARY_ELEMENTS[body]
        base, rates = elem["base"], elem["rates"]
        a, e, I_deg = base[0] + rates[0] * T, base[1] + rates[1] * T, base[2] + rates[2] * T
        L_deg, peri_deg, node_deg = base[3] + rates[3] * T, base[4] + rates[4] * T, base[5] + rates[5] * T

        M_jup = math.radians((34.33479 + 3034.9037 * T - 14.27495) % 360.0)
        M_sat = math.radians((50.07571 + 1222.1149 * T - 92.86136) % 360.0)
        E_rad = AnalyticalKernel._solve_kepler(math.radians((L_deg - peri_deg) % 360.0), e)

        x_prime = a * (math.cos(E_rad) - e)
        y_prime = a * math.sqrt(max(0.0, 1.0 - e * e)) * math.sin(E_rad)
        r = math.sqrt(x_prime**2 + y_prime**2)
        u = math.atan2(y_prime, x_prime) + math.radians(peri_deg - node_deg)

        if body in AnalyticalKernel.RESONANCE_TERMS:
            for coeff, j, s, phase in AnalyticalKernel.RESONANCE_TERMS[body]:
                u += math.radians(coeff * math.sin(j * M_jup + s * M_sat + math.radians(phase)))

        I_rad, node_rad = math.radians(I_deg), math.radians(node_deg)
        X = r * (math.cos(node_rad) * math.cos(u) - math.sin(node_rad) * math.sin(u) * math.cos(I_rad))
        Y = r * (math.sin(node_rad) * math.cos(u) + math.cos(node_rad) * math.sin(u) * math.cos(I_rad))
        Z = r * (math.sin(u) * math.sin(I_rad))
        return X, Y, Z

    @staticmethod
    def compute_moon_coordinates(T: float) -> Tuple[float, float, float]:
        D = math.radians((297.8501921 + 445267.1114034 * T) % 360.0)
        M = math.radians((357.5291092 + 35999.0502909 * T) % 360.0)
        M_prime = math.radians((134.9633964 + 477198.8675055 * T) % 360.0)
        F = math.radians((93.2720950 + 483202.0175233 * T) % 360.0)
        L_prime = (218.3164477 + 481267.88123421 * T) % 360.0

        lon_perturb = sum(c * math.sin(d * D + m * M + mp * M_prime + f * F) for c, d, m, mp, f in AnalyticalKernel.MOON_LONGITUDE_SERIES)
        lat_perturb = sum(c * math.sin(d * D + m * M + mp * M_prime + f * F) for c, d, m, mp, f in AnalyticalKernel.MOON_LATITUDE_SERIES)
        return (L_prime + lon_perturb) % 360.0, lat_perturb, 385000.56 - 20905.35 * math.cos(M_prime)

    @staticmethod
    def _evaluate_geocentric_state_at_epoch(body: str, T: float) -> Tuple[float, float]:
        precession_deg = 1.396971 * T + 0.000308 * (T ** 2)
        if body == "Sun":
            return AnalyticalKernel.compute_earth_sun_j2000(T)[3], 0.0
        if body == "Moon":
            lon, lat, _ = AnalyticalKernel.compute_moon_coordinates(T)
            return lon % 360.0, lat

        X_p, Y_p, Z_p = AnalyticalKernel.compute_heliocentric_3d(body, T)
        X_e, Y_e, Z_e, _ = AnalyticalKernel.compute_earth_sun_j2000(T)
        X_geo, Y_geo, Z_geo = X_p - X_e, Y_p - Y_e, Z_p - Z_e

        lon_j2000 = math.degrees(math.atan2(Y_geo, X_geo)) % 360.0
        lat = math.degrees(math.atan2(Z_geo, math.sqrt(X_geo**2 + Y_geo**2)))
        return (lon_j2000 + precession_deg) % 360.0, lat

    @staticmethod
    def evaluate_geocentric_body(body: str, jd: float) -> Tuple[float, float, float]:
        T = (jd - 2451545.0) / 36525.0
        lon, lat = AnalyticalKernel._evaluate_geocentric_state_at_epoch(body, T)
        T_next = (jd + (1.0 / 24.0) - 2451545.0) / 36525.0
        lon_next, _ = AnalyticalKernel._evaluate_geocentric_state_at_epoch(body, T_next)
        speed = ((lon_next - lon + 180.0) % 360.0 - 180.0) * 24.0
        return lon, lat, speed

"""
orbital_manifold.py - Pure-NumPy Thomas-Algorithm Cubic Spline + DuckDB Cache Reader.
"""
from __future__ import annotations

from typing import Dict, List, Tuple, Union
import duckdb
import numpy as np


class NativeCubicSpline:
    """Zero-SciPy Natural Cubic Spline ($O(N)$ Thomas Algorithm)."""

    def __init__(self, x: np.ndarray, y: np.ndarray) -> None:
        self.x = np.asarray(x, dtype=np.float64)
        self.y = np.asarray(y, dtype=np.float64)
        n = len(self.x)
        if n < 3:
            raise ValueError("At least 3 knots required for orbital cubic spline.")

        h = np.diff(self.x)
        dy = np.diff(self.y)
        alpha = np.zeros(n, dtype=np.float64)
        for i in range(1, n - 1):
            alpha[i] = 3.0 * (dy[i] / h[i] - dy[i - 1] / h[i - 1])

        l = np.ones(n, dtype=np.float64)
        mu = np.zeros(n, dtype=np.float64)
        z = np.zeros(n, dtype=np.float64)
        for i in range(1, n - 1):
            l[i] = 2.0 * (self.x[i + 1] - self.x[i - 1]) - h[i - 1] * mu[i - 1]
            mu[i] = h[i] / l[i]
            z[i] = (alpha[i] - h[i - 1] * z[i - 1]) / l[i]

        c = np.zeros(n, dtype=np.float64)
        for j in range(n - 2, -1, -1):
            c[j] = z[j] - mu[j] * c[j + 1]

        self.a = self.y[:-1]
        self.b = dy / h - h * (2.0 * c[:-1] + c[1:]) / 3.0
        self.c = c[:-1]
        self.d = (c[1:] - c[:-1]) / (3.0 * h)
        self.n_intervals = n - 1

    def __call__(self, x_val: Union[float, np.ndarray], nu: int = 0) -> Union[float, np.ndarray]:
        arr = np.asarray(x_val, dtype=np.float64)
        is_scalar = arr.ndim == 0
        x_flat = np.atleast_1d(arr)
        idx = np.clip(np.searchsorted(self.x, x_flat) - 1, 0, self.n_intervals - 1)
        dx = x_flat - self.x[idx]

        if nu == 0:
            res = self.a[idx] + self.b[idx] * dx + self.c[idx] * (dx ** 2) + self.d[idx] * (dx ** 3)
        elif nu == 1:
            res = self.b[idx] + 2.0 * self.c[idx] * dx + 3.0 * self.d[idx] * (dx ** 2)
        elif nu == 2:
            res = 2.0 * self.c[idx] + 6.0 * self.d[idx] * dx
        else:
            res = np.zeros_like(x_flat)
        return float(res[0]) if is_scalar else res


class OrbitalManifoldInterpolator:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        self.splines: Dict[str, dict] = {}
        self.available_bodies: List[str] = []
        self.refresh_cache()

    def refresh_cache(self) -> None:
        self.splines.clear()
        with duckdb.connect(self.db_path) as conn:
            bodies = conn.execute("SELECT DISTINCT body_id FROM ephemeris").fetchall()
            self.available_bodies = [b[0] for b in bodies]
            for body in self.available_bodies:
                rows = conn.execute(
                    "SELECT jd, longitude, latitude FROM ephemeris WHERE body_id = ? ORDER BY jd ASC",
                    [body],
                ).fetchall()
                if len(rows) < 3:
                    continue
                jd_array = np.array([r[0] for r in rows], dtype=np.float64)
                lon_deg = np.array([r[1] for r in rows], dtype=np.float64)
                lat_deg = np.array([r[2] for r in rows], dtype=np.float64)
                unwrapped_lon_rad = np.unwrap(np.deg2rad(lon_deg))
                self.splines[body] = {
                    "lon_rad_spline": NativeCubicSpline(jd_array, unwrapped_lon_rad),
                    "lat_spline": NativeCubicSpline(jd_array, lat_deg),
                    "min_jd": float(jd_array[0]),
                    "max_jd": float(jd_array[-1]),
                }

    def get_cached_bodies(self) -> List[str]:
        return self.available_bodies

    def evaluate_position(self, body_id: str, target_jd: float) -> Tuple[float, float, float]:
        if body_id not in self.splines:
            raise ValueError(f"Body {body_id} not in cached manifold.")
        manifold = self.splines[body_id]
        if not (manifold["min_jd"] <= target_jd <= manifold["max_jd"]):
            raise ValueError(f"JD {target_jd} exceeds bounds ({manifold['min_jd']} to {manifold['max_jd']}).")
        lon_deg = float(np.rad2deg(manifold["lon_rad_spline"](target_jd)) % 360.0)
        lat_deg = float(manifold["lat_spline"](target_jd))
        speed_deg = float(np.rad2deg(manifold["lon_rad_spline"](target_jd, nu=1)))
        return lon_deg, lat_deg, speed_deg

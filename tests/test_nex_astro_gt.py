"""
test_nex_astro_gt.py - 8/8 Acceptance & Verification Suite for nex-astro-gt.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import nex_astro_gt
import nex_astro_gt_components as _comp


class TestNexAstroGT(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.tmp_dir.name) / "test_ephem.duckdb")
        self.engine = nex_astro_gt.NEX_Astro_GT(db_path=self.db_path)

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_01_analytical_kernel_sun_and_moon(self) -> None:
        jd = _comp.ZodiacMath.datetime_to_julian_day(datetime(2000, 1, 1, 12, 0, tzinfo=timezone.utc))
        sun_lon, sun_lat, sun_spd = _comp.AnalyticalKernel.evaluate_geocentric_body("Sun", jd)
        moon_lon, _, moon_spd = _comp.AnalyticalKernel.evaluate_geocentric_body("Moon", jd)
        self.assertTrue(279.0 < sun_lon < 282.0)
        self.assertAlmostEqual(sun_lat, 0.0, places=5)
        self.assertTrue(0.9 < sun_spd < 1.1)
        self.assertTrue(0.0 <= moon_lon < 360.0)
        self.assertTrue(11.0 < moon_spd < 16.0)

    def test_02_native_cubic_spline_and_phase_unwrap(self) -> None:
        x = np.array([0.0, 1.0, 2.0, 3.0, 4.0])
        y = np.array([358.0, 359.0, 0.0, 1.0, 2.0])
        unwrapped = np.unwrap(np.deg2rad(y))
        spline = _comp.NativeCubicSpline(x, unwrapped)
        val_deg = float(np.rad2deg(spline(2.5)) % 360.0)
        spd_deg = float(np.rad2deg(spline(2.5, nu=1)))
        self.assertAlmostEqual(val_deg, 0.5, places=3)
        self.assertAlmostEqual(spd_deg, 1.0, places=2)

    def test_03_placidus_and_polar_fallback(self) -> None:
        dt = datetime(1990, 6, 15, 14, 30, tzinfo=timezone.utc)
        chart_nyc = self.engine.get_tropical_chart(dt, 40.7128, -74.0060, "placidus")
        self.assertFalse(chart_nyc["meta"]["polar_fallback_invoked"])
        self.assertEqual(len(chart_nyc["houses"]), 12)

        chart_polar = self.engine.get_tropical_chart(dt, 72.0, 25.0, "placidus")
        self.assertTrue(chart_polar["meta"]["polar_fallback_invoked"])
        self.assertIn("Porphyry", chart_polar["meta"]["fallback_reason"])

    def test_04_lunar_nodes_lilith_and_fortune(self) -> None:
        dt = datetime(1995, 3, 21, 0, 0, tzinfo=timezone.utc)
        chart = self.engine.get_tropical_chart(dt, 34.0522, -118.2437)
        for key in ("True_North_Node", "Mean_North_Node", "True_Lilith", "Mean_Lilith", "Part_of_Fortune"):
            self.assertIn(key, chart["points"])
            self.assertTrue(0.0 <= chart["points"][key]["longitude_deg"] < 360.0)

    def test_05_aspect_engine_applying_vs_separating(self) -> None:
        placements = {
            "Sun": {"longitude_deg": 100.0, "speed_deg_per_day": 1.0},
            "Moon": {"longitude_deg": 98.0, "speed_deg_per_day": 13.0},
        }
        aspects = _comp.AspectEngine.evaluate_aspects(placements)
        self.assertEqual(len(aspects), 1)
        self.assertEqual(aspects[0]["aspect"], "Conjunction")
        self.assertTrue(aspects[0]["is_applying"])

    def test_06_synastry_cross_aspects(self) -> None:
        d1 = datetime(1990, 6, 15, 14, 30, tzinfo=timezone.utc)
        d2 = datetime(1992, 11, 3, 8, 15, tzinfo=timezone.utc)
        syn = self.engine.get_synastry(d1, d2, 40.71, -74.0, 34.05, -118.24)
        self.assertIn("chart_a", syn)
        self.assertIn("chart_b", syn)
        self.assertIsInstance(syn["cross_aspects"], list)

    def test_07_ephemeris_body_filtering(self) -> None:
        dt = datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc)
        ephem = self.engine.get_ephemeris(dt, bodies=["Sun", "Mars"])
        self.assertEqual(set(ephem["planets"].keys()), {"Sun", "Mars"})

    def test_08_cli_roundtrip(self) -> None:
        cli_path = _REPO_ROOT / "nex_astro_gt.py"
        proc = subprocess.run(
            [sys.executable, str(cli_path), "ephemeris", "--utc", "2026-12-02T12:00:00Z", "--bodies", "Sun", "--db", self.db_path],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, f"CLI stderr: {proc.stderr}")
        payload = json.loads(proc.stdout)
        self.assertIn("Sun", payload["planets"])


if __name__ == "__main__":
    unittest.main()

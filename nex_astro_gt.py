#!/usr/bin/env python3
"""
nex_astro_gt.py - Pure Orchestrator Shell & CLI Entrypoint (<= 150 LOC Ceiling).
Zero-GPL NASA JPL Horizons Ephemeris & Tropical Astrometry Engine.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import datetime, timezone
from typing import List, Optional

import nex_astro_gt_components as _comp
from nex_init.router import install_parent_proxy

__version__ = "0.2.0"

NEX_Astro_GT = _comp.NEX_Astro_GT
AnalyticalKernel = _comp.AnalyticalKernel
ZodiacMath = _comp.ZodiacMath
AspectEngine = _comp.AspectEngine
NativeCubicSpline = _comp.NativeCubicSpline
OrbitalManifoldInterpolator = _comp.OrbitalManifoldInterpolator
JPLHorizonsHarvester = _comp.JPLHorizonsHarvester


def parse_iso_utc(raw: str) -> datetime:
    cleaned = raw.strip().replace("Z", "+00:00")
    dt = datetime.fromisoformat(cleaned)
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="nex-astro-gt",
        description="Zero-GPL NASA JPL Horizons Ephemeris & Tropical Astrometry Engine.",
    )
    sub = parser.add_subparsers(dest="subcommand", required=True)

    p_chart = sub.add_parser("chart", help="Compute full tropical chart as JSON.")
    p_chart.add_argument("--utc", required=True, help="ISO-8601 UTC timestamp (e.g. 1990-06-15T14:30:00Z)")
    p_chart.add_argument("--lat", type=float, default=0.0, help="Observer latitude in degrees.")
    p_chart.add_argument("--lon", type=float, default=0.0, help="Observer longitude in degrees.")
    p_chart.add_argument("--houses", default="placidus", choices=["placidus", "porphyry", "whole_sign", "equal"])
    p_chart.add_argument("--db", default=None, help="Optional DuckDB ephemeris cache path.")

    p_ephem = sub.add_parser("ephemeris", help="Compute geocentric ephemeris positions.")
    p_ephem.add_argument("--utc", required=True, help="ISO-8601 UTC timestamp.")
    p_ephem.add_argument("--bodies", nargs="*", default=None, help="Optional body names (e.g. Sun Moon Mars).")
    p_ephem.add_argument("--db", default=None, help="Optional DuckDB ephemeris cache path.")

    p_prov = sub.add_parser("provision", help="Harvest NASA JPL Horizons trajectories into DuckDB.")
    p_prov.add_argument("--start-year", type=int, default=1900)
    p_prov.add_argument("--end-year", type=int, default=2100)
    p_prov.add_argument("--db", default=None, help="Optional DuckDB ephemeris cache path.")

    return parser


def run_cli(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    engine = NEX_Astro_GT(db_path=args.db)

    if args.subcommand == "chart":
        result = engine.get_tropical_chart(
            parse_iso_utc(args.utc),
            observer_lat=args.lat,
            observer_lon=args.lon,
            house_system=args.houses,
        )
        sys.stdout.write(json.dumps(result, indent=2) + "\n")
        return 0

    if args.subcommand == "ephemeris":
        result = engine.get_ephemeris(parse_iso_utc(args.utc), bodies=args.bodies)
        sys.stdout.write(json.dumps(result, indent=2) + "\n")
        return 0

    if args.subcommand == "provision":
        asyncio.run(engine.provision_epoch_data(args.start_year, args.end_year))
        return 0

    return 1


def main() -> None:
    sys.exit(run_cli(sys.argv[1:]))


__getattr__, __dir__, __all__ = install_parent_proxy(globals(), __file__, __name__)

if __name__ == "__main__":
    main()

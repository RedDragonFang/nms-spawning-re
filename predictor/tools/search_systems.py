#!/usr/bin/env python3
"""Search star systems near a region for ships, offline.

For every address in the search box this computes, from the address alone:
  race, economy, wealth, conflict          galaxy.system_key_attributes
  civilian ship pool (21 seeds + types)    system_rng.civilian_pool   (live-verified)
  the Exotic's parts                       descriptors.select on s-class_proc
  the system's crash-site Sentinel seed    system_rng.sentinel_seed   (live-verified)
  planet biomes, subtypes, start planet    planets.planet_biomes      (live-verified 16/16)

Only system indices that exist are searched: 1..count, where count comes from
the ported galaxy-map generator (galaxy_map.region_system_count, matches the
game exactly). Guide stars are 1..120, the black hole 121, the Atlas 122.
Purple systems (1000+) are not searched. Station arrival order is not
deterministic.

Examples:
  search_systems.py --region -1744 -4 356 --radius 0 --systems 1-300 --exotic-part _WINGS_C
  search_systems.py --region -1744 -4 356 --radius 1 --systems 1-120 --race 2 --wealth 2 --json out.json
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "4_seed_engine"))

from system_report import search  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--region", nargs=3, type=int, required=True, metavar=("X", "Y", "Z"))
    ap.add_argument("--radius", type=int, default=0, help="regions in each direction (y limited to ±1)")
    ap.add_argument("--systems", default="1-4095", help="system index range; clipped to the indices that exist in each region")
    ap.add_argument("--galaxy", type=int, default=0)
    ap.add_argument("--race", type=int, help="0 Gek, 1 Vy'keen, 2 Korvax")
    ap.add_argument("--wealth", type=int, help="0 poor, 1 average, 2 wealthy")
    ap.add_argument("--exotic-part", action="append", default=[],
                    help="required Exotic part id substring (repeatable)")
    ap.add_argument("--biome", action="append", default=[],
                    help="require a planet with this biome name (repeatable), e.g. Lush, Waterworld")
    ap.add_argument("--json", help="write all matching reports to this file")
    args = ap.parse_args()
    lo, hi = (int(x, 0) for x in args.systems.split("-"))
    hits = search(args.region, args.radius, (lo, hi), args.galaxy, args.race, args.wealth,
                  args.exotic_part, args.biome)
    for rep in hits:
        ex = next((p for p in rep["pool"] if p["type_id"] == 6), None)
        print(f"{rep['glyphs']}  region {rep['region']} sys {rep['system']:3d}  "
              f"{rep['race']:8s} {rep['wealth']:8s} {rep['economy']:13s}  "
              f"{'/'.join(p['biome'][:5] for p in rep['planets']):30s} "
              f"exotic {ex['seed'] if ex else '-'} {' '.join(ex.get('parts', [])[:6]) if ex else ''}")
    if args.json:
        Path(args.json).write_text(json.dumps(hits, indent=1))
    print(f"{len(hits)} systems", file=sys.stderr)


if __name__ == "__main__":
    main()

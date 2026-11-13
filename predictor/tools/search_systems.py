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

import descriptors  # noqa: E402
import galaxy  # noqa: E402
import galaxy_map  # noqa: E402
import planets  # noqa: E402
import portal  # noqa: E402
import system_rng  # noqa: E402

DESCRIPTORS = {
    1: "models__common__spacecraft__dropships__dropship_proc.descriptor.mbin",
    2: "models__common__spacecraft__fighters__fighter_proc.descriptor.mbin",
    3: "models__common__spacecraft__scientific__scientific_proc.descriptor.mbin",
    4: "models__common__spacecraft__shuttle__shuttle_proc.descriptor.mbin",
    6: "models__common__spacecraft__s-class__s-class_proc.descriptor.mbin",
    7: "models__common__spacecraft__s-class__bioparts__bioship_proc.descriptor.mbin",
    8: "models__common__spacecraft__sailship__sailship_proc.descriptor.mbin",
}
_forests = {}
_lib = descriptors.DescriptorLibrary()


def parts(ship_type, seed):
    name = DESCRIPTORS.get(ship_type)
    if name is None:
        return []
    if name not in _forests:
        _forests[name] = descriptors.parse_root_file(ROOT / "data/ship_descriptors/raw" / name)
    return descriptors.select(_forests[name], seed, _lib)


def system_report(ua, with_parts=True):
    a = galaxy.system_key_attributes(ua)
    pool = system_rng.civilian_pool(ua)
    ships_out = []
    for e in pool:
        s = {"type": e["human_class_name"], "type_id": e["ship_class"], "seed": e["seed_hex"]}
        if with_parts and e["ship_class"] in (6, 7, 8):
            s["parts"] = parts(e["ship_class"], int(e["seed_hex"], 16))
        ships_out.append(s)
    addr = portal.unpack_universe_address(ua)
    return {
        "ua": f"{ua:#014x}",
        "glyphs": portal.address_to_glyphs(addr),
        "region": [addr.voxel_x, addr.voxel_y, addr.voxel_z],
        "system": addr.solar_system_index,
        "kind": "guide star" if 1 <= addr.solar_system_index <= 120 else (
            "black hole" if addr.solar_system_index == 121 else (
                "atlas" if addr.solar_system_index == 122 else "system")),
        "race": a["alien_race_game_name"], "race_id": a["alien_race"],
        "economy": a["trading_class_name"], "wealth": a["wealth_class_name"], "wealth_id": a["wealth_class"],
        "conflict": a["conflict_level_name"], "star": a["star_type_name"],
        "abandoned": a["abandoned"], "empty": a["empty"],
        "planets": [{"index": p["index"], "biome": p["biome_name"], "subtype": p["subtype"],
                     "start_planet": p["class"] == 1, "prime": p.get("prime", False)}
                    for p in planets.planet_biomes(ua)],
        "pool": ships_out,
        "sentinel_crash_seed": f"{system_rng.sentinel_seed(ua):#018x}",
    }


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
    x0, y0, z0 = args.region
    r = args.radius
    hits = []
    for dx in range(-r, r + 1):
        for dy in range(-min(r, 1), min(r, 1) + 1):
            for dz in range(-r, r + 1):
                count = galaxy_map.region_system_count(x0 + dx, y0 + dy, z0 + dz, args.galaxy)
                for s in range(max(lo, 1), min(hi, count) + 1):
                    ua = portal.pack_universe_address(portal.GalacticAddress(
                        voxel_x=x0 + dx, voxel_y=y0 + dy, voxel_z=z0 + dz,
                        galaxy=args.galaxy, solar_system_index=s, planet_index=0))
                    a = galaxy.system_key_attributes(ua)
                    if args.race is not None and a["alien_race"] != args.race:
                        continue
                    if args.wealth is not None and a["wealth_class"] != args.wealth:
                        continue
                    rep = system_report(ua)
                    if args.exotic_part:
                        ex = [p for p in rep["pool"] if p["type_id"] == 6]
                        got = " ".join(ex[0]["parts"]) if ex else ""
                        if not all(q.upper() in got.upper() for q in args.exotic_part):
                            continue
                    names = [p["biome"].lower() for p in rep["planets"]]
                    if not all(b.lower() in names for b in args.biome):
                        continue
                    hits.append(rep)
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

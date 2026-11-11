#!/usr/bin/env python3
"""Known-site round-trip harness for the ported crash-site sector/selector chain.

Status (2026-06-27): this is a SMOKE TEST + ready-to-fill validation harness, not
a passing validation. It establishes two facts and isolates the one gap:

  VALIDATED  world_position_to_lat_long(): exact round-trip of the known explorer
             crash (system 0x2700FC164930, lat -14.22 / long +68.49).
  RUNS+DET.  terrain_sector_record -> sector_selector_rng_seed ->
             select_primary_building_for_sector executes end-to-end and is
             deterministic.
  GAP        the resulting sector_id (hence the selected building) depends on
             the authored voxel-generator seed at cGcRegionTerrain+0xab0, the
             planet radius, and the native sample position/window. The salt and
             grid scale are derived once those source fields are captured. A
             real validation also needs the planet's placement table
             (FUN_1414db6d0 output over building_definitions_runtime.json).

To turn this into a real validation, capture ONE crash live with ALL of:
  - world position in a KNOWN frame (planet-local cGcBuilding.mSpawnTM.mPos, plus
    the planet radius r used), so position<->lat/long is unambiguous;
  - the in-game Analysis-Visor lat/long shown for that crash;
  - the observed ship class/model (identity);
  - the live mpRegion voxel seed (+0xab0) and planet radius, so
    region_salt_from_voxel_seed() and terrain_sector_grid_scale() can derive the
    sector inputs without fitting.
Then assert terrain_sector_record(pos)->selector yields the crash building type
and the identity matches select_civilian_model(seed, ...).
"""

import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "4_seed_engine"))
import crash_sites as cs  # noqa: E402

# Known explorer crash (the only ground-truth anchor we have today).
KNOWN_LAT = -14.22
KNOWN_LONG = 68.49


def latlong_to_unit(lat_deg, long_deg):
    lat, lon = math.radians(lat_deg), math.radians(long_deg)
    return (
        math.cos(lat) * math.sin(lon),
        math.sin(lat),
        math.cos(lat) * math.cos(lon),
    )


def main():
    ux, uy, uz = latlong_to_unit(KNOWN_LAT, KNOWN_LONG)
    r = 15400.0  # scene-node frame radius observed live; real frame TBD
    pos = cs.WorldPosition(ux * r, uy * r, uz * r)

    ll = cs.world_position_to_lat_long(pos)
    assert abs(ll.latitude - KNOWN_LAT) < 1e-6, ll
    assert abs(ll.longitude - KNOWN_LONG) < 1e-6, ll
    print("[PASS] world_position_to_lat_long round-trips %.2f / %.2f" % (KNOWN_LAT, KNOWN_LONG))

    # Forward smoke test: chain runs + is deterministic. Output varies with the
    # native source fields this smoke fixture does not include -> NOT a
    # correctness check.
    synthetic = [cs.PlacementTableCell(building_index=i % 10, probability=1.0, enabled=True)
                 for i in range(1000)]
    print("[INFO] sector/selector output vs synthetic sector inputs:")
    for gs in (1.0, 2.0, 4.0, 8.0):  # native search selects nothing below 1
        rec = cs.terrain_sector_record(pos, salt=0xABCD, radius=r * 0.5, grid_scale=gs)
        seed = cs.sector_selector_rng_seed(rec.sector_id)
        sel = cs.select_primary_building_for_sector(seed, synthetic, sector_seed=rec.sector_id)
        print("       grid_scale=%-4s sector_id=0x%016x -> slot=%d bidx=%d"
              % (gs, rec.sector_id, sel.table_slot, sel.building_index))

    a = cs.terrain_sector_record(pos, salt=0xABCD, radius=r * 0.5, grid_scale=1.0)
    b = cs.terrain_sector_record(pos, salt=0xABCD, radius=r * 0.5, grid_scale=1.0)
    assert a.sector_id == b.sector_id
    print("[PASS] ported sector/selector chain runs and is deterministic")
    print("[PENDING] real validation blocked on mpRegion voxel seed, native "
          "sample/window, and placement table; needs one co-registered live "
          "capture (see docstring)")


if __name__ == "__main__":
    main()

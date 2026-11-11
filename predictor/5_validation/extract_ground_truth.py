#!/usr/bin/env python3
"""Extract validation ground truth from a decoded, deobfuscated NMS save.

Rebuilt 2026-11-10 (the original's first 59 lines were lost); output schema
matches the recovered tail. Run from the predictor/ directory:

  python 5_validation/hg_save.py <save.hg> data/known_spawns/save.json
  python 5_validation/deobfuscate.py data/known_spawns/save.json data/known_spawns/save_deobf.json
  python 5_validation/extract_ground_truth.py [data/known_spawns/save_deobf.json]

Output (data/known_spawns/, git-ignored because saves contain Steam IDs):
  validation_set.json with player_addresses, ships, solarsystem_discoveries,
  planet_discoveries.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "4_seed_engine"))
from portal import GalacticAddress, pack_universe_address  # noqa: E402

SRC = sys.argv[1] if len(sys.argv) > 1 else "data/known_spawns/save_deobf.json"


def player_state(save):
    """PlayerStateData moved under BaseContext in newer saves."""
    if "BaseContext" in save:
        return save["BaseContext"]["PlayerStateData"]
    return save["PlayerStateData"]


def ga_struct(ua):
    """Save UniverseAddress {RealityIndex, GalacticAddress{...}} -> dict + packed int."""
    g = ua["GalacticAddress"]
    addr = GalacticAddress(
        voxel_x=g["VoxelX"], voxel_y=g["VoxelY"], voxel_z=g["VoxelZ"],
        solar_system_index=g["SolarSystemIndex"],
        planet_index=g.get("PlanetIndex", 0),
        galaxy=ua.get("RealityIndex", 0),
    )
    packed = pack_universe_address(addr)
    return {"fields": g | {"RealityIndex": ua.get("RealityIndex", 0)},
            "packed": packed, "packed_hex": "0x%X" % packed}


def as_int(v):
    return v if isinstance(v, int) else int(v, 16)


save = json.load(open(SRC))
psd = player_state(save)
records = save["DiscoveryManagerData"]["DiscoveryData-v1"]["Store"]["Record"]
ss = [r for r in records if r["DD"].get("DT") == "SolarSystem"]
planets = [r for r in records if r["DD"].get("DT") == "Planet"]
print("save version:", save.get("Version"))
print("discoveries: %d systems, %d planets" % (len(ss), len(planets)))
if ss:
    print("first system UA: 0x%X" % as_int(ss[0]["DD"]["UA"]),
          "VP:", ss[0]["DD"].get("VP"))

# --- save dataset ---
out = {
    "player_addresses": {
        "current": ga_struct(psd["UniverseAddress"]),
        "previous": ga_struct(psd["PreviousUniverseAddress"]),
    },
    "ships": [],
    "solarsystem_discoveries": [
        {"ua": as_int(r["DD"]["UA"]), "ua_hex": "0x%X" % as_int(r["DD"]["UA"]),
         "vp": r["DD"].get("VP"), "ts": r.get("OWS", {}).get("TS")}
        for r in ss
    ],
    "planet_discoveries": [
        {"ua": as_int(r["DD"]["UA"]), "ua_hex": "0x%X" % as_int(r["DD"]["UA"]),
         "vp": r["DD"].get("VP"), "ts": r.get("OWS", {}).get("TS")}
        for r in planets
    ],
}
for s in psd["ShipOwnership"]:
    seed = s.get("Resource", {}).get("Seed")
    if not seed or seed[1] == "0x0":
        continue
    inv = s.get("Inventory", {})
    out["ships"].append({
        "seed": seed[1],
        "class": inv.get("Class", {}).get("InventoryClass"),
        "width": inv.get("Width"), "height": inv.get("Height"),
        "filename": s.get("Resource", {}).get("Filename"),
        "special_slots": inv.get("SpecialSlots", []),  # empty in save (runtime-gen)
    })

Path("data/known_spawns").mkdir(parents=True, exist_ok=True)
json.dump(out, open("data/known_spawns/validation_set.json", "w"), indent=1)
print("\nwrote data/known_spawns/validation_set.json:",
      len(out["ships"]), "ships,",
      len(out["solarsystem_discoveries"]), "system discoveries,",
      len(out["planet_discoveries"]), "planet discoveries")

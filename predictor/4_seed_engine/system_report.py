"""Address -> everything the current build-26540391 port predicts, as plain dicts.

Shared by the web app (6_ui/backend/app.py) and tools/search_systems.py.

  system existence                 galaxy_map.region_system_count  (matches the game's code, 200/200)
  race, economy, wealth, conflict  galaxy.system_key_attributes
  bodies, biomes, start planet     system_rng.body_layout, planets.planet_biomes (16/16 live)
  civilian ship pool (21)          system_rng.civilian_pool  (42/42 live seeds + types)
  Exotic parts                     descriptors.select on the s-class / bio / sail descriptors
  Sentinel crash-site seed         system_rng.sentinel_seed  (live-verified)
  rolled crashed-ship sites        crash_sites slot roll on every Voronoi site of a planet
  crashed ship type and class      system_rng.crashed_ship  (3/3 types, 2/2 classes, draft)
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import crash_sites as cs
import descriptors
import galaxy
import galaxy_map
import planets
import portal
import system_rng

ROOT = Path(__file__).resolve().parents[1]
ENGINE_VERSION = "1.0-build-26540391"

DESCRIPTORS = {
    1: "models__common__spacecraft__dropships__dropship_proc.descriptor.mbin",
    2: "models__common__spacecraft__fighters__fighter_proc.descriptor.mbin",
    3: "models__common__spacecraft__scientific__scientific_proc.descriptor.mbin",
    4: "models__common__spacecraft__shuttle__shuttle_proc.descriptor.mbin",
    6: "models__common__spacecraft__s-class__s-class_proc.descriptor.mbin",
    7: "models__common__spacecraft__s-class__bioparts__bioship_proc.descriptor.mbin",
    8: "models__common__spacecraft__sailship__sailship_proc.descriptor.mbin",
}
BODY_TYPES = {0: "large", 1: "medium", 2: "small", 3: "moon", 4: "giant"}
GALAXY_NAMES = ("Euclid", "Hilbert Dimension", "Calypso", "Hesperius Dimension", "Hyades")
_lib = descriptors.DescriptorLibrary()


# --- addresses ---------------------------------------------------------------

def parse_address(text: str, galaxy_index: int = 0) -> int:
    """Packed system universe address (planet bits cleared) from user text.

    Accepted forms:
      12 portal glyph digits         "0076FC164930" (planet digit, system, Y, Z, X)
      signal-booster coordinates     "0930:007B:0964:0076" (X:Y:Z:system, offset by 2047/127/2047)
      packed game address            "0xa300fc164930" (needs the 0x; system in bits 40-51)
    A bare 12-digit hex string is always read as glyphs, never as a packed address:
    that is how portal codes are written and was the old app's mis-parse.
    """
    s = re.sub(r"\s+", "", str(text))
    if re.fullmatch(r"[0-9A-Fa-f]{4}(:[0-9A-Fa-f]{4}){3}", s):
        x, y, z, sysi = (int(p, 16) for p in s.split(":"))
        a = portal.GalacticAddress(voxel_x=x - 2047, voxel_y=y - 127, voxel_z=z - 2047,
                                   solar_system_index=sysi, galaxy=galaxy_index)
    elif s.lower().startswith("0x"):
        a = portal.unpack_universe_address(int(s, 16))
        a.galaxy = a.galaxy if (int(s, 16) >> 32) & 0xFF else galaxy_index
    else:
        a = portal.glyphs_to_address(s, galaxy_index)
    a.planet_index = 0
    return portal.pack_universe_address(a)


def address_from_coords(x: int, y: int, z: int, system: int, galaxy_index: int = 0) -> int:
    return portal.pack_universe_address(portal.GalacticAddress(
        voxel_x=x, voxel_y=y, voxel_z=z, solar_system_index=system, galaxy=galaxy_index))


def system_kind(index: int) -> str:
    if 1 <= index <= 120:
        return "guide star"
    return {121: "black hole", 122: "atlas interface"}.get(index, "purple" if index >= 1000 else "system")


@lru_cache(maxsize=4096)
def region_count(x: int, y: int, z: int, galaxy_index: int = 0) -> int:
    return galaxy_map.region_system_count(x, y, z, galaxy_index)


# --- ships -------------------------------------------------------------------

_forests: dict[str, object] = {}


def ship_parts(ship_type: int, seed: int) -> list[str]:
    name = DESCRIPTORS.get(ship_type)
    if name is None:
        return []
    if name not in _forests:
        _forests[name] = descriptors.parse_root_file(ROOT / "data/ship_descriptors/raw" / name)
    return descriptors.select(_forests[name], seed, _lib)


# --- system ------------------------------------------------------------------

def system_report(ua: int, with_parts: bool = True) -> dict:
    """Everything predicted for one system, from its packed address alone."""
    ua &= ~(0xF << 52)
    addr = portal.unpack_universe_address(ua)
    count = region_count(addr.voxel_x, addr.voxel_y, addr.voxel_z, addr.galaxy)
    exists = 1 <= addr.solar_system_index <= count or 1000 <= addr.solar_system_index <= 1064
    a = galaxy.system_key_attributes(ua)
    pool = []
    for e in system_rng.civilian_pool(ua):
        s = {"type": e["human_class_name"], "type_id": e["ship_class"], "seed": e["seed_hex"]}
        if with_parts and e["ship_class"] in (6, 7, 8):
            s["parts"] = ship_parts(e["ship_class"], int(e["seed_hex"], 16))
        pool.append(s)
    seeds = galaxy.planet_layout_from_address(ua)
    bodies = system_rng.body_layout(ua)
    biomes = planets.planet_biomes(ua)
    out_planets = []
    for b, layout, bio in zip(bodies, seeds, biomes):
        out_planets.append({
            "index": b["index"] + 1,               # UA planet digit / glyph 1
            "seed": f"{layout['seed']:#018x}",
            "size": BODY_TYPES.get(b["type"], str(b["type"])),
            "moon": b["type"] == 3,
            "radius": b["radius"],
            "biome": bio["biome_name"],
            "subtype": bio["subtype"],
            "start_planet": bio["class"] == 1,
            "prime": bio.get("prime", False),
        })
    return {
        "ua": f"{ua:#014x}",
        "glyphs": portal.address_to_glyphs(addr),
        "galaxy": addr.galaxy,
        "galaxy_name": GALAXY_NAMES[addr.galaxy] if addr.galaxy < len(GALAXY_NAMES) else f"#{addr.galaxy + 1}",
        "region": [addr.voxel_x, addr.voxel_y, addr.voxel_z],
        "system": addr.solar_system_index,
        "kind": system_kind(addr.solar_system_index),
        "region_system_count": count,
        "exists": exists,
        "race": a["alien_race_game_name"], "race_id": a["alien_race"],
        "economy": a["trading_class_name"],
        "wealth": a["wealth_class_name"], "wealth_id": a["wealth_class"],
        "conflict": a["conflict_level_name"], "star": a["star_type_name"],
        "abandoned": a["abandoned"], "empty": a["empty"], "pirate": a["pirate"],
        "planets": out_planets,
        "pool": pool,
        "sentinel_crash_seed": f"{system_rng.sentinel_seed(ua):#018x}",
    }


# --- crashed ships -----------------------------------------------------------

DISTRESS = cs.BUILDING_CLASS_NAMES.index("DistressSignal")


@lru_cache(maxsize=1)
def _placement_table():
    """Planet placement table, density index 2 (1-3 give identical classes).

    Assumes water present and no relic, scrap or corrupt-Sentinel flags. Those
    only switch whole building rows on or off, so DistressSignal acceptance is the
    same either way; they aren't predicted from the address yet.
    """
    defs = cs.load_building_definitions(cs.DEFAULT_OFFLINE_DEFS)
    ctx = cs.PlanetPlacementContext(planet_type=0, relic_gate_value=0, water_level=0.5, density_index=2)
    t = [cs.PlacementTableCell(building_index=0, probability=1.0, enabled=False)] * 1000
    for c in range(63):
        if not cs.building_cell_allowed(defs[c], has_corrupt_sentinels=False, is_relic_world=False,
                                        is_scrap_world=False, has_water=True):
            continue
        t[c * 10:c * 10 + 10] = cs.region_placement_table(
            defs[c], ctx, building_index=c, cluster_used=c in cs.NORMAL_REGION_CLUSTER_CELLS)
    return t


@lru_cache(maxsize=32)
def planet_crash_sites(ua: int, planet: int) -> dict:
    """Every slot-rolled DistressSignal site on a planet (planet = UA digit 1..),
    with lat/long and the crashed ship's predicted type and class.

    About 4-5 s per planet (all ~440k Voronoi sites are rolled). Not modelled:
    terrain/water acceptance (a site under water or on steep ground may be empty),
    the one override crash site per planet, and grouped offsets.
    """
    ua &= ~(0xF << 52)
    layout = galaxy.planet_layout_from_address(ua)
    if not 1 <= planet <= len(layout):
        raise ValueError(f"planet must be 1..{len(layout)}")
    pua = ua | (planet << 52)
    seed = galaxy.planet_seed(pua)
    radius = cs.planet_radius_from_address(pua)
    _, vss = cs.planet_voronoi_seeds(seed)
    div = cs.voronoi_point_divisions(radius)
    table = _placement_table()
    sites, n = [], 0
    for f, i, j, _cube, sid in cs.enumerate_building_sector_ids(voronoi_sector_seed=vss, voronoi_divisions=div):
        n += 1
        sel = cs.select_primary_building_for_sector(cs.sector_selector_rng_seed(sid), table, sector_seed=sid)
        if not (sel.accepted and sel.table_slot // 10 == DISTRESS):
            continue
        try:
            rec = cs.building_sector_record_for_cell(f, i, j, voronoi_sector_seed=vss,
                                                     planet_radius=radius, voronoi_divisions=div)
        except ValueError:      # cross-face edge cell; transform round-trip not resolved
            continue
        ll = cs.world_position_to_lat_long(rec.surface_position)
        ship = system_rng.crashed_ship(sid, ua)
        sites.append({"id": f"{sid:#018x}", "lat": round(ll.latitude, 2), "long": round(ll.longitude, 2),
                      "type": ship["type_name"], "class": ship["class"]})
    return {"ua": f"{pua:#014x}", "planet": planet, "planet_seed": f"{seed:#018x}", "radius": radius,
            "sites_rolled": n, "crash_sites": sites}


# --- search ------------------------------------------------------------------

def search(region, radius=0, systems=(1, 120), galaxy_index=0, race=None, wealth=None,
           exotic_parts=(), biomes=(), limit=None):
    """Systems around a region that match the filters, as system_report dicts."""
    x0, y0, z0 = region
    lo, hi = systems
    hits = []
    for dx in range(-radius, radius + 1):
        for dy in range(-min(radius, 1), min(radius, 1) + 1):
            for dz in range(-radius, radius + 1):
                x, y, z = x0 + dx, y0 + dy, z0 + dz
                count = region_count(x, y, z, galaxy_index)
                for s in range(max(lo, 1), min(hi, count) + 1):
                    ua = address_from_coords(x, y, z, s, galaxy_index)
                    a = galaxy.system_key_attributes(ua)
                    if race is not None and a["alien_race"] != race:
                        continue
                    if wealth is not None and a["wealth_class"] != wealth:
                        continue
                    rep = system_report(ua)
                    if exotic_parts:
                        ex = next((p for p in rep["pool"] if p["type_id"] == 6), None)
                        got = " ".join(ex["parts"]).upper() if ex else ""
                        if not all(q.upper() in got for q in exotic_parts):
                            continue
                    names = [p["biome"].lower() for p in rep["planets"]]
                    if not all(b.lower() in names for b in biomes):
                        continue
                    hits.append(rep)
                    if limit and len(hits) >= limit:
                        return hits
    return hits

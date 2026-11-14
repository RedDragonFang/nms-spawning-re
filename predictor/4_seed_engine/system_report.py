"""Address -> everything the current build-26540391 port predicts, as plain dicts.

Shared by the web app (6_ui/backend/app.py) and tools/search_systems.py.

  system existence                 galaxy_map.region_system_count  (matches the game's code, 200/200)
  race, economy, wealth, conflict  galaxy.system_key_attributes
  bodies, biomes, start planet     system_rng.body_layout, planets.planet_biomes (16/16 live)
  civilian ship pool (21)          system_rng.civilian_pool  (42/42 live seeds + types)
  Exotic parts                     descriptors.select on the s-class / bio / sail descriptors
  Sentinel crash-site seed         system_rng.sentinel_seed  (live-verified)
  rolled crashed-ship sites        crash_sites slot roll on every Voronoi site of a planet
  crashed ship type                race-weighted roll on the site id (3/3 types, draft)
  crashed ship design              next draw picks a pool ship of that type (2/2, draft)
  ship class odds                  wealth row of the inventory table (per-ship class not predicted)
"""
from __future__ import annotations

import json
import os
import re
from functools import lru_cache
from pathlib import Path

import numpy as np

import crash_scan
import crash_sites as cs
import descriptors
import galaxy
import galaxy_map
import planets
import portal
import ships
import system_rng

ROOT = Path(__file__).resolve().parents[1]
ENGINE_VERSION = "1.4-build-26540391"

DESCRIPTORS = {
    1: "models__common__spacecraft__dropships__dropship_proc.descriptor.mbin",
    2: "models__common__spacecraft__fighters__fighter_proc.descriptor.mbin",
    3: "models__common__spacecraft__scientific__scientific_proc.descriptor.mbin",
    4: "models__common__spacecraft__shuttle__shuttle_proc.descriptor.mbin",
    6: "models__common__spacecraft__s-class__s-class_proc.descriptor.mbin",
    7: "models__common__spacecraft__s-class__bioparts__bioship_proc.descriptor.mbin",
    8: "models__common__spacecraft__sailship__sailship_proc.descriptor.mbin",
}
EXOTIC_STYLES = {"ROY": "Royal", "SQU": "Squid"}     # s-class root part suffix
BODY_TYPES = {0: "large", 1: "medium", 2: "small", 3: "moon", 4: "giant"}
GALAXY_NAMES = ("Euclid", "Hilbert Dimension", "Calypso", "Hesperius Dimension", "Hyades",
                "Ickjamatew", "Budullangr", "Kikolgallr", "Eltiensleen", "Eissentam")
CACHE_DIR = ROOT / "data" / "cache"          # git-ignored; safe to delete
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


def address_planet(text: str) -> int:
    """Planet digit of a glyph or packed address (0 when absent)."""
    s = re.sub(r"\s+", "", str(text))
    if re.fullmatch(r"[0-9A-Fa-f]{12}", s):
        return int(s[0], 16)
    if s.lower().startswith("0x"):
        return (int(s, 16) >> 52) & 0xF
    return 0


def address_from_coords(x: int, y: int, z: int, system: int, galaxy_index: int = 0) -> int:
    return portal.pack_universe_address(portal.GalacticAddress(
        voxel_x=x, voxel_y=y, voxel_z=z, solar_system_index=system, galaxy=galaxy_index))


PURPLE = range(1001, 1066)       # glyph system digits 3E9..429 (internal 0-based 1000..1064)


def system_kind(index: int) -> str:
    if 1 <= index <= 120:
        return "guide star"
    return {121: "black hole", 122: "atlas interface"}.get(index, "purple" if index in PURPLE else "system")


def booster_coords(addr) -> str:
    """Signal-booster form X:Y:Z:SYS as the game shows it."""
    return "%04X:%04X:%04X:%04X" % (addr.voxel_x + 2047, addr.voxel_y + 127, addr.voxel_z + 2047,
                                    addr.solar_system_index)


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
    exists = 1 <= addr.solar_system_index <= count or addr.solar_system_index in PURPLE
    a = galaxy.system_key_attributes(ua)
    pool = []
    for e in system_rng.civilian_pool(ua):
        s = {"type": e["human_class_name"], "type_id": e["ship_class"], "seed": e["seed_hex"]}
        if with_parts:
            s["parts"] = ship_parts(e["ship_class"], int(e["seed_hex"], 16))
            if e["ship_class"] == 6 and s["parts"]:
                s["style"] = EXOTIC_STYLES.get(s["parts"][0].rsplit("_", 1)[-1], "")
        pool.append(s)
    seeds = galaxy.planet_layout_from_address(ua)
    bodies = system_rng.body_layout(ua)
    biomes = planets.planet_biomes(ua)
    out_planets = []
    for b, layout, bio in zip(bodies, seeds, biomes):
        paddr = portal.unpack_universe_address(ua | ((b["index"] + 1) << 52))
        out_planets.append({
            "index": b["index"] + 1,               # UA planet digit / glyph 1
            "glyphs": portal.address_to_glyphs(paddr),
            "position": list(b["position"]),
            "parent": b["parent"] + 1 if b["type"] == 3 else None,
            "seed": f"{layout['seed']:#018x}",
            "size": BODY_TYPES.get(b["type"], str(b["type"])),
            "moon": b["type"] == 3,
            "radius": b["radius"],
            "biome": bio["biome_name"],
            "biome_id": bio["biome"],
            "subtype": bio["subtype"],
            "start_planet": bio["class"] == 1,
            "prime": bio.get("prime", False),
        })
    return {
        "ua": f"{ua:#014x}",
        "glyphs": portal.address_to_glyphs(addr),
        "coords": booster_coords(addr),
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
        "class_odds": class_odds(ua),
        "sentinel_crash_seed": f"0x{system_rng.sentinel_seed(ua):016X}",
    }


# --- buildings and crashed ships ----------------------------------------------

DISTRESS = cs.BUILDING_CLASS_NAMES.index("DistressSignal")
SHIP_TYPE_NAMES = ships.SHIP_TYPE_HUMAN_NAMES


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


def _planet_ua(ua: int, planet: int) -> int:
    ua &= ~(0xF << 52)
    layout = galaxy.planet_layout_from_address(ua)
    n = len(layout)
    if not 1 <= planet <= n:
        raise ValueError(f"planet must be 1..{n}")
    if layout[planet - 1]["type"] == 4:
        # ~29 million lattice sites at radius 523k; gas giants have no surface at all.
        raise ValueError("giant planets aren't scanned for buildings: gas giants have no surface, "
                         "and a giant's 29 million sites are too many for this app")
    return ua | (planet << 52)


@lru_cache(maxsize=12)
def planet_scan(pua: int) -> dict:
    """Slot roll over every Voronoi site of a planet (crash_scan, ~0.1-0.3 s)."""
    seed = galaxy.planet_seed(pua)
    radius = cs.planet_radius_from_address(pua)
    _, vss = cs.planet_voronoi_seeds(seed)
    out = crash_scan.scan(vss, cs.voronoi_point_divisions(radius), _placement_table(), radius)
    out.update(seed=seed, radius=radius)
    return out


def _crashed_ships(scan: dict, ua: int):
    """(index array, pool index, ship type, class 0..3) of the DistressSignal
    sites (crash_scan.crashed_ships; rule read from the game code, see
    system_rng.crashed_ship)."""
    attrs = galaxy.system_key_attributes(ua)
    k = np.nonzero(scan["building_class"] == DISTRESS)[0]
    pool = system_rng.civilian_pool(ua)
    picks, types, cls = crash_scan.crashed_ships(
        scan["id"][k], ships._normalise_weights(system_rng.RACE_WEIGHTS[attrs["alien_race"]]),
        [e["ship_class"] for e in pool], ua,
        system_rng.CLASS_PROBABILITIES[attrs["wealth_class"]],
        system_rng.GLOBALS["sail_override_probability"])
    return k, picks, types, cls


def class_odds(ua: int) -> dict:
    """Chance of each ship class in this system (GcInventoryTable.ClassProbabilityData,
    row = system wealth). Exotics and Living Ships are always S.

    Crashed ships don't follow these odds independently: their class comes
    from the same draw as their type (see system_rng.crashed_ship).
    """
    w = galaxy.system_key_attributes(ua)["wealth_class"]
    return {c: system_rng.CLASS_PROBABILITIES[w][i] for i, c in enumerate(system_rng.CLASS_NAMES)}


def planet_crash_sites(ua: int, planet: int) -> dict:
    """Every slot-rolled DistressSignal site on a planet (planet = UA digit 1..),
    with lat/long, the crashed ship's type, design (`pool` = index into the system
    report's 21-ship pool, same seed and parts) and class, the system's class odds,
    and the number of rolled sites of every other building class.

    Not modelled: terrain/water acceptance (a site under water or on steep ground
    may be empty), the one override crash site per planet, grouped offsets, and
    ships recorded for a building (FUN_14175c5a0 branch, e.g. after a save).
    """
    pua = _planet_ua(ua, planet)
    scan = planet_scan(pua)
    sua = pua & ~(0xF << 52)
    k, picks, types, cls = _crashed_ships(scan, sua)
    sites = [{"id": f"{sid:#018x}", "lat": round(la, 2), "long": round(lo, 2), "type": SHIP_TYPE_NAMES[t],
              "pool": p, "class": system_rng.CLASS_NAMES[c] if c >= 0 else "C"}
             for sid, la, lo, t, p, c in zip(scan["id"][k].tolist(), scan["lat"][k].tolist(),
                                             scan["long"][k].tolist(), types.tolist(), picks.tolist(),
                                             cls.tolist())]
    counts = np.bincount(scan["building_class"], minlength=len(cs.BUILDING_CLASS_NAMES))
    return {"ua": f"{pua:#014x}", "planet": planet, "planet_seed": f"{scan['seed']:#018x}",
            "radius": scan["radius"], "sites_rolled": scan["total"], "crash_sites": sites,
            "class_odds": class_odds(pua & ~(0xF << 52)),
            "building_counts": {cs.BUILDING_CLASS_NAMES[i]: int(n) for i, n in enumerate(counts) if n}}


def planet_buildings(ua: int, planet: int, classes) -> dict:
    """Rolled sites of the given building classes: {class: [[lat, long], ...]}."""
    scan = planet_scan(_planet_ua(ua, planet))
    out = {}
    for name in classes:
        if name not in cs.BUILDING_CLASS_NAMES:
            raise ValueError(f"unknown building class {name!r}")
        k = scan["building_class"] == cs.BUILDING_CLASS_NAMES.index(name)
        out[name] = np.round(np.stack([scan["lat"][k], scan["long"][k]], axis=1), 2).tolist()
    return {"planet": planet, "radius": scan["radius"], "buildings": out}


def system_crash_summary(ua: int) -> dict:
    """Crashed ships on every planet of a system, counted by type."""
    ua &= ~(0xF << 52)
    out = []
    for planet, body in enumerate(galaxy.planet_layout_from_address(ua), 1):
        if body["type"] == 4:  # giant: not scanned (see _planet_ua)
            out.append({"planet": planet, "crash_sites": 0, "by_type": {}, "by_pool": [0] * 21,
                        "by_pool_class": {}, "skipped": "giant"})
            continue
        scan = planet_scan(ua | (planet << 52))
        k, picks, types, cls = _crashed_ships(scan, ua)
        tally, by_class = {}, {}
        for t in types.tolist():
            tally[SHIP_TYPE_NAMES[t]] = tally.get(SHIP_TYPE_NAMES[t], 0) + 1
        for p, c in zip(picks.tolist(), cls.tolist()):
            key = f"{p}:{system_rng.CLASS_NAMES[c] if c >= 0 else 'C'}"
            by_class[key] = by_class.get(key, 0) + 1
        by_pool = np.bincount(picks, minlength=21).tolist()
        out.append({"planet": planet, "crash_sites": int(k.size), "by_type": tally, "by_pool": by_pool,
                    "by_pool_class": by_class})
    return {"ua": f"{ua:#014x}", "class_odds": class_odds(ua), "planets": out}


# --- region listing -----------------------------------------------------------

def _region_row(rep: dict) -> dict:
    ex = next((p for p in rep["pool"] if p["type_id"] == 6), None)
    return {
        "system": rep["system"], "glyphs": rep["glyphs"], "kind": rep["kind"],
        "race": rep["race"], "economy": rep["economy"], "wealth": rep["wealth"],
        "conflict": rep["conflict"], "star": rep["star"],
        "abandoned": rep["abandoned"], "empty": rep["empty"], "pirate": rep["pirate"],
        "biomes": [p["biome"] for p in rep["planets"]],
        "moons": sum(p["moon"] for p in rep["planets"]),
        "ships": {t: n for t, n in ((t, sum(p["type"] == t for p in rep["pool"]))
                                    for t in ("Hauler", "Fighter", "Explorer", "Shuttle")) if n},
        "exotic_seed": ex["seed"] if ex else None,
        "exotic_parts": ex.get("parts", []) if ex else [],
    }


def region_systems(x: int, y: int, z: int, galaxy_index: int = 0, use_cache: bool = True) -> dict:
    """Every system that exists in a region (indices 1..count), one summary row each.

    About 10 ms per system, so 2-6 s for a region the first time; the result is
    cached as JSON under data/cache/regions/ keyed by engine version.
    """
    address_from_coords(x, y, z, 1, galaxy_index)          # range check
    path = CACHE_DIR / "regions" / f"{ENGINE_VERSION}_g{galaxy_index}_{x}_{y}_{z}.json"
    if use_cache and path.exists():
        try:
            return json.loads(path.read_text())
        except ValueError:
            pass
    count = region_count(x, y, z, galaxy_index)
    out = {"region": [x, y, z], "galaxy": galaxy_index, "count": count,
           "systems": [_region_row(system_report(address_from_coords(x, y, z, s, galaxy_index)))
                       for s in range(1, count + 1)]}
    if use_cache:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp%d" % os.getpid())
            tmp.write_text(json.dumps(out, separators=(",", ":")))
            tmp.replace(path)
        except OSError:
            pass
    return out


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

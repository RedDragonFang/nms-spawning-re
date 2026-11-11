#!/usr/bin/env python3
"""Live crashed-ship finder for NMS 5.97 — reads PLACED cGcBuilding instances.

Read-only. Unlike scan_crash_sites.py (which reads cGcBuildingSpawnData *type*
defs at cGcPlanet+0x32b8 — no per-crash position/identity), this reads the actual
placed cGcBuilding objects, which carry the real per-crash world position and seed
(struct names from the ReNMS reference, 3_exe_analysis/renms_reference):

  cGcBuilding {
    cTkMatrix34 mSpawnTM;          // +0x00; cTkVector3 mRight,mUp,mAt,mPos
                                   //   -> mPos (+0x24) = WORLD POSITION (nav point)
    cGcFadeNode mFadeNode;         // large (contains a 512-char string)
    cGcRegionTerrain* mpRegion;    // three consecutive pointers:
    cGcPlanet*        mpPlanet;    //  >  mpPlanet == our resolved cGcPlanet  (anchor)
    cGcBuildingSpawnData* mpData;  // /  -> scene path (crash/distress/freighter)
    TkHandle mNode; cTkAttachmentPtr; cGcWFCBuildingState*;
    float mfDistanceSquared, mfArcDistance;
    cTkSeed mSeed;                 // PER-CRASH identity seed
    ...
  }

Anchor strategy (offsets differ from ReNMS version, so we find by content):
  1. resolve cGcPlanet via the chain (scan_crash_sites.resolve_planets).
  2. heap-scan for a pointer == cGcPlanet  -> candidate &mpPlanet (call it H).
     verify [H+8]=mpData points to a cGcBuildingSpawnData whose scene path is a
     crash/distress/freighter -> it's a crashed-ship building.
  3. mpRegion: read [H-8] and capture cGcRegionTerrain+0xab0, the authored
     voxel-generator seed used to derive terrain-sector salt.
  4. mSeed: scan a little AFTER H for a cTkSeed (u64 value + bool valid).
  5. mPos: scan BACKWARD from H for mSpawnTM (mRight/mUp/mAt ~unit vectors)
     and take mPos (the following cTkVector3) = world position.
  6. resolve mSeed -> ship class/model (exotic = ROYAL) using the system weights.

Needs the game IN-GAME ON A PLANET. Validate mPos against the in-game lat/long.
"""
import argparse
import json
import math
import os
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "4_seed_engine"))
import scan_crash_sites as sc  # noqa: E402
from dump_runtime_globals import ProcessMemory, find_nms_pid, find_image_base  # noqa: E402

HEAP_LO, HEAP_HI = 0x10000, 0x7FFFFFFFFFFF
CRASH_RE = re.compile(r"DISTRESS|CRASH|FREIGHTER|WRECK|NPCDISTRES", re.I)

OFF_SEED = 0x31A0
OFF_WATER = 0x30F8
OFF_PTYPE = 0x3238
OFF_RELIC = 0x323C
OFF_CORRUPT = 0x344C
OFF_SCRAP = 0x3A4E


def _heap(p):
    return HEAP_LO < p < HEAP_HI


def heap_regions(pid):
    out = []
    for line in Path(f"/proc/{pid}/maps").read_text().splitlines():
        p = line.split()
        if p[1][:2] != "rw":
            continue
        name = p[-1] if len(p) > 5 else ""
        if name and not name.startswith("[heap"):
            continue
        a, b = (int(x, 16) for x in p[0].split("-"))
        if b - a > 0x20000000:
            continue
        out.append((a, b))
    return out


def scene_at(mem, spawndata_ptr):
    """Read a cGcBuildingSpawnData's scene path (it's a 0xe0 record like +0x32b8)."""
    try:
        ent = mem.read(spawndata_ptr, 0xE0)
    except Exception:
        return ""
    return sc.entry_scene_path(mem, ent)


def read_planet_selector_context(mem, planet):
    """Read live per-planet fields used by the building count/selector context."""

    out = {
        "planet_seed": None,
        "planet_seed_hex": None,
        "water_level": None,
        "planet_type": None,
        "relic_gate": None,
        "corrupt_race": None,
        "scrap_flag": None,
        "live_spawn_array_count": None,
        "source_offsets": {
            "planet_seed": "cGcPlanet+0x31a0",
            "water_level": "cGcPlanet+0x30f8",
            "planet_type": "cGcPlanet+0x3238",
            "relic_gate": "cGcPlanet+0x323c",
            "corrupt_race": "cGcPlanet+0x344c",
            "scrap_flag": "cGcPlanet+0x3a4e",
            "spawn_array": "cGcPlanet+0x32b8",
        },
    }
    try:
        seed = struct.unpack("<Q", mem.read(planet + OFF_SEED, 8))[0]
        out.update({
            "planet_seed": seed,
            "planet_seed_hex": f"0x{seed:016x}",
            "water_level": struct.unpack("<f", mem.read(planet + OFF_WATER, 4))[0],
            "planet_type": struct.unpack("<i", mem.read(planet + OFF_PTYPE, 4))[0],
            "relic_gate": struct.unpack("<i", mem.read(planet + OFF_RELIC, 4))[0],
            "corrupt_race": struct.unpack("<i", mem.read(planet + OFF_CORRUPT, 4))[0],
            "scrap_flag": mem.read(planet + OFF_SCRAP, 1)[0],
        })
    except Exception:
        pass
    try:
        arr = sc.read_crash_array(mem, planet)
        if arr:
            _, count, _, _ = arr
            out["live_spawn_array_count"] = count
    except Exception:
        pass
    return out


def read_spawn_data_array_info(mem, planet, mpdata):
    """Anchor a cGcBuildingSpawnData pointer inside cGcPlanet+0x32b8."""

    out = {
        "array_ptr": None,
        "array_count": None,
        "array_layout": None,
        "entry_stride": sc.ENTRY_STRIDE,
        "spawn_data_index": None,
        "scene_at_index": None,
        "status": "not_resolved",
    }
    try:
        arr = sc.read_crash_array(mem, planet)
    except Exception as e:
        out["status"] = f"read_failed: {e}"
        return out
    if not arr:
        return out
    ptr, count, layout, _ = arr
    out.update({
        "array_ptr": hex(ptr),
        "array_count": count,
        "array_layout": layout,
        "status": "resolved",
    })
    if ptr <= mpdata < ptr + count * sc.ENTRY_STRIDE:
        delta = mpdata - ptr
        if delta % sc.ENTRY_STRIDE == 0:
            index = delta // sc.ENTRY_STRIDE
            out["spawn_data_index"] = index
            out["scene_at_index"] = scene_at(mem, ptr + index * sc.ENTRY_STRIDE)
            out["status"] = "mpData_in_spawn_array"
        else:
            out["status"] = "mpData_inside_array_unaligned"
    else:
        out["status"] = "mpData_not_inside_spawn_array"
    return out


def observed_radius_from_position(pos):
    if not pos:
        return None
    return math.sqrt(pos[0] * pos[0] + pos[1] * pos[1] + pos[2] * pos[2])


def terrain_descriptor_probe(mem, mp_region):
    """Probe fields read by FUN_14117fbb0 when mpRegion is that descriptor.

    This is intentionally labelled as a probe because the placed-building
    mpRegion pointer and the terrain sampler descriptor need one more binary/live
    correlation before product code should treat these fields as authoritative.
    """

    out = {
        "confidence": "probe",
        "bytes_0x82_to_0x88": None,
        "x_start_byte_0x82": None,
        "y_start_byte_0x83": None,
        "x_step_numerator_byte_0x84": None,
        "y_step_numerator_byte_0x85": None,
        "x_count_byte_0x86": None,
        "y_count_byte_0x87": None,
        "edge_trim_byte_0x88": None,
        "derived_x_step": None,
        "derived_y_step": None,
        "probe_f32_0x1148": None,
        "source_offsets": {
            "grid_window_bytes": "terrain descriptor +0x82..+0x88",
            "probe_f32_0x1148": "terrain descriptor +0x1148",
        },
    }
    if not _heap(mp_region):
        return out
    try:
        raw = mem.read(mp_region + 0x82, 7)
    except Exception:
        return out
    values = list(raw)
    out.update({
        "bytes_0x82_to_0x88": values,
        "x_start_byte_0x82": values[0],
        "y_start_byte_0x83": values[1],
        "x_step_numerator_byte_0x84": values[2],
        "y_step_numerator_byte_0x85": values[3],
        "x_count_byte_0x86": values[4],
        "y_count_byte_0x87": values[5],
        "edge_trim_byte_0x88": values[6],
    })
    x_den = values[4] - values[6]
    y_den = values[5] - (values[6] >> 1)
    if x_den:
        out["derived_x_step"] = values[2] / x_den
    if y_den:
        out["derived_y_step"] = values[3] / y_den
    try:
        f = struct.unpack("<f", mem.read(mp_region + 0x1148, 4))[0]
        if math.isfinite(f):
            out["probe_f32_0x1148"] = f
    except Exception:
        pass
    return out


def read_region_terrain_fields(mem, H):
    """Capture the native terrain seed fields adjacent to cGcBuilding.mpPlanet.

    H is the address of the cGcBuilding.mpPlanet field. ReNMS and the live
    crash scans show mpRegion/mpPlanet/mpData as consecutive pointers, so [H-8]
    is the cGcRegionTerrain pointer for this placed building.
    """

    result = {
        "mp_region": None,
        "voxel_generator_seed": None,
        "voxel_generator_seed_hex": None,
        "voxel_seed_valid_byte": None,
        "voxel_seed_valid_u32": None,
        "terrain_salt": None,
        "terrain_salt_hex": None,
        "source_offsets": {
            "mp_region_from_building_mpPlanet_minus": "0x8",
            "voxel_seed_from_cGcRegionTerrain_plus": "0xab0",
            "voxel_seed_valid_from_cGcRegionTerrain_plus": "0xab8",
        },
    }
    try:
        mp_region = struct.unpack("<Q", mem.read(H - 8, 8))[0]
    except Exception:
        return result
    if not _heap(mp_region):
        return result

    result["mp_region"] = hex(mp_region)
    try:
        seed = struct.unpack("<Q", mem.read(mp_region + 0xAB0, 8))[0]
        valid_u32 = struct.unpack("<I", mem.read(mp_region + 0xAB8, 4))[0]
        valid_byte = mem.read(mp_region + 0xAB8, 1)[0]
    except Exception:
        return result

    from crash_sites import region_salt_from_voxel_seed
    salt = region_salt_from_voxel_seed(seed)
    result.update({
        "voxel_generator_seed": seed,
        "voxel_generator_seed_hex": f"0x{seed:016x}",
        "voxel_seed_valid_byte": valid_byte,
        "voxel_seed_valid_u32": valid_u32,
        "terrain_salt": salt,
        "terrain_salt_hex": f"0x{salt:08x}",
        "terrain_descriptor_probe": terrain_descriptor_probe(mem, mp_region),
    })
    return result


def find_matrix_pos(mem, H, back=0x1400):
    """Scan backward from H (&mpPlanet) for mSpawnTM: 3 consecutive cTkVector3
    of similar (~unit) magnitude, then mPos. Return (pos_xyz, matrix_addr)."""
    lo = H - back
    try:
        buf = mem.read(lo, back)
    except Exception:
        return None
    best = None
    for o in range(0, len(buf) - 48, 4):
        v = struct.unpack_from("<12f", buf, o)
        if any(not math.isfinite(x) for x in v):
            continue
        m = [math.sqrt(v[i] ** 2 + v[i + 1] ** 2 + v[i + 2] ** 2) for i in (0, 3, 6)]
        if not all(0.3 < x < 3.0 for x in m):
            continue
        if max(m) - min(m) > 0.25:          # 3 basis vectors share a scale
            continue
        pos = v[9:12]
        if not all(1.0 < abs(x) < 5e6 for x in pos):  # planet-scale position
            continue
        best = (pos, lo + o)                 # keep the LAST (closest to H) match
    return best


def find_seed_after(mem, H, fwd=0x60):
    """Scan after mpData for a cTkSeed (u64 value + bool valid==1)."""
    try:
        buf = mem.read(H + 8, fwd)
    except Exception:
        return None
    for o in range(0, fwd - 9, 4):
        val = struct.unpack_from("<Q", buf, o)[0]
        valid = buf[o + 8]
        if valid == 1 and (val >> 32) and (val & 0xFFFFFFFF) and not _heap(val):
            return val
    return None


def find_target_pos_near(mem, H, target_latlong, back=0x4000, fwd=0x1000):
    """Find a nearby vector whose lat/long matches the supplied in-game target.

    This is a fallback for cGcBuilding layouts where the matrix-signature scan
    misses mSpawnTM. It is only used with an explicit observed lat/long, and the
    chosen vector is reported with its angular delta so false positives are
    visible in the capture.
    """

    if target_latlong is None:
        return None
    lo = H - back
    size = back + fwd
    try:
        buf = mem.read(lo, size)
    except Exception:
        return None
    best = None
    from crash_sites import world_position_to_lat_long
    for o in range(0, len(buf) - 12, 4):
        pos = struct.unpack_from("<3f", buf, o)
        if any(not math.isfinite(x) for x in pos):
            continue
        radius = math.sqrt(pos[0] ** 2 + pos[1] ** 2 + pos[2] ** 2)
        if not (1000.0 < radius < 5e6):
            continue
        ll = world_position_to_lat_long(pos)
        delta = angular_delta((ll.latitude, ll.longitude), target_latlong)
        if delta is None or delta > 0.25:
            continue
        score = (delta, abs((lo + o) - H))
        if best is None or score < best[0]:
            best = (score, pos, lo + o, ll)
    if best is None:
        return None
    (_, _), pos, addr, ll = best
    return pos, addr, ll


def system_ua(pid):
    import probe_first_wave as pf
    from first_wave import universe_address_from_core_seed
    import json
    fd = os.open(f"/proc/{pid}/mem", os.O_RDONLY)
    rd = lambda a, n: os.pread(fd, n, a)  # noqa: E731
    ids = {m["id"].encode() for m in json.loads(
        (Path(sc.__file__).resolve().parents[1] /
         "data/game_globals/nms_5_97_ship_models.json").read_text())["models"]}
    _, base = pf.resolve_manager(pid, rd, ids)
    seed = struct.unpack("<Q", rd(base + 0x68, 8))[0]
    os.close(fd)
    return universe_address_from_core_seed(seed)


def resolve_class(seed, weights, models, mclass):
    import ships
    sel = ships.select_civilian_model(seed, weights, mclass)
    idx = sel.get("model_index")
    mid = models[idx]["id"] if idx is not None and idx < len(models) else "?"
    return sel["class_id"], mid


def parse_latlong(text):
    if not text:
        return None
    parts = [p.strip() for p in text.split(",")]
    if len(parts) != 2:
        raise ValueError("--latlong must be 'lat,long'")
    return float(parts[0]), float(parts[1])


def angular_delta(a, b):
    if a is None or b is None:
        return None
    dlat = a[0] - b[0]
    dlon = abs(a[1] - b[1])
    if dlon > 180.0:
        dlon = 360.0 - dlon
    return (dlat * dlat + dlon * dlon) ** 0.5


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pid", type=int, default=None)
    ap.add_argument("--ua", help="packed UA hex (else read from AI manager)")
    ap.add_argument("--latlong", help="known crash 'lat,long' to validate position")
    ap.add_argument("--json", help="write placed crashed-building capture JSON")
    args = ap.parse_args()
    target_latlong = parse_latlong(args.latlong)

    pid = args.pid or find_nms_pid()
    if not pid:
        sys.exit("NMS not running")
    image_base, _ = find_image_base(pid)
    mem = ProcessMemory(pid)
    try:
        P, M = sc.resolve_manager(mem, image_base)
        planets = [p for p in sc.resolve_planets(mem, M) if p["planet"]]
        print(f"M={hex(M)}  loaded planets: {[hex(p['planet']) for p in planets]}")
        ua = int(args.ua, 16) if args.ua else system_ua(pid)
        import predictor
        from game_globals import load_ship_models
        weights, _ = predictor._weights_for_config({"universe_address": ua})
        models = load_ship_models()["models"]
        mclass = [int(m["ship_class"]) for m in models]
        print(f"system UA=0x{ua:016x}")
        if target_latlong:
            print(f"target lat/long=({target_latlong[0]:+.2f}, {target_latlong[1]:+.2f})")

        regions = heap_regions(pid)
        total = 0
        captured = []
        for p in planets:
            planet = p["planet"]
            planet_selector_context = read_planet_selector_context(mem, planet)
            needle = struct.pack("<Q", planet)
            found = []
            for a, b in regions:
                try:
                    buf = mem.read(a, b - a)
                except Exception:
                    continue
                i = buf.find(needle)
                while i >= 0:
                    H = a + i
                    # mpData = [H+8]; must be a crash cGcBuildingSpawnData
                    mpdata = struct.unpack_from("<Q", buf, i + 8)[0] \
                        if i + 16 <= len(buf) else 0
                    if _heap(mpdata):
                        scene = scene_at(mem, mpdata)
                        if scene and CRASH_RE.search(scene):
                            found.append((H, mpdata, scene))
                    i = buf.find(needle, i + 1)
            # dedup by mSpawnTM/position
            print(f"\nplanet {hex(planet)}: {len(found)} crashed-ship building(s)")
            seen = set()
            for H, mpdata, scene in found:
                terrain_fields = read_region_terrain_fields(mem, H)
                seed = find_seed_after(mem, H)
                mp = find_matrix_pos(mem, H)
                target_mp = find_target_pos_near(mem, H, target_latlong)
                key = (seed, mp[1] if mp else H)
                if key in seen:
                    continue
                seen.add(key)
                total += 1
                kind = scene.split("BUILDINGS/", 1)[-1][:34]
                cls = mid = None
                if seed:
                    cls, mid = resolve_class(seed, weights, models, mclass)
                pos = mp[0] if mp else (target_mp[0] if target_mp else None)
                pos_source = (
                    "matrix-signature" if mp else
                    "target-latlong-vector-scan" if target_mp else
                    None
                )
                computed_latlong = None
                target_delta = None
                if pos:
                    if target_mp and not mp:
                        ll = target_mp[2]
                    else:
                        from crash_sites import world_position_to_lat_long
                        ll = world_position_to_lat_long(pos)
                    computed_latlong = [round(ll.latitude, 6), round(ll.longitude, 6)]
                    target_delta = angular_delta(
                        (ll.latitude, ll.longitude), target_latlong
                    )
                observed_radius = observed_radius_from_position(pos)
                native_planet_radius_estimate = (
                    observed_radius * 2.0 if observed_radius is not None else None
                )
                spawn_array_info = read_spawn_data_array_info(mem, planet, mpdata)
                rec = {
                    "planet_k": p["k"],
                    "planet": hex(planet),
                    "planet_selector_context": planet_selector_context,
                    "building_mpPlanet_field": hex(H),
                    "spawn_data": hex(mpdata),
                    "spawn_data_array": spawn_array_info,
                    "scene": scene,
                    "scene_short": kind,
                    "seed": seed,
                    "seed_hex": f"0x{seed:016x}" if seed else None,
                    "ship_model": mid,
                    "ship_class": cls,
                    "exotic": bool(mid == "ROYAL" or cls == 6),
                    "matrix_addr": hex(mp[1]) if mp else None,
                    "position_addr": (
                        hex(mp[1] + 0x24) if mp else
                        hex(target_mp[1]) if target_mp else
                        None
                    ),
                    "position_source": pos_source,
                    "world_position": (
                        [round(float(x), 6) for x in pos] if pos else None
                    ),
                    "observed_position_radius": (
                        round(float(observed_radius), 6)
                        if observed_radius is not None else None
                    ),
                    "native_planet_radius_estimate_from_position": (
                        round(float(native_planet_radius_estimate), 6)
                        if native_planet_radius_estimate is not None else None
                    ),
                    "lat_long": computed_latlong,
                    "target_delta_degrees": (
                        round(float(target_delta), 6)
                        if target_delta is not None else None
                    ),
                    "terrain": terrain_fields,
                }
                captured.append(rec)
                exotic = "  <<< EXOTIC (ROYAL)" if mid == "ROYAL" else ""
                print(f"  @cGcBuilding(mpPlanet=0x{H:x})")
                print(f"     scene={kind}")
                print(f"     seed={'0x%016x' % seed if seed else '?'}  "
                      f"ship={mid}(class {cls}){exotic}")
                print(f"     mPos={tuple(round(x,1) for x in pos) if pos else '?'}")
                if spawn_array_info.get("spawn_data_index") is not None:
                    print(f"     spawn_array_index={spawn_array_info['spawn_data_index']} "
                          f"of {spawn_array_info.get('array_count')}")
                if observed_radius is not None:
                    print(f"     observed_radius={observed_radius:.3f}  "
                          f"native_radius_est~={native_planet_radius_estimate:.3f}")
                if computed_latlong:
                    near = (
                        f"  delta={target_delta:.3f}deg" if target_delta is not None
                        else ""
                    )
                    print(f"     lat/long=({computed_latlong[0]:+.2f}, "
                          f"{computed_latlong[1]:+.2f}){near}")
                if terrain_fields.get("mp_region"):
                    print(f"     mpRegion={terrain_fields['mp_region']}  "
                          f"voxel_seed={terrain_fields['voxel_generator_seed_hex']}  "
                          f"salt={terrain_fields['terrain_salt_hex']}")
        print(f"\n=> {total} crashed-ship building(s). "
              f"Validate mPos against the in-game lat/long; mSeed->class is the "
              f"true per-crash identity (exotic=ROYAL).")
        if args.json:
            out = Path(args.json)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps({
                "schema_version": 1,
                "nms_build": "170671 (5.97)",
                "source": "live placed cGcBuilding crash/distress heap scan",
                "system_ua_hex": f"0x{ua:016x}",
                "target_latlong": (
                    list(target_latlong) if target_latlong else None
                ),
                "manager": hex(M),
                "loaded_planets": [
                    {"k": p["k"], "planet": hex(p["planet"])} for p in planets
                ],
                "record_count": len(captured),
                "records": captured,
            }, indent=2))
            print(f"wrote placed crashed-building capture -> {out}")
    finally:
        mem.close()


if __name__ == "__main__":
    main()

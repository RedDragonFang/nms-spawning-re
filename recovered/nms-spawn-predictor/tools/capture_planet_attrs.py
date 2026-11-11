#!/usr/bin/env python3
"""Capture the 6 baseline planets' generation-attribute fields, live (NMS 5.97).

Read-only. This is the documented convergence point for finishing Track B's
crash-site TYPE/COUNT prediction offline: the count/placement chain
(`region_building_count` -> `region_placement_table` -> selector) is already
ported and internally validated, but it needs the per-planet `cGcPlanet`
attribute fields that the offline solar generator port does not yet derive
(that port is vtable-dispatched, a separate multi-session effort). One in-game
read of these fields:
  (1) instantly VALIDATES the ported count chain against the live array size,
  (2) yields shareable per-planet constants (same pattern that validated the
      runtime building-def table), and
  (3) anchors the offline field-maps so they become verifiable, not guesswork.

DETERMINISTIC chain (Ghidra-traced; see track-b memory + scan_crash_sites.py):
  P          = *(0x146b44dd8)
  M          = *(P + 0x7008b0)                      (= cGcSolarSystem)
  cGcPlanet[k] = M + 0x2630 + k*0xD9070  (k=0..5)   inline std::array<cGcPlanet,6>
Fallback (older interpretation, tried if the direct base looks wrong):
  regen_task = *(cGcPlanet[k] + 0x3ab8); planet = *(regen_task + 0x818)

SELF-VALIDATING ANCHOR: cGcPlanet+0x31a0 holds the per-planet generation seed,
which must equal galaxy.planet_seed for that planet. The tool reports whether the
read seed matches the predicted planet seed (given --ua), so a bad object / wrong
stride is caught immediately rather than producing silently-wrong attributes.

Attribute fields read (offline_planet_attributes_roadmap.md field map):
  +0x31a0 u64  per-planet seed (anchor; == galaxy.planet_seed)
  +0x31d8 i32  biome / planet type (count gates ==6/0xe/0xf)
  +0x31e0 i32  subtype (the ==1 weighted-roll precondition)
  +0x30f8 f32  water level (count: >0)
  +0x3238 i32  planet type enum (count: ==0xE waterworld / ==7)
  +0x323c i32  relic gate (count relic test: is_relic = not(type==7 or this!=3))
  +0x344c i32  corrupt/race (has_corrupt_sentinels = ==3)
  +0x3a4e u8   scrap-world flag

Usage:
  python tools/capture_planet_attrs.py [--pid N] [--ua 0xSYSTEM_UA]
        [--json OUT.json] [--no-validate]
  --ua: the system packed UniverseAddress (e.g. 0x00002700FC164930). Enables the
        planet-seed anchor cross-check and the count validation labelling.
"""
import argparse
import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "4_seed_engine"))
from dump_runtime_globals import ProcessMemory, find_nms_pid, find_image_base  # noqa: E402

PREFERRED_BASE = 0x140000000
DAT_146B44DD8 = 0x146B44DD8
OFF_MANAGER = 0x7008B0
OFF_GENERATOR = 0x51ADB0
OFF_PLANET_ARRAY = 0x2630
REGION_STRIDE = 0xD9070
REGION_COUNT = 6
OFF_REGEN_TASK = 0x3AB8
OFF_PLANET = 0x818
HEAP_LO, HEAP_HI = 0x10000, 0x7FFFFFFFFFFF

# cGcPlanet attribute offsets (relative to the cGcPlanet base).
# OFF_SEED confirmed live 2026-06-28: the per-planet seed sits at +0x31a0 (also
# mirrored at +0x10, +0x2a60, and the input-data copy +0x3a80=+0x3a60+0x20). The
# roadmap's +0x3140 was wrong. The count-input offsets below (+0x3238/+0x30f8/
# +0x323c/+0x344c/+0x3a4e) ARE correct -- verified against the FUN_1414db6d0
# decompile's param_5 reads and the live Korvax capture.
OFF_SEED = 0x31A0       # u64  anchor seed (== galaxy.planet_seed)
OFF_BIOME = 0x31D8      # i32  biome / planet type
OFF_SUBTYPE = 0x31E0    # i32  subtype (==1 precondition)
OFF_WATER = 0x30F8      # f32  water level
OFF_PTYPE = 0x3238      # i32  planet type enum (0xE waterworld / 7)
OFF_RELIC = 0x323C      # i32  relic gate
OFF_CORRUPT = 0x344C    # i32  corrupt/race (==3 -> corrupt sentinels)
OFF_SCRAP = 0x3A4E      # u8   scrap-world flag

# +0x32b8 cGcBuildingSpawnData[] array header (the live count to validate against).
CRASH_ARRAY_OFF = 0x32B8
MAX_ENTRIES = 100000
MAX_REGION_SLOTS = 4096


def _u64(mem, a):
    return struct.unpack("<Q", mem.read(a, 8))[0]


def _u32(mem, a):
    return struct.unpack("<I", mem.read(a, 4))[0]


def _i32(mem, a):
    return struct.unpack("<i", mem.read(a, 4))[0]


def _f32(mem, a):
    return struct.unpack("<f", mem.read(a, 4))[0]


def _u8(mem, a):
    return mem.read(a, 1)[0]


def _heap(p):
    return HEAP_LO < p < HEAP_HI


def _rebase(image_base, va):
    return image_base + (va - PREFERRED_BASE)


def resolve_manager(mem, image_base):
    dat = _rebase(image_base, DAT_146B44DD8)
    P = _u64(mem, dat)
    M = _u64(mem, P + OFF_MANAGER) if _heap(P) else 0
    return P, (M if _heap(M) else 0)


def _cstring(mem, ptr, limit=256):
    if not _heap(ptr):
        return ""
    try:
        raw = mem.read(ptr, limit)
    except Exception:
        return ""
    return raw.split(b"\0", 1)[0].decode("latin1", "replace")


def _seed_plausible(v):
    """A real cGc planet seed is a full-entropy 64-bit value (both halves set)."""
    if v == 0 or v < (1 << 32):
        return False
    return (v & 0xFFFFFFFF) != 0 and ((v >> 32) & 0xFFFFFFFF) != 0


def planet_candidates(mem, M, k):
    """Yield (label, base) candidate cGcPlanet bases for region slot k."""
    direct = M + OFF_PLANET_ARRAY + k * REGION_STRIDE
    yield "direct(M+0x2630+k*0xD9070)", direct
    try:
        regen = _u64(mem, direct + OFF_REGEN_TASK)
        if _heap(regen):
            planet = _u64(mem, regen + OFF_PLANET)
            if _heap(planet):
                yield "regen(*(*(base+0x3ab8)+0x818))", planet
    except Exception:
        pass


def read_attrs(mem, base):
    """Read the attribute block from a candidate cGcPlanet base. Returns dict or
    None if the memory is unreadable."""
    try:
        return {
            "base": base,
            "seed": _u64(mem, base + OFF_SEED),
            "biome": _i32(mem, base + OFF_BIOME),
            "subtype": _i32(mem, base + OFF_SUBTYPE),
            "water_level": round(_f32(mem, base + OFF_WATER), 6),
            "planet_type": _i32(mem, base + OFF_PTYPE),
            "relic_gate": _i32(mem, base + OFF_RELIC),
            "corrupt_race": _i32(mem, base + OFF_CORRUPT),
            "scrap_flag": _u8(mem, base + OFF_SCRAP),
        }
    except Exception:
        return None


def read_live_count(mem, base):
    """Read the live cGcPlanet+0x32b8 cGcBuildingSpawnData[] array size."""
    for ptr_off, cnt_off in ((CRASH_ARRAY_OFF, CRASH_ARRAY_OFF + 8),
                             (CRASH_ARRAY_OFF + 8, CRASH_ARRAY_OFF)):
        try:
            ptr = _u64(mem, base + ptr_off)
            cnt = _u32(mem, base + cnt_off)
        except Exception:
            continue
        if _heap(ptr) and 0 < cnt <= MAX_ENTRIES:
            return cnt
    return None


def read_region_selection(mem, M, attrs):
    """Capture the FUN_140233ce0 region-table selection used by planet gen.

    FUN_14153c570 clamps planet_type into 0..16, then calls
    FUN_140233ce0(generator, planet_type, relic_gate). The selected table entry
    is runtime data; this records the exact selected slot so the sparse
    planet_type=6 path can be anchored by a live capture before wiring a filter.
    """

    generator = M + OFF_GENERATOR
    region = int(attrs["planet_type"])
    if region < 0 or region > 0x10:
        region = 0
    requested = int(attrs["relic_gate"])
    count = _u32(mem, generator + 0x8C + region * 0x10)
    if count > MAX_REGION_SLOTS:
        raise RuntimeError(f"implausible region table count {count} for region {region}")
    slots_ptr = _u64(mem, generator + 0x90 + region * 0x10)

    pointers = []
    if count and _heap(slots_ptr):
        for i in range(count):
            pointers.append(_u64(mem, slots_ptr + i * 8))
    else:
        pointers = [0] * count

    selected = 0
    if 0 <= requested < count and _heap(pointers[requested]):
        selected = requested
    else:
        for i, ptr in enumerate(pointers):
            if _heap(ptr):
                selected = i
                break

    selected_ptr = pointers[selected] if 0 <= selected < len(pointers) else 0
    name_ptr = 0
    name = ""
    if _heap(selected_ptr):
        try:
            name_ptr = _u64(mem, selected_ptr + 0x10)
            name = _cstring(mem, name_ptr)
        except Exception:
            pass

    return {
        "generator": hex(generator),
        "planet_type_region": region,
        "requested_index_from_relic_gate": requested,
        "slot_count": count,
        "slots_ptr": hex(slots_ptr) if slots_ptr else None,
        "non_null_indices": [i for i, ptr in enumerate(pointers) if _heap(ptr)],
        "selected_index": selected,
        "selected_entry": hex(selected_ptr) if selected_ptr else None,
        "selected_name_ptr": hex(name_ptr) if name_ptr else None,
        "selected_name": name,
    }


def predicted_planet_seeds(ua):
    """Map region slot k (0-based) -> predicted planet seed from galaxy.py."""
    import galaxy
    try:
        layout = galaxy.planet_layout_from_address(ua)
    except Exception:
        return {}
    return {i: entry["seed"] for i, entry in enumerate(layout)}


def validate_count(attrs, live_count):
    """Build PlanetPlacementContext from captured attrs and compare
    region_building_count to the live +0x32b8 array size. Returns (predicted, ok)."""
    import crash_sites
    try:
        defs = crash_sites.load_runtime_building_defs()
    except Exception as e:
        return None, f"defs load failed: {e}"
    ctx = crash_sites.PlanetPlacementContext(
        planet_type=attrs["planet_type"],
        relic_gate_value=attrs["relic_gate"],
        water_level=attrs["water_level"],
        has_corrupt_sentinels=(attrs["corrupt_race"] == 3),
        is_scrap_world=bool(attrs["scrap_flag"]),
    )
    try:
        total, _ = crash_sites.region_building_count(defs, ctx, scene_code_pass=True)
    except Exception as e:
        return None, f"count failed: {e}"
    ok = (live_count is not None and total == live_count)
    return total, ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pid", type=int, default=None)
    ap.add_argument("--ua", help="system packed UniverseAddress hex (e.g. 0x2700FC164930)")
    ap.add_argument("--json", help="write captured attrs to this JSON fixture")
    ap.add_argument("--region-json", help="write region-selection capture JSON")
    ap.add_argument("--no-validate", action="store_true",
                    help="skip the count cross-check (just dump attrs)")
    args = ap.parse_args()

    ua = int(args.ua, 16) if args.ua else None
    pred_seeds = predicted_planet_seeds(ua) if ua else {}

    pid = args.pid or find_nms_pid()
    if not pid:
        sys.exit("NMS process not found (is the game running?)")
    image_base, _ = find_image_base(pid)
    mem = ProcessMemory(pid)
    captured = []
    try:
        P, M = resolve_manager(mem, image_base)
        print(f"image_base={hex(image_base)}  P={_h(P)}  M={_h(M)}")
        if not M:
            sys.exit("cGcSolarSystem M not resolved (load a save / be in-system).")

        for k in range(REGION_COUNT):
            best = None
            for label, base in planet_candidates(mem, M, k):
                attrs = read_attrs(mem, base)
                if not attrs:
                    continue
                seed_ok = _seed_plausible(attrs["seed"])
                # Prefer a candidate whose anchor seed is plausible (and matches the
                # predicted planet seed when we have one).
                matches_pred = (ua is not None and
                                attrs["seed"] in set(pred_seeds.values()))
                score = (2 if matches_pred else 0) + (1 if seed_ok else 0)
                if best is None or score > best[0]:
                    best = (score, label, attrs)
            if best is None:
                print(f"\nplanet k={k}: no readable candidate")
                continue
            _, label, attrs = best
            attrs["k"] = k
            attrs["source"] = label
            attrs["seed_hex"] = f"0x{attrs['seed']:016x}"

            anchor = ""
            if ua is not None:
                want = pred_seeds.get(k)
                if want is not None:
                    match = attrs["seed"] == want
                    attrs["seed_anchor_match"] = match
                    anchor = (f"  seed {'==' if match else '!='} predicted "
                              f"0x{want:016x} {'OK' if match else 'MISMATCH'}")

            live_count = read_live_count(mem, attrs["base"])
            attrs["live_array_count"] = live_count
            try:
                attrs["region_selection"] = read_region_selection(mem, M, attrs)
            except Exception as e:
                attrs["region_selection_error"] = str(e)

            line = (f"\nplanet k={k}  base={hex(attrs['base'])}  [{label}]"
                    f"\n  seed={attrs['seed_hex']}{anchor}"
                    f"\n  biome={attrs['biome']}  subtype={attrs['subtype']}"
                    f"  planet_type={attrs['planet_type']}"
                    f"  water={attrs['water_level']}"
                    f"  relic_gate={attrs['relic_gate']}"
                    f"  corrupt_race={attrs['corrupt_race']}"
                    f"  scrap={attrs['scrap_flag']}")
            print(line)
            rs = attrs.get("region_selection")
            if rs:
                print("  region_select: "
                      f"region={rs['planet_type_region']} "
                      f"requested={rs['requested_index_from_relic_gate']} "
                      f"selected={rs['selected_index']} "
                      f"name={rs['selected_name']!r}")

            if not args.no_validate:
                predicted, ok = validate_count(attrs, live_count)
                attrs["predicted_count"] = predicted if isinstance(predicted, int) else None
                if isinstance(predicted, int):
                    verdict = ("VALIDATED" if ok else
                               f"MISMATCH (live={live_count})")
                    attrs["count_validated"] = bool(ok)
                    print(f"  region_building_count -> {predicted}   [{verdict}]")
                else:
                    print(f"  region_building_count -> (skipped: {predicted})")

            captured.append(attrs)

        if args.json and captured:
            out = Path(args.json)
            out.write_text(json.dumps(
                {"system_ua_hex": args.ua, "planets": captured}, indent=2))
            print(f"\nwrote {len(captured)} planet attr records -> {out}")
        if args.region_json and captured:
            out = Path(args.region_json)
            out.write_text(json.dumps({
                "schema_version": 1,
                "system_ua_hex": args.ua,
                "source": "live FUN_14153c570/FUN_140233ce0 region selection",
                "planets": [
                    {
                        "k": c.get("k"),
                        "seed": c.get("seed"),
                        "seed_hex": c.get("seed_hex"),
                        "planet_type": c.get("planet_type"),
                        "relic_gate": c.get("relic_gate"),
                        "live_array_count": c.get("live_array_count"),
                        "region_selection": c.get("region_selection"),
                        "region_selection_error": c.get("region_selection_error"),
                    }
                    for c in captured
                ],
            }, indent=2))
            print(f"wrote region-selection capture -> {out}")

        # Summary
        if not args.no_validate:
            vals = [c for c in captured if c.get("predicted_count") is not None]
            good = sum(1 for c in vals if c.get("count_validated"))
            print(f"\n=> count validation: {good}/{len(vals)} planets match live "
                  f"+0x32b8 size."
                  + ("  All match: the offline count chain is confirmed; these "
                     "attrs are the shareable per-planet constants." if vals and
                     good == len(vals) else
                     "  Mismatches: capture is good but a count gate needs "
                     "refinement (compare biome/water/type vs the per-cell trace)."))
    finally:
        mem.close()


def _h(v):
    return hex(v) if v else "None"


if __name__ == "__main__":
    main()

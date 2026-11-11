#!/usr/bin/env python3
"""Capture the live building placement table + override list per planet (NMS 5.97).

Read-only. Targets the three unknowns recorded in
okf/open_questions/sector_placement_table_filter.md and
data/crash_sites/fixtures/placement_filter_probe_20260703.json:

  1. The runtime-initialised selector globals (zero in the static image):
       DAT_144869f64  slot scale in FUN_1414d5d10 (slot = int(f1 * scale);
                      fixture evidence pins ~999.0 or 1000.0)
       DAT_144869904  the "GUARANTEED" probability sentinel written by
                      FUN_1414db6d0's table builder
       DAT_1448683a0  f64 RNG->float scale (expected 2^-32)
       DAT_144869db4  f32 scale used on the FMix'd param_5 in FUN_1414d5d10
       DAT_144f88f74  f32 threshold in the '\x02' scene-code branch
  2. The planet-wide placement table: cGcPlanet+0x32C8 vector, reserved
     1000 12-byte entries {i32 building_base_index, f32 probability,
     u8 enabled} (FUN_1414db6d0:195,292-293,332-378); cell c occupies
     indices c*10..c*10+9.
  3. The override list: cGcPlanet+0x32D8 ptr / +0x32E0 count
     (FUN_141183140:345-356 reads entries at ptr+0x10 + i*0x30:
     u64 sector_id@+0, u8 valid@+8, i32 building_index@+0x10).

The planet-resolution chain and anchor validation mirror
capture_planet_attrs.py (P = *(0x146b44dd8), M = *(P+0x7008b0),
cGcPlanet[k] = M + 0x2630 + k*0xD9070).

Usage:
  python tools/capture_placement_table.py [--pid N] [--json OUT.json]
"""
import argparse
import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "4_seed_engine"))
from dump_runtime_globals import ProcessMemory, find_nms_pid, find_image_base  # noqa: E402
from capture_planet_attrs import (  # noqa: E402
    resolve_manager, planet_candidates, read_attrs, _rebase, _heap,
    _u64, _u32, _i32, _f32, _u8, REGION_COUNT, _seed_plausible,
)

GLOBALS = {
    # name: (VA, type)
    "DAT_144869f64_slot_scale": (0x144869F64, "f32"),
    "DAT_144869904_guaranteed_prob": (0x144869904, "f32"),
    "DAT_1448683a0_rng_scale": (0x1448683A0, "f64"),
    "DAT_144869db4_param5_scale": (0x144869DB4, "f32"),
    "DAT_144f88f74_scenecode2_threshold": (0x144F88F74, "f32"),
    "DAT_144f78958_flag": (0x144F78958, "u8"),
    "DAT_144f7888d_flag": (0x144F7888D, "u8"),
}

OFF_SPAWN_ARRAY = 0x32B8   # param_9[0]: cGcBuildingSpawnData* (0xE0 stride)
OFF_SPAWN_COUNT = 0x32C0   # param_9[1]
OFF_TABLE_PTR = 0x32C8     # param_9[2]: the 1000x12-byte selector table
OFF_OVERRIDE_PTR = 0x32D8  # param_9[4]
OFF_OVERRIDE_CNT = 0x32E0  # param_9[5]
TABLE_ENTRIES = 1000
ENTRY_SIZE = 12
OVERRIDE_HEADER = 0x10     # first entry starts at ptr+0x10 (FUN_141183140:347)
OVERRIDE_STRIDE = 0x30
MAX_OVERRIDES = 4096


def read_global(mem, image_base, va, kind):
    a = _rebase(image_base, va)
    if kind == "f32":
        return _f32(mem, a)
    if kind == "f64":
        return struct.unpack("<d", mem.read(a, 8))[0]
    if kind == "u8":
        return _u8(mem, a)
    raise ValueError(kind)


def read_placement_table(mem, base):
    ptr = _u64(mem, base + OFF_TABLE_PTR)
    if not _heap(ptr):
        return None
    raw = mem.read(ptr, TABLE_ENTRIES * ENTRY_SIZE)
    entries = []
    for i in range(TABLE_ENTRIES):
        bi, prob, enabled = struct.unpack_from("<if?", raw, i * ENTRY_SIZE)
        pad = raw[i * ENTRY_SIZE + 9: i * ENTRY_SIZE + 12]
        entries.append({
            "index": i, "cell": i // 10, "slot": i % 10,
            "building_index": bi, "probability": prob,
            "enabled": bool(enabled),
            "pad": pad.hex() if any(pad) else None,
        })
    return {"ptr": hex(ptr), "entries": entries}


def read_override_list(mem, base):
    ptr = _u64(mem, base + OFF_OVERRIDE_PTR)
    cnt = _i32(mem, base + OFF_OVERRIDE_CNT)
    out = {"ptr": hex(ptr) if ptr else None, "count": cnt, "entries": []}
    if not _heap(ptr) or not (0 < cnt <= MAX_OVERRIDES):
        return out
    for i in range(cnt):
        e = ptr + OVERRIDE_HEADER + i * OVERRIDE_STRIDE
        raw = mem.read(e, OVERRIDE_STRIDE)
        sector_id, = struct.unpack_from("<Q", raw, 0)
        valid = raw[8]
        building_index, = struct.unpack_from("<i", raw, 0x10)
        out["entries"].append({
            "sector_id_hex": f"0x{sector_id:016x}",
            "valid": bool(valid),
            "building_index": building_index,
            "raw": raw.hex(),
        })
    return out


def summarize_table(table):
    """Print only the interesting (enabled or nonzero) slots."""
    if not table:
        print("  table: unreadable")
        return
    active = [e for e in table["entries"]
              if e["enabled"] or e["probability"] != 0.0 or e["building_index"] != 0]
    print(f"  table@{table['ptr']}: {len(active)} non-trivial of {TABLE_ENTRIES}")
    for e in active[:80]:
        print(f"    idx={e['index']:4d} (cell {e['cell']:2d} slot {e['slot']}) "
              f"bi={e['building_index']:4d} prob={e['probability']!r} "
              f"enabled={e['enabled']}")
    if len(active) > 80:
        print(f"    ... {len(active) - 80} more")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pid", type=int, default=None)
    ap.add_argument("--json", help="write full capture to this JSON fixture")
    args = ap.parse_args()

    pid = args.pid or find_nms_pid()
    if not pid:
        sys.exit("NMS process not found (is the game running?)")
    image_base, _ = find_image_base(pid)
    mem = ProcessMemory(pid)
    capture = {"schema_version": 1, "pid": pid, "image_base": hex(image_base),
               "globals": {}, "planets": []}
    try:
        print("=== runtime globals ===")
        for name, (va, kind) in GLOBALS.items():
            try:
                v = read_global(mem, image_base, va, kind)
            except Exception as e:
                v = f"ERR {e}"
            capture["globals"][name] = v
            print(f"  {name} = {v!r}")

        P, M = resolve_manager(mem, image_base)
        if not M:
            sys.exit("cGcSolarSystem M not resolved (load a save / be in-system).")
        print(f"\nP={hex(P)} M={hex(M)}")

        for k in range(REGION_COUNT):
            best = None
            for label, base in planet_candidates(mem, M, k):
                attrs = read_attrs(mem, base)
                if attrs and _seed_plausible(attrs["seed"]):
                    best = (label, attrs)
                    break
            if not best:
                print(f"\nplanet k={k}: no readable candidate")
                continue
            label, attrs = best
            base = attrs["base"]
            print(f"\nplanet k={k} base={hex(base)} seed=0x{attrs['seed']:016x} [{label}]")
            table = read_placement_table(mem, base)
            overrides = read_override_list(mem, base)
            summarize_table(table)
            print(f"  overrides@{overrides['ptr']}: count={overrides['count']}")
            for e in overrides["entries"][:20]:
                print(f"    sector_id={e['sector_id_hex']} valid={e['valid']} "
                      f"bi={e['building_index']}")
            rec = dict(attrs)
            rec.update({
                "k": k, "base": hex(base),
                "seed_hex": f"0x{attrs['seed']:016x}",
                "spawn_count": _i32(mem, base + OFF_SPAWN_COUNT),
                "table": table,
                "overrides": overrides,
            })
            capture["planets"].append(rec)

        if args.json:
            Path(args.json).write_text(json.dumps(capture, indent=1))
            print(f"\nwrote capture -> {args.json}")
    finally:
        mem.close()


if __name__ == "__main__":
    main()

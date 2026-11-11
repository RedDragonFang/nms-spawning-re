#!/usr/bin/env python3
"""Dump NMS 5.97 GcBuildingDefinitionData[63] from a running process (Track B item 3).

Read-only. Resolves the building-definition table via the static pointer chain
recovered from Ghidra (see docs/crash_site_generation.md), so it needs no memory
scanning:

    P   = *(0x146b44dd8)        # DAT_146b44dd8 global pointer
    M   = *(P + 0x7008b0)
    gen = M + 0x51adb0          # cGcPlanetBuildingGenerator
    T   = *(gen)                # mpBuildingTable = GcBuildingDefinitionTable
    BuildingPlacement[k] = T + k*0xa0   (k = 0..62)

Validated by reading the ClusterLayouts List at T+0xfc00 (template offset). The
0xa0 GcBuildingDefinitionData layout matches the libMBIN template / Ghidra
runtime offsets.

Usage:  python tools/dump_runtime_building_defs.py [--pid N] [--out FILE]
The game must be running (ideally in-game; the table is loaded as metadata).
"""
import argparse
import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dump_runtime_globals import ProcessMemory, find_nms_pid, find_image_base  # noqa: E402

PREFERRED_BASE = 0x140000000
DAT_146B44DD8 = 0x146B44DD8
OFF_MANAGER = 0x7008B0     # *(P + 0x7008b0)
OFF_GENERATOR = 0x51ADB0   # generator = M + 0x51adb0
ENTRY_SIZE = 0xA0
ENTRY_COUNT = 63
CLUSTERLAYOUTS_OFF = 0xFC00  # List<...> in GcBuildingDefinitionTable
CLUSTER_LAYOUT_STRIDE = 0x30
CLUSTER_MEMBER_STRIDE = 0x10
CLUSTER_MEMBER_CELL_OFF = 0x0C
HEAP_LO, HEAP_HI = 0x10000, 0x7FFFFFFFFFFF

# GcBuildingDefinitionData field offsets (libMBIN GcBuildingDefinitionData,
# confirmed == Ghidra runtime offsets).
FIELDS = {
    "AABBOverrideMax": (0x00, "3f"),
    "AABBOverrideMin": (0x10, "3f"),
    "Density": (0x50, "8f"),            # inline float[8]
    "Flattening": (0x70, "i"),
    "WaterPlacement": (0x74, "i"),
    "ClusterSpacing": (0x78, "f"),
    "MaxHeight": (0x7C, "f"),
    "MinHeight": (0x80, "f"),
    "NumModelsToGenerate": (0x84, "i"),
    "NumOverridesToGenerate": (0x88, "i"),
    "NumOverridesToGenerateWaterworlds": (0x8C, "i"),
    "OverrideRadius": (0x90, "f"),
}


def _u64(mem, addr):
    return struct.unpack("<Q", mem.read(addr, 8))[0]


def _i32(mem, addr):
    return struct.unpack("<i", mem.read(addr, 4))[0]


def _str(buf, off, size):
    return buf[off:off + size].split(b"\0", 1)[0].decode("latin1", "replace")


def _rebase(image_base, va):
    return image_base + (va - PREFERRED_BASE)


def _heap(addr):
    return HEAP_LO < addr < HEAP_HI


def _looks_like_table(mem, table):
    """Validate a candidate table via its ClusterLayouts List pointer/count."""
    try:
        cl_ptr = _u64(mem, table + CLUSTERLAYOUTS_OFF)
        cl_cnt = struct.unpack("<I", mem.read(table + CLUSTERLAYOUTS_OFF + 8, 4))[0]
    except Exception:
        return False
    return 0x10000 < cl_ptr < 0x7FFFFFFFFFFF and 0 < cl_cnt < 4096


def resolve_table(mem, image_base):
    """Return (table_addr, how) trying both DAT_ interpretations."""
    dat = _rebase(image_base, DAT_146B44DD8)
    attempts = []
    # interpretation A: DAT holds a pointer P; M = *(P + off)
    try:
        P = _u64(mem, dat)
        attempts.append(("deref", P))
    except Exception:
        pass
    # interpretation B: DAT is itself the struct base
    attempts.append(("base", dat))
    for how, P in attempts:
        try:
            M = _u64(mem, P + OFF_MANAGER)
            gen = M + OFF_GENERATOR
            table = _u64(mem, gen)
        except Exception:
            continue
        if _looks_like_table(mem, table):
            return table, how, P, M, gen
    return None


def parse_entry(buf):
    out = {}
    for name, (off, fmt) in FIELDS.items():
        vals = struct.unpack_from("<" + fmt, buf, off)
        out[name] = [round(v, 6) for v in vals] if len(vals) > 1 else (
            round(vals[0], 6) if fmt in ("f",) else vals[0]
        )
    out["TextureNameHint"] = _str(buf, 0x20, 0x20)
    out["ClusterLayout"] = _str(buf, 0x40, 0x10)
    r = buf[0x94:0x98]
    out["PlanetRestrictions"] = {
        "RequiresCorruptSentinels": bool(r[0]),
        "RequiresRelicWorld": bool(r[1]),
        "RequiresScrapWorld": bool(r[2]),
        "RequiresWater": bool(r[3]),
    }
    out["EnabledWhenPlanetHasNoNPCs"] = bool(buf[0x98])
    out["GivesShelter"] = bool(buf[0x99])
    out["IgnoreParticlesInAABB"] = bool(buf[0x9A])
    return out


def read_cluster_membership(mem, table):
    """Read ClusterLayouts membership and return (used_cells, layout_records).

    FUN_1414db6d0 first marks mabUsedInCluster by walking the building table's
    ClusterLayouts list at table+0xfc00. Each 0x30-byte list header has
    begin@+0x0 and count@+0x8; each 0x10-byte member marks the region cell at
    member+0xc.
    """

    layouts_begin = _u64(mem, table + CLUSTERLAYOUTS_OFF)
    layout_count = _i32(mem, table + CLUSTERLAYOUTS_OFF + 8)
    if not _heap(layouts_begin) or layout_count < 0 or layout_count > 4096:
        raise RuntimeError(
            f"implausible ClusterLayouts list begin={hex(layouts_begin)} "
            f"count={layout_count}"
        )

    used_cells = set()
    layouts = []
    for layout_index in range(layout_count):
        header = layouts_begin + layout_index * CLUSTER_LAYOUT_STRIDE
        members_begin = _u64(mem, header)
        member_count = _i32(mem, header + 8)
        if member_count < 0 or member_count > 4096:
            raise RuntimeError(
                f"implausible ClusterLayouts[{layout_index}] count={member_count}"
            )
        if member_count and not _heap(members_begin):
            raise RuntimeError(
                f"implausible ClusterLayouts[{layout_index}] "
                f"members={hex(members_begin)} count={member_count}"
            )

        cells = []
        for member_index in range(member_count):
            member = members_begin + member_index * CLUSTER_MEMBER_STRIDE
            cell = mem.read(member + CLUSTER_MEMBER_CELL_OFF, 1)[0]
            if cell >= ENTRY_COUNT:
                raise RuntimeError(
                    f"ClusterLayouts[{layout_index}][{member_index}] "
                    f"cell {cell} outside 0..{ENTRY_COUNT - 1}"
                )
            used_cells.add(cell)
            cells.append(cell)

        layouts.append({
            "layout_index": layout_index,
            "members_begin": hex(members_begin),
            "member_count": member_count,
            "cells": cells,
        })

    return sorted(used_cells), layouts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pid", type=int, default=None)
    ap.add_argument("--out", default=str(
        Path(__file__).resolve().parents[1]
        / "data" / "crash_sites" / "fixtures" / "building_definitions_runtime.json"))
    ap.add_argument("--cluster-out", default=str(
        Path(__file__).resolve().parents[1]
        / "data" / "crash_sites" / "fixtures" / "cluster_membership_runtime.json"))
    args = ap.parse_args()

    pid = args.pid or find_nms_pid()
    if not pid:
        sys.exit("NMS process not found (is the game running?)")
    image_base, _ = find_image_base(pid)
    mem = ProcessMemory(pid)
    try:
        res = resolve_table(mem, image_base)
        if not res:
            sys.exit("could not resolve the building table via the pointer chain "
                     "(table may be unloaded; try while in-game on a planet)")
        table, how, P, M, gen = res
        block = mem.read(table, ENTRY_SIZE * ENTRY_COUNT)
        cluster_cells, cluster_layouts = read_cluster_membership(mem, table)
    finally:
        mem.close()

    entries = [parse_entry(block[i * ENTRY_SIZE:(i + 1) * ENTRY_SIZE])
               for i in range(ENTRY_COUNT)]
    result = {
        "schema_version": 1,
        "nms_build": "170671 (5.97)",
        "source": "live process GcBuildingDefinitionTable.BuildingPlacement[63]",
        "pointer_chain": {
            "dat_146b44dd8_rebased": hex(_rebase(image_base, DAT_146B44DD8)),
            "interpretation": how,
            "manager": hex(M), "generator": hex(gen), "table": hex(table),
            "image_base": hex(image_base),
        },
        "entry_count": ENTRY_COUNT,
        "entries": entries,
    }
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(result, indent=1))
    cluster_result = {
        "schema_version": 1,
        "nms_build": "170671 (5.97)",
        "source": "live process GcBuildingDefinitionTable.ClusterLayouts",
        "pointer_chain": result["pointer_chain"],
        "cluster_layouts_offset": hex(CLUSTERLAYOUTS_OFF),
        "layout_count": len(cluster_layouts),
        "used_in_cluster_cells": cluster_cells,
        "layouts": cluster_layouts,
    }
    Path(args.cluster_out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.cluster_out).write_text(json.dumps(cluster_result, indent=1))
    nonempty = sum(1 for e in entries
                   if e["NumModelsToGenerate"] or any(e["Density"]))
    print(f"resolved table @ {hex(table)} (via {how}); wrote {args.out}")
    print(f"  wrote {args.cluster_out}; "
          f"{len(cluster_cells)} used-in-cluster cells={cluster_cells}")
    print(f"  {nonempty}/{ENTRY_COUNT} entries have content; "
          f"sample[0] cluster={entries[0]['ClusterLayout']!r} "
          f"nmodels={entries[0]['NumModelsToGenerate']}")


if __name__ == "__main__":
    main()

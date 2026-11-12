#!/usr/bin/env python3
"""Parse the 63 GcBuildingDefinitionData rows from planetbuildingtable.mbin.

`metadata/simulation/environment/planetbuildingtable.mbin` (NMSARC.Precache.pak)
is a GcBuildingDefinitionTable. Its first member, BuildingPlacement[63], is laid
out as 63 fixed 0xA0-byte rows starting right after the 0x20-byte MBIN header,
the same layout as the runtime struct read by tools/dump_runtime_building_defs.py.
Row k is the definition for BuildingClassEnum value k (crash_sites.BUILDING_CLASS_NAMES).

History: until 2026-11-11 this file parsed a *different* Precache file. The pak
reader had an offset bug (okf finding hgpak-offset-base-bug), so the "building
table" we had was a foliage/prop placement table. The old "BASE / VEHICLECRASH
records" catalog and the claim that MBINCompiler cannot decode the file both
came from those wrong bytes.

Output fixture: data/crash_sites/fixtures/building_definitions_offline.json, in
the same {"entries": [...]} format as the runtime dumper, so
crash_sites.load_runtime_building_defs() reads it unchanged.

Run:  python -B 2_mbin_analysis/parse_planetbuildingtable.py [table.mbin]
"""
from __future__ import annotations

import hashlib
import json
import re
import struct
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "tools"))

from dump_runtime_building_defs import ENTRY_COUNT, ENTRY_SIZE, parse_entry  # noqa: E402

DEFAULT_TABLE = PROJECT / "data" / "crash_sites" / "raw" / "planetbuildingtable.mbin"
DEFAULT_OUT = PROJECT / "data" / "crash_sites" / "fixtures" / "building_definitions_offline.json"

MBIN_MAGIC = b"\xcc\xcc\xcc\xcc"
ROWS_OFFSET = 0x20          # BuildingPlacement[0] follows the MBIN header
MIN_HEIGHT_OFFSET = 0x80    # GcBuildingDefinitionData.MinHeight
MIN_HEIGHT_DEFAULT = -9999.0
_PATH_RE = re.compile(rb"(?:MODELS|METADATA)/[A-Z0-9_/.\-]+\.MBIN")


def parse_table(path: Path | str = DEFAULT_TABLE) -> dict:
    data = Path(path).read_bytes()
    if data[:4] != MBIN_MAGIC:
        raise ValueError(f"{path}: no MBIN magic; was it extracted with the fixed hgpak reader?")
    end = ROWS_OFFSET + ENTRY_COUNT * ENTRY_SIZE
    rows = [data[ROWS_OFFSET + k * ENTRY_SIZE: ROWS_OFFSET + (k + 1) * ENTRY_SIZE]
            for k in range(ENTRY_COUNT)]
    sentinels = [struct.unpack_from("<f", r, MIN_HEIGHT_OFFSET)[0] for r in rows]
    if any(s != MIN_HEIGHT_DEFAULT for s in sentinels):
        raise ValueError("row layout check failed: MinHeight != -9999.0 in some row")
    return {
        "source": "metadata/simulation/environment/planetbuildingtable.mbin (NMSARC.Precache.pak)",
        "table_md5": hashlib.md5(data).hexdigest(),
        "layout": f"BuildingPlacement[{ENTRY_COUNT}] x {ENTRY_SIZE:#x} at {ROWS_OFFSET:#x}..{end:#x}",
        "parser": "2_mbin_analysis/parse_planetbuildingtable.py",
        "entries": [parse_entry(r) for r in rows],
        "building_files": [m.group().decode() for m in _PATH_RE.finditer(data, end)],
    }


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_TABLE
    table = parse_table(path)
    DEFAULT_OUT.parent.mkdir(parents=True, exist_ok=True)
    DEFAULT_OUT.write_text(json.dumps(table, indent=1) + "\n")
    print(f"parsed {len(table['entries'])} rows, {len(table['building_files'])} building files -> {DEFAULT_OUT}")


if __name__ == "__main__":
    main()

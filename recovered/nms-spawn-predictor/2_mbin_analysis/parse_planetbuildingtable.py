#!/usr/bin/env python3
"""Bespoke parser for NMS 5.97 planetbuildingtable.mbin (Track B, item 3).

WHY BESPOKE: this file ships ONLY in NMSARC.Precache.pak, which stores *baked,
headerless* bodies. The baked form serialises Lists inline as
`[ffffffff marker][int count][payload...]` instead of libMBIN's offset+count
form, so neither MBINCompiler nor any released libMBIN (6.43/6.44/6.45) can
decompile it -- proven: a synthesised GcBuildingDefinitionTable header + body
fed to MBINCompiler-linux throws `MbinException: Non-negative number required`.
See docs/crash_site_generation.md and the mbin-struct-drift memory.

WHAT IS RELIABLE (and what this parser emits): the record skeleton is
unambiguous --
    [TYPE TkID @O][16B marker][VARIANT TkID @O+0x20][param block][optional
     SCENE .MBIN path][baked sub-lists] ... up to the next TYPE header.
So per record we extract: building type, variant, embedded scene path(s), and
the raw float32 param block (kept RAW: the libMBIN field *names* such as
Density/FlattenType cannot be safely mapped onto the drifted baked offsets, so
this parser does NOT label individual numerics).

Cross-check: the 110 VEHICLECRASH records here reproduce the counts of the
independently-validated scan_vehiclecrash_filename_entries() in crash_sites.py.

Run:  python -B 2_mbin_analysis/parse_planetbuildingtable.py
"""
from __future__ import annotations

import json
import re
import struct
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
DEFAULT_TABLE = PROJECT / "data" / "crash_sites" / "raw" / "planetbuildingtable.mbin"
DEFAULT_OUT = PROJECT / "data" / "crash_sites" / "fixtures" / "planetbuildingtable_catalog.json"

# A baked record header is two consecutive null-padded TkID<16> fields:
#   TYPE at O, VARIANT at O+0x20 (the 16 bytes at O+0x10 are a list marker/pad).
_TKID = 16
_VARIANT_OFFSET = 0x20
_SCENE_RE = re.compile(rb"[A-Z][ -~]{4,}\.MBIN")


def _tkid(data: bytes, off: int) -> str | None:
    """Return a null-padded ASCII TkID<16> at off, or None."""
    if off + _TKID > len(data):
        return None
    b = data[off : off + _TKID]
    z = b.find(b"\0")
    if z <= 0:
        return None
    if b[z:_TKID] != b"\0" * (_TKID - z):  # rest of the field must be null padding
        return None
    try:
        t = b[:z].decode("ascii")
    except UnicodeDecodeError:
        return None
    if t[0].isalpha() and all(c.isalnum() or c == "_" for c in t):
        return t
    return None


def _find_headers(data: bytes) -> list[tuple[int, str, str]]:
    """Locate record headers (TYPE@O + VARIANT@O+0x20) at 4-byte alignment."""
    headers: list[tuple[int, str, str]] = []
    for o in range(0, len(data) - 0x30, 4):
        t = _tkid(data, o)
        if not t:
            continue
        v = _tkid(data, o + _VARIANT_OFFSET)
        if not v:
            continue
        if headers and o - headers[-1][0] < _VARIANT_OFFSET:
            continue  # skip a header overlapping the previous one
        headers.append((o, t, v))
    # Real building types recur (BASE, VEHICLECRASH); a singleton type is a
    # nested TkID pair inside another record's baked sub-structure, not a
    # top-level header -- drop it.
    counts: dict[str, int] = {}
    for _, t, _v in headers:
        counts[t] = counts.get(t, 0) + 1
    return [h for h in headers if counts[h[1]] > 1]


def _scene_paths(seg: bytes) -> list[str]:
    out, seen = [], set()
    for m in _SCENE_RE.finditer(seg):
        s = m.group().decode("latin1")
        if s not in seen:
            seen.add(s)
            out.append(s)
    return out


def _raw_params(seg: bytes) -> list[float]:
    """float32 view of the param block (after the header), finite & in range.

    Deliberately unnamed: these are the raw tuning numbers; mapping them to
    libMBIN field names (Density/ClusterSpacing/heights/...) is not safe given
    the baked-format drift, so callers must treat them as opaque.
    """
    vals = []
    for off in range(0, len(seg) - 3, 4):
        f = struct.unpack_from("<f", seg, off)[0]
        if f == f and abs(f) < 1e9 and (f == 0.0 or 1e-4 <= abs(f) <= 1e6):
            vals.append(round(f, 6))
    return vals


def parse_table(path: Path | str = DEFAULT_TABLE) -> dict:
    data = Path(path).read_bytes()
    headers = _find_headers(data)
    records = []
    for i, (off, btype, variant) in enumerate(headers):
        end = headers[i + 1][0] if i + 1 < len(headers) else len(data)
        body = data[off + _VARIANT_OFFSET + _TKID : end]  # bytes after the variant TkID
        records.append(
            {
                "offset": off,
                "building_type": btype,
                "variant": variant,
                "scene_paths": _scene_paths(body),
                "raw_params": _raw_params(body),
            }
        )
    type_counts: dict[str, int] = {}
    for r in records:
        type_counts[r["building_type"]] = type_counts.get(r["building_type"], 0) + 1
    return {
        "source": "data/crash_sites/raw/planetbuildingtable.mbin (NMSARC.Precache.pak, baked body)",
        "nms_version": "5.97",
        "parser": "2_mbin_analysis/parse_planetbuildingtable.py",
        "note": (
            "Baked Precache body; not MBINCompiler-decodable. building_type, "
            "variant and scene_paths are reliable; raw_params are unmapped float32 "
            "tuning values (field names not recoverable from the drifted layout)."
        ),
        "record_count": len(records),
        "type_counts": type_counts,
        "records": records,
    }


def main() -> None:
    catalog = parse_table()
    DEFAULT_OUT.parent.mkdir(parents=True, exist_ok=True)
    DEFAULT_OUT.write_text(json.dumps(catalog, indent=1))
    tc = catalog["type_counts"]
    print(f"parsed {catalog['record_count']} records -> {DEFAULT_OUT}")
    print("type counts:", tc)
    vc = [r for r in catalog["records"] if r["building_type"] == "VEHICLECRASH"]
    variants: dict[str, int] = {}
    for r in vc:
        variants[r["variant"]] = variants.get(r["variant"], 0) + 1
    print("VEHICLECRASH variants:", variants)


if __name__ == "__main__":
    main()

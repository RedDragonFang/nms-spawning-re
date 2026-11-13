#!/usr/bin/env python3
"""Dump a reflection field table from NMS.exe by a field name it contains.

Field records are 0x58 bytes: +0 name pointer, then type/hash words, size and
offset (layout as seen in the 26540391 tables). Given a field name, this finds
every record whose name pointer targets that exact string and prints the
contiguous run of records around it (one struct's fields).

Usage: reflect.py NMS.exe FieldName [FieldName ...]
       reflect.py NMS.exe --class cGcSomeClass   (class info: name ptr @0,
       field table ptr @0x18, field count = low u32 @0x20)
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pe_reader import PE  # noqa: E402

REC = 0x58


def cstr(pe, va, limit=80):
    o = pe.off(va)
    if o is None:
        return None
    s = pe.m[o:o + limit].split(b"\0")[0]
    if not s or any(c < 0x20 or c > 0x7e for c in s):
        return None
    return s.decode()


def rec(pe, va):
    raw = pe.read(va, REC)
    name = cstr(pe, struct.unpack_from("<Q", raw, 0)[0])
    words = struct.unpack_from("<10Q", raw, 8)
    return name, raw, words


def dump(pe, name):
    for sva in pe.find(b"\0" + name.encode() + b"\0"):
        sva += 1
        for pva in pe.find(struct.pack("<Q", sva)):
            if rec(pe, pva)[0] != name:
                continue
            lo = pva
            while rec(pe, lo - REC)[0]:
                lo -= REC
            hi = pva
            while rec(pe, hi + REC)[0]:
                hi += REC
            print(f"== {name}: record {pva:#x}, table {lo:#x}..{hi:#x}")
            va = lo
            while va <= hi:
                n, raw, w = rec(pe, va)
                ints = struct.unpack_from("<20I", raw, 8)
                print(f"  {va:#x} {n:32s} " + " ".join(f"{x:x}" for x in ints))
                va += REC


def dump_class(pe, cname):
    for sva in pe.find(b"\0" + cname.encode() + b"\0"):
        sva += 1
        for cva in pe.find(struct.pack("<Q", sva)):
            fields, cnt = struct.unpack_from("<QI", pe.read(cva + 0x18, 12))
            if not (0 < cnt < 400) or pe.off(fields) is None or rec(pe, fields)[0] is None:
                continue
            print(f"== {cname}: class info {cva:#x}, {cnt} fields at {fields:#x}")
            for i in range(cnt):
                n, raw, w = rec(pe, fields + i * REC)
                ints = struct.unpack_from("<20I", raw, 8)
                print(f"  {n!s:32s} " + " ".join(f"{x:x}" for x in ints[:13]))


if __name__ == "__main__":
    pe = PE(sys.argv[1])
    if sys.argv[2] == "--class":
        for nm in sys.argv[3:]:
            dump_class(pe, nm)
    else:
        for nm in sys.argv[2:]:
            dump(pe, nm)

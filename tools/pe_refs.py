#!/usr/bin/env python3
"""Find code that references a data address via RIP-relative disp32, without Ghidra.

For every byte position i in .text, a disp32 at i references
    target = VA(i) + 4 + imm_size + disp32
where imm_size is the size of any immediate after the displacement (0, 1 or 4).
That overcounts slightly (any 4 bytes can look like a displacement), so treat
hits as candidates and confirm with objdump or a decompile.

Also locates constants in the non-code sections, e.g. `f=999.0`, `d=...`, `q=0x...`.

Usage (needs numpy, e.g. `uv run --no-project --with numpy python tools/pe_refs.py ...`):
    pe_refs.py NMS.exe f=999.0              # where the constant lives in .rdata/.data
    pe_refs.py NMS.exe 0x144bf62f8          # code positions referencing that VA
    pe_refs.py NMS.exe 0x144bf62f8 --func   # ... grouped by containing .pdata function
"""
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pe_reader import PE  # noqa: E402


def text_section(pe):
    return next(s for s in pe.secs if s[0] == ".text")


def rip_refs(pe, target, imm_sizes=(0, 1, 4)):
    name, va, vsz, raw, rsz = text_section(pe)
    seg = np.frombuffer(pe.m[raw:raw + rsz], dtype=np.uint8)
    hits = set()
    for align in range(4):
        n = (len(seg) - align) // 4
        disp = seg[align:align + 4 * n].view("<i4").astype(np.int64)
        pos = align + 4 * np.arange(n, dtype=np.int64)
        for imm in imm_sizes:
            want = target - (pe.base + va + pos + 4 + imm)
            for k in np.nonzero(disp == want)[0]:
                hits.add(pe.base + va + int(pos[k]))
    return sorted(hits)


def function_table(pe):
    """(begin_va, end_va) pairs from .pdata RUNTIME_FUNCTION entries."""
    name, va, vsz, raw, rsz = next(s for s in pe.secs if s[0] == ".pdata")
    arr = np.frombuffer(pe.m[raw:raw + (vsz // 12) * 12], dtype="<u4").reshape(-1, 3)
    arr = arr[arr[:, 0] != 0]
    return (arr[:, 0].astype(np.int64) + pe.base, arr[:, 1].astype(np.int64) + pe.base)


def containing_function(funcs, addr):
    begins, ends = funcs
    i = int(np.searchsorted(begins, addr, side="right")) - 1
    if i >= 0 and begins[i] <= addr < ends[i]:
        return int(begins[i])
    return None


def find_constant(pe, spec):
    kind, val = spec.split("=", 1)
    fmt = {"f": "<f", "d": "<d", "q": "<Q", "i": "<I"}[kind]
    packed = struct.pack(fmt, float(val) if kind in "fd" else int(val, 0))
    text = text_section(pe)
    out = []
    for a in pe.find(packed):
        if a is not None and not (pe.base + text[1] <= a < pe.base + text[1] + text[2]):
            out.append(a)
    return out


def main():
    pe = PE(sys.argv[1])
    group = "--func" in sys.argv
    funcs = function_table(pe) if group else None
    for spec in [a for a in sys.argv[2:] if a != "--func"]:
        if "=" in spec:
            print(spec, "at", [hex(a) for a in find_constant(pe, spec)][:16])
            continue
        refs = rip_refs(pe, int(spec, 16))
        if not group:
            print(spec, "refs", [hex(r) for r in refs][:40])
            continue
        by = {}
        for r in refs:
            by.setdefault(containing_function(funcs, r), []).append(r)
        print(spec, "refs by function:")
        for f, rs in sorted(by.items(), key=lambda kv: kv[0] or 0):
            print("  ", hex(f) if f else "(no .pdata)", [hex(r) for r in rs][:8])


if __name__ == "__main__":
    main()

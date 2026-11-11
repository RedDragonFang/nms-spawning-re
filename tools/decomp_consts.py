#!/usr/bin/env python3
"""Compare the ordered non-offset constants of two decompiles (build-to-build check).

Struct offsets (`+ 0x..` inside pointer arithmetic, `param_N + k`) and
FUN_/DAT_ addresses are dropped; what remains is the arithmetic skeleton:
RNG multipliers, range sizes, comparison bounds, shifts.
usage: decomp_consts.py old.c new.c
"""
import difflib
import re
import sys


def consts(text):
    out = []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("//"):
            continue
        s = re.sub(r"\b_?(FUN|DAT|LAB|PTR|UNK)_[0-9a-fA-F]+", "", s)
        s = re.sub(r"(param_\d+|local_\w+|\w+Var\d+)\s*\+\s*(0x[0-9a-f]+|\d+)", r"\1", s)
        s = re.sub(r"\+\s*(0x[0-9a-f]+|\d+)\)", ")", s)
        s = re.sub(r"\[[^\]]*\]", "", s)
        out += re.findall(r"-?0x[0-9a-fA-F]+|\b\d+\.\d+\b|\b\d+\b", s)
    return out


a, b = (consts(open(p).read()) for p in sys.argv[1:3])
sm = difflib.SequenceMatcher(None, a, b)
print(f"consts old={len(a)} new={len(b)} similarity={sm.ratio():.4f}")
for op, i1, i2, j1, j2 in sm.get_opcodes():
    if op != "equal":
        print(op, a[i1:i2][:12], "->", b[j1:j2][:12])

#!/usr/bin/env python3
"""Diff two Ghidra decompiles after normalizing addresses.

FUN_/DAT_/LAB_/PTR_/UNK_ addresses (and their _ variants) become placeholders,
header comments and blank lines are dropped, and whitespace is collapsed, so the
remaining diff shows logic changes between game builds.

usage: decomp_diff.py old.c new.c
"""
import difflib
import re
import sys


TEMP = re.compile(r"\b(?:[a-z]{1,3}Var\d+|[a-z]*[Ss]tack_[0-9a-f]+|local_[0-9a-f]+(?:_[0-9a-f]+)?|in_stack_[0-9a-f]+|auStack_[0-9a-f]+|acStack_[0-9a-f]+)\b")
DECL = re.compile(r"^(?:undefined\d?|u?(?:int|short|char|long|longlong)|ulonglong|ushort|uint|float|double|bool|byte)\s*\**\s*[A-Za-z_]\w*(?:\s*\[\w+\])?;$")


def norm(text, rename=True):
    out = []
    names = {}

    def sub(m):
        return names.setdefault(m.group(0), f"t{len(names)}")

    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("//") or s.startswith("/*"):
            continue
        s = re.sub(r"\b_?(FUN|DAT|LAB|PTR|UNK|SUB|thunk_FUN)_[0-9a-fA-F]{6,}\b", r"\1_X", s)
        s = re.sub(r"\s+", " ", s)
        if DECL.match(s):
            continue
        if rename:
            s = TEMP.sub(sub, s)
        out.append(s)
    return out


def main():
    a, b = (norm(open(p).read()) for p in sys.argv[1:3])
    ratio = difflib.SequenceMatcher(None, a, b).ratio()
    diff = list(difflib.unified_diff(a, b, "old", "new", n=1, lineterm=""))
    print(f"lines old={len(a)} new={len(b)} similarity={ratio:.4f} diff_lines={len(diff)}")
    print("\n".join(diff[:200]))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""List callers (xrefs-to) of given function addresses in the NMS_Analysis project.

Read-only. For each hex address, prints the containing function and every
function that calls into it, so the seed/descriptor call graph can be walked
upward without re-importing the binary.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("GHIDRA_INSTALL_DIR", str(ROOT / "tools" / "ghidra"))

import pyghidra
pyghidra.start(verbose=False)

from pyghidra import open_project, program_context

PROJECT_DIR = ROOT / "data" / "ghidra_exports" / "ghidra_project"
ADDRESSES = sys.argv[1:] or ["142b1d130"]


with open_project(str(PROJECT_DIR), "NMS_Analysis") as project:
    with program_context(project, "/NMS.exe") as program:
        fm = program.getFunctionManager()
        ref_mgr = program.getReferenceManager()
        space = program.getAddressFactory().getDefaultAddressSpace()
        for text in ADDRESSES:
            addr = space.getAddress(int(text, 16))
            func = fm.getFunctionContaining(addr)
            entry = func.getEntryPoint() if func else addr
            name = func.getName() if func else "?"
            print("== %s @ %s : callers ==" % (name, entry))
            callers = set()
            refs = ref_mgr.getReferencesTo(entry)
            for ref in refs:
                from_addr = ref.getFromAddress()
                cf = fm.getFunctionContaining(from_addr)
                if cf is not None:
                    callers.add((cf.getName(), str(cf.getEntryPoint()), str(from_addr)))
            if not callers:
                print("   (no callers found in analysis)")
            for cn, ce, fa in sorted(callers, key=lambda x: x[1]):
                print("   %s @ %s  (call site %s)" % (cn, ce, fa))

#!/usr/bin/env python3
"""Find functions that WRITE a given struct-field displacement (read-only).

Scans the disassembly for store instructions whose memory operand uses the
scalar displacement(s) given on the command line, and reports the containing
functions. Optionally requires a corroborating displacement in the SAME function
so we pin the right struct (e.g. the neighbouring voxel-generator fields).

Usage: find_field_writers.py <hexdisp> [<corroborating_hexdisp> ...]
Default: 0xab0 with corroborators 0xab8/0xac0 (the cGcRegionTerrain voxel-gen
seed / valid-flag / noise-layer block).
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

args = sys.argv[1:]
target = int(args[0], 16) if args else 0xAB0
corroborators = {int(a, 16) for a in args[1:]} or {0xAB8, 0xAC0}

STORE_MNEMONICS = ("MOV", "MOVD", "MOVQ", "MOVSD", "MOVSS", "MOVUPS", "MOVAPS",
                   "MOVDQU", "MOVDQA", "AND", "OR", "XOR")


def operand_scalars(instr):
    """Yield integer scalars that appear in the instruction's operands."""
    for i in range(instr.getNumOperands()):
        for obj in instr.getOpObjects(i):
            try:
                yield int(obj.getValue())
            except Exception:
                pass


def writes_to_memdisp(instr, disp):
    """True if operand 0 is a memory dest using `disp` (i.e. a store)."""
    # operand 0 is the destination for x86 store forms
    if instr.getNumOperands() < 2:
        return False
    # destination must be dynamic (memory), source not the same
    from ghidra.program.model.lang import OperandType
    optype = instr.getOperandType(0)
    if not OperandType.isDynamic(optype) and not OperandType.isAddress(optype):
        return False
    for obj in instr.getOpObjects(0):
        try:
            if int(obj.getValue()) == disp:
                return True
        except Exception:
            pass
    return False


with open_project(str(PROJECT_DIR), "NMS_Analysis") as project:
    with program_context(project, "/NMS.exe") as program:
        fm = program.getFunctionManager()
        listing = program.getListing()
        # Pass 1: collect, per function, which target/corroborator disps appear.
        hits = {}  # entry -> {"name":, "writes":set(addr), "corr":set(disp)}
        instr = listing.getInstructions(True)
        count = 0
        for ins in instr:
            count += 1
            scalars = set(operand_scalars(ins))
            if target not in scalars and not (scalars & corroborators):
                continue
            f = fm.getFunctionContaining(ins.getAddress())
            if f is None:
                continue
            ent = f.getEntryPoint()
            rec = hits.setdefault(str(ent), {"name": f.getName(), "writes": set(),
                                             "corr": set()})
            if target in scalars and ins.getMnemonicString() in STORE_MNEMONICS \
                    and writes_to_memdisp(ins, target):
                rec["writes"].add(str(ins.getAddress()))
            rec["corr"] |= (scalars & corroborators)

        print("scanned %d instructions; target=0x%x corroborators=%s"
              % (count, target, sorted(hex(c) for c in corroborators)))
        print("== functions that STORE to +0x%x AND touch a corroborator ==" % target)
        for ent, rec in sorted(hits.items()):
            if rec["writes"] and rec["corr"]:
                print("%s @ %s  writes=%s corr=%s"
                      % (rec["name"], ent, sorted(rec["writes"]),
                         sorted(hex(c) for c in rec["corr"])))

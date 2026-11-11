#!/usr/bin/env python3
"""Decompile selected NMS functions from the existing analyzed project."""
import os
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("GHIDRA_INSTALL_DIR", str(ROOT / "tools" / "ghidra"))

import pyghidra
pyghidra.start(verbose=False)

from ghidra.app.decompiler import DecompInterface
from pyghidra import open_project, program_context, task_monitor


PROJECT_DIR = ROOT / "data" / "ghidra_exports" / "ghidra_project"
OUTPUT_DIR = ROOT / "data" / "ghidra_exports" / "pseudocode"
ADDRESSES = sys.argv[1:] or ["1415d99a0"]


with open_project(str(PROJECT_DIR), "NMS_Analysis") as project:
    with program_context(project, "/NMS.exe") as program:
        interface = DecompInterface()
        interface.openProgram(program)
        monitor = task_monitor()
        for text in ADDRESSES:
            address = program.getAddressFactory().getDefaultAddressSpace().getAddress(
                int(text, 16)
            )
            function = program.getFunctionManager().getFunctionContaining(address)
            if function is None:
                print("no function at %s" % text, file=sys.stderr)
                continue
            result = interface.decompileFunction(function, 120, monitor)
            if not result.decompileCompleted():
                print("decompile failed at %s" % text, file=sys.stderr)
                continue
            output = OUTPUT_DIR / (
                "%s__%s.c" % (function.getName(), function.getEntryPoint())
            )
            output.write_text(
                "// %s @ %s\n%s\n"
                % (
                    function.getName(),
                    function.getEntryPoint(),
                    result.getDecompiledFunction().getC(),
                ),
                encoding="utf-8",
            )
            print(output)

#!/usr/bin/env python3
"""Targeted extractor for procedural spaceship descriptor trees (NMS 5.97).

Pulls the eight top-level `*_proc.descriptor.mbin` TkModelDescriptorList files
(and, with --all, every spacecraft part descriptor) from NMSARC.Precache.pak
into data/ship_descriptors/raw/. Does not decompress unrelated paks.

Decoding is a separate step (tools/mbinx or MBINCompiler); this script only
isolates the raw bytes so they can be inspected/decoded reproducibly.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from hgpak import HGPAK

import os  # noqa: E402
GAME_DIR = Path(os.environ.get(
    "NMS_GAME_DIR",
    Path.home() / ".local/share/Steam/steamapps/common/No Man's Sky",
))
PCBANKS = GAME_DIR / "GAMEDATA" / "PCBANKS"
PRECACHE = PCBANKS / "NMSARC.Precache.pak"
PROJECT_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_DIR / "data" / "ship_descriptors" / "raw"

# The eight procedural ship families and their top-level descriptor lists.
PROC_FAMILIES = {
    "dropship":     "models/common/spacecraft/dropships/dropship_proc.descriptor.mbin",
    "fighter":      "models/common/spacecraft/fighters/fighter_proc.descriptor.mbin",
    "scientific":   "models/common/spacecraft/scientific/scientific_proc.descriptor.mbin",
    "shuttle":      "models/common/spacecraft/shuttle/shuttle_proc.descriptor.mbin",
    "sclass":       "models/common/spacecraft/s-class/s-class_proc.descriptor.mbin",
    "bioship":      "models/common/spacecraft/s-class/bioparts/bioship_proc.descriptor.mbin",
    "sailship":     "models/common/spacecraft/sailship/sailship_proc.descriptor.mbin",
    "sentinelship": "models/common/spacecraft/sentinelship/sentinelship_proc.descriptor.mbin",
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true",
                    help="also extract every spacecraft part descriptor, not just proc roots")
    args = ap.parse_args()

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    h = HGPAK(PRECACHE)
    names = h.manifest_names()
    by_lower = {n.lower(): n for n in names}

    wanted = dict(PROC_FAMILIES)
    if args.all:
        for n in names:
            nl = n.lower()
            if "spacecraft" in nl and nl.endswith(".descriptor.mbin"):
                wanted[n] = n  # key by full path for parts

    manifest = {"nms_version": "5.97", "pak": PRECACHE.name, "files": {}}
    for key, path in wanted.items():
        real = by_lower.get(path.lower())
        if not real:
            print(f"  MISSING in manifest: {path}")
            continue
        data = h.read(real)
        out = RAW_DIR / real.replace("/", "__")
        out.write_bytes(data)
        manifest["files"][key] = {"path": real, "raw": out.name, "bytes": len(data)}
        print(f"  {key:14s} {len(data):>8,} B  {real}")

    (RAW_DIR.parent / "extraction_manifest.json").write_text(
        json.dumps(manifest, indent=2))
    print(f"\n{len(manifest['files'])} descriptor file(s) -> {RAW_DIR}")


if __name__ == "__main__":
    main()

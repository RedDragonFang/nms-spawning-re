#!/usr/bin/env python3
"""Targeted extractor for procedural spaceship scene MBINs (NMS 5.97)."""
from __future__ import annotations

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
SCENES = PCBANKS / "NMSARC.EntitySceneMBIN.pak"
PROJECT_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_DIR / "data" / "ship_descriptors" / "raw_scene"

PROC_SCENES = {
    "dropship": "models/common/spacecraft/dropships/dropship_proc.scene.mbin",
    "fighter": "models/common/spacecraft/fighters/fighter_proc.scene.mbin",
    "scientific": "models/common/spacecraft/scientific/scientific_proc.scene.mbin",
    "shuttle": "models/common/spacecraft/shuttle/shuttle_proc.scene.mbin",
    "sclass": "models/common/spacecraft/s-class/s-class_proc.scene.mbin",
    "bioship": "models/common/spacecraft/s-class/bioparts/bioship_proc.scene.mbin",
    "sailship": "models/common/spacecraft/sailship/sailship_proc.scene.mbin",
    "sentinelship": "models/common/spacecraft/sentinelship/sentinelship_proc.scene.mbin",
}

MODULE_DIRS = (
    "/cockpit/",
    "/canopy/",
    "/wings/",
    "/subwings/",
    "/thrusters/",
    "/engines/",
    "/container/",
    "/cargo/",
)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--modules", action="store_true",
                    help="also extract spacecraft module scenes referenced by visible ship parts")
    args = ap.parse_args()

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    pak = HGPAK(SCENES)
    names = pak.manifest_names()
    by_lower = {n.lower(): n for n in names}
    wanted = dict(PROC_SCENES)
    if args.modules:
        for name in names:
            nl = name.lower()
            if not (nl.startswith("models/common/spacecraft/")
                    and nl.endswith(".scene.mbin")):
                continue
            if any(part in nl for part in MODULE_DIRS):
                wanted[name] = name
    manifest = {"nms_version": "5.97", "pak": SCENES.name, "files": {}}
    for key, path in wanted.items():
        real = by_lower.get(path.lower())
        if real is None:
            print(f"  MISSING in manifest: {path}")
            continue
        data = pak.read(real)
        out = RAW_DIR / real.replace("/", "__")
        out.write_bytes(data)
        manifest["files"][key] = {"path": real, "raw": out.name, "bytes": len(data)}
        print(f"  {key:14s} {len(data):>8,} B  {real}")
    (RAW_DIR.parent / "scene_extraction_manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n")
    print(f"\n{len(manifest['files'])} scene file(s) -> {RAW_DIR}")


if __name__ == "__main__":
    main()

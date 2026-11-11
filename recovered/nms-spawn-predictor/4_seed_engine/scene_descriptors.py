#!/usr/bin/env python3
"""Mine scene-node descriptor candidates from NMS 5.97 spacecraft scenes.

The visible ship module selections captured at runtime (`_COCKPIT_A`,
`_WINGS_B`, `_CONTAINER_C`, etc.) are not present in the baked
`*_proc.descriptor.mbin` files. They are derived from `*.SCENE.MBIN` node
content. This parser is intentionally conservative: it extracts path-derived
module candidates from the scene layer, but it does not yet claim the final
seed-walk/root ordering used by the engine.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path


PATH_RE = re.compile(rb"MODELS\\COMMON\\SPACECRAFT\\[A-Z0-9_\\.-]+")

# Directory names that correspond to live scene-module descriptor groups.
MODULE_DIRS = {
    "COCKPIT": "_COCKPIT_",
    "COCKPITACCESSORIES": "_CACC_",
    "CANOPY": "_CANOPY_",
    "ACCESSORIES": None,
    "CACC": "_CACC_",
    "WINGS": "_WINGS_",
    "SUBWINGS": "_SUBWINGS_",
    "SUBWING_A": "_SUBWINGS_",
    "SUBWING_B": "_SUBWINGS_",
    "SUBWING_C": "_SUBWINGS_",
    "THRUSTERS": "_THRUSTERS_",
    "ENGINES": "_ENGINES_",
    "CONTAINER": "_CONTAINER_",
    "CARGO": "_CARGO_",
    "CARGOSMALL": "_CARGOSMALL_",
}


@dataclass
class SceneModule:
    group: str
    module: str
    paths: set[str] = field(default_factory=set)
    offsets: list[int] = field(default_factory=list)

    @property
    def descriptor_id(self) -> str:
        return f"{self.group}{self.module}"

    def to_dict(self) -> dict:
        return {
            "id": self.descriptor_id,
            "group": self.group,
            "module": self.module,
            "offsets": [f"0x{x:x}" for x in self.offsets[:12]],
            "paths": sorted(self.paths),
        }


def _clean_module_name(part: str, group_dir: str) -> str | None:
    """Return suffix for a path component inside a descriptor-bearing directory."""
    name = part.upper()
    if not name or name in {"ENTITIES"}:
        return None
    stem = name.split(".", 1)[0]
    stem = stem.removesuffix("_LEFT").removesuffix("_RIGHT")
    stem = stem.removesuffix("LEFT").removesuffix("RIGHT")
    stem = stem.removesuffix("_L").removesuffix("_R")
    # Prefer exact directory-prefix forms: COCKPITA -> A, WINGS_B -> B.
    prefixes = [group_dir + "_", group_dir]
    if group_dir.startswith("SUBWING_"):
        prefixes.extend(["SUBWINGS_", "SUBWINGS", "SUBWING"])
    if group_dir == "COCKPITACCESSORIES":
        prefixes.extend(["COCKPITACC_", "COCKPITACC", "COCKPITACCESSORIES_"])
    for prefix in prefixes:
        if stem.startswith(prefix):
            suffix = stem[len(prefix):]
            if suffix:
                suffix = suffix.removesuffix("_INTERIOR")
                return suffix
    # Some components under e.g. CARGO/ use names like CARGOSMALL_C.
    for known in MODULE_DIRS:
        if stem.startswith(known + "_") or stem.startswith(known):
            return None
    return None


def _add_module(found: dict[tuple[str, str], SceneModule], group: str,
                module: str, source: str, offset: int | None = None) -> None:
    key = (group, module)
    item = found.setdefault(key, SceneModule(group=group, module=module))
    item.paths.add(source)
    if offset is not None:
        item.offsets.append(offset)


def _extract_from_path(path: str, found: dict[tuple[str, str], SceneModule]) -> None:
    parts = [p.upper() for p in re.split(r"[\\/]+", path)]
    for idx, part in enumerate(parts):
        if idx + 1 < len(parts) and MODULE_DIRS.get(parts[idx + 1]) is not None:
            continue
        group = MODULE_DIRS.get(part)
        if group is None:
            continue
        for cand in parts[idx + 1: idx + 4]:
            module = _clean_module_name(cand, part)
            if module is not None:
                _add_module(found, group, module, path)
                break


def _add_live_style_aliases(found: dict[tuple[str, str], SceneModule]) -> None:
    """Add normalized aliases observed in runtime selected-id vectors.

    These are not literal scene strings. They bridge asset-family names
    (`CARGOALOW`, `THRUSTERSA`) to the shorter selected IDs captured live
    (`_CARGO_A`, `_THRUSTERS_A1`). Sources are marked with `alias:` so validation
    tooling can distinguish mined strings from inferred candidates.
    """
    current = list(found.values())
    for item in current:
        g, m = item.group, item.module
        if g == "_CARGO_" and len(m) > 1 and m[0].isalpha() and m[1:] != "":
            _add_module(found, g, m[0], f"alias:{item.descriptor_id}")
        if g == "_CONTAINER_" and m == "C":
            _add_module(found, "_CARGO_", "CONTC", f"alias:{item.descriptor_id}")
            _add_module(found, "_CARGOSMALL_", "C", f"alias:{item.descriptor_id}")
        if g == "_CONTAINER_" and m.startswith("SMALL") and m[-1:].isalpha():
            _add_module(found, "_CARGOSMALL_", m[-1], f"alias:{item.descriptor_id}")
        if g == "_THRUSTERS_" and m == "A":
            _add_module(found, g, "A1", f"alias:{item.descriptor_id}")
        if g == "_SUBWINGS_" and m == "B":
            _add_module(found, g, "B3", f"alias:{item.descriptor_id}")
        if g == "_SUBWINGS_" and m == "NONE":
            _add_module(found, g, "NULL27", f"alias:{item.descriptor_id}")
    for group in ("_CACC_", "_SUBWINGS_"):
        if any(item.group == group for item in found.values()):
            _add_module(found, group, "NONE", "alias:null-option")


def extract_scene_modules(data: bytes, source_path: str | None = None) -> list[SceneModule]:
    found: dict[tuple[str, str], SceneModule] = {}
    if source_path:
        _extract_from_path(source_path, found)
    for match in PATH_RE.finditer(data):
        raw = match.group().decode("latin1", "replace")
        parts = raw.split("\\")
        for idx, part in enumerate(parts):
            group = MODULE_DIRS.get(part.upper())
            if group is None:
                continue
            # Look at the next few path components; geometry/material paths often
            # repeat the module name in both a directory and filename stem.
            for cand in parts[idx + 1: idx + 4]:
                module = _clean_module_name(cand, part.upper())
                if module is None:
                    continue
                _add_module(found, group, module, raw, match.start())
                break
    _add_live_style_aliases(found)
    return sorted(found.values(), key=lambda m: (m.group, m.module))


def extract_many(paths: list[Path]) -> dict:
    out = {"format": "nms_5_97_scene_module_candidates", "files": {}}
    for path in paths:
        source = path.name.replace("__", "/")
        modules = extract_scene_modules(path.read_bytes(), source)
        grouped = defaultdict(list)
        for mod in modules:
            grouped[mod.group].append(mod.to_dict())
        out["files"][path.name] = {
            "bytes": path.stat().st_size,
            "groups": {k: v for k, v in sorted(grouped.items())},
        }
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("scene", nargs="+", type=Path)
    ap.add_argument("--json", type=Path)
    args = ap.parse_args()
    result = extract_many(args.scene)
    text = json.dumps(result, indent=2)
    if args.json:
        args.json.write_text(text + "\n")
    else:
        print(text)


if __name__ == "__main__":
    main()

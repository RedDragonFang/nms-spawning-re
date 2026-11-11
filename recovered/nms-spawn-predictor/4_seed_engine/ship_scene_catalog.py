#!/usr/bin/env python3
"""Build a visible ship scene-module descriptor catalog.

Top-level visible module IDs such as `_WINGS_B` are not literal strings in the
descriptor MBIN bodies. They are synthesized from scene/descriptor paths like
`.../wings/wings_b/wingsb.descriptor.mbin`. The descriptor body then contributes
secondary groups such as `_ACC_`.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import descriptors
from scene_descriptors import (
    MODULE_DIRS,
    SceneModule,
    _add_live_style_aliases,
    _clean_module_name,
)


def _path_from_raw_name(path: Path) -> str:
    return path.name.replace("__", "/")


def module_from_descriptor_path(path: str) -> tuple[str, str] | None:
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
                return group, module
    return None


def _option_dict(opt: descriptors.Option) -> dict:
    out = {"id": opt.id, "rarity": opt.rarity, "weight": opt.weight}
    if opt.children:
        out["children"] = [_group_dict(g) for g in opt.children]
    if opt.refs:
        out["refs"] = opt.refs
    return out


def _group_dict(group: descriptors.Group) -> dict:
    return {"type": group.type, "options": [_option_dict(o) for o in group.options]}


def _register_alias_source(
    alias_items: dict[tuple[str, str], SceneModule],
    group: str,
    module: str,
    source: str,
) -> None:
    item = alias_items.setdefault((group, module), SceneModule(group=group, module=module))
    item.paths.add(source)


def build_catalog(raw_dir: Path, scene_dir: Path | None = None) -> dict:
    files = {}
    by_group: dict[str, set[str]] = {}
    # Use the same alias machinery as the scene miner so runtime-style compact
    # IDs are visible, but keep them as aliases rather than primary files.
    alias_items = {}
    for path in sorted(raw_dir.glob("*.descriptor.mbin")):
        source = _path_from_raw_name(path)
        mod = module_from_descriptor_path(source)
        if mod is None:
            continue
        group, module = mod
        module_id = f"{group}{module}"
        forest = descriptors.parse_file(path)
        files[source] = {
            "id": module_id,
            "group": group,
            "module": module,
            "source_kind": "descriptor",
            "bytes": path.stat().st_size,
            "descriptor_groups": [_group_dict(g) for g in forest],
        }
        by_group.setdefault(group, set()).add(module_id)
        _register_alias_source(alias_items, group, module, source)
    if scene_dir is not None:
        for path in sorted(scene_dir.glob("*.mbin")):
            source = _path_from_raw_name(path)
            mod = module_from_descriptor_path(source)
            if mod is None:
                continue
            group, module = mod
            module_id = f"{group}{module}"
            if module_id in by_group.get(group, set()):
                _register_alias_source(alias_items, group, module, source)
                continue
            files[source] = {
                "id": module_id,
                "group": group,
                "module": module,
                "source_kind": "scene",
                "bytes": path.stat().st_size,
                "descriptor_groups": [],
            }
            by_group.setdefault(group, set()).add(module_id)
            _register_alias_source(alias_items, group, module, source)
    _add_live_style_aliases(alias_items)
    aliases = {}
    for (group, module), item in alias_items.items():
        module_id = f"{group}{module}"
        if module_id in by_group.get(group, set()):
            continue
        aliases[module_id] = {
            "id": module_id,
            "group": group,
            "module": module,
            "sources": sorted(item.paths),
        }
        by_group.setdefault(group, set()).add(module_id)
    return {
        "format": "nms_5_97_ship_scene_descriptor_catalog",
        "files": files,
        "aliases": aliases,
        "groups": {k: sorted(v) for k, v in sorted(by_group.items())},
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", type=Path, default=Path("data/ship_descriptors/raw"))
    ap.add_argument("--scene-dir", type=Path, default=Path("data/ship_descriptors/raw_scene"))
    ap.add_argument("--json", type=Path)
    args = ap.parse_args()
    result = build_catalog(args.raw_dir, args.scene_dir)
    text = json.dumps(result, indent=2)
    if args.json:
        args.json.write_text(text + "\n")
    else:
        print(text)


if __name__ == "__main__":
    main()

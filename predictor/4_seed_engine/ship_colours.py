#!/usr/bin/env python3
"""Ship seed -> parts -> materials -> procedural texture options and colours.

Chain (build 26540391):
  1. parts      descriptors.select(<model>_proc.descriptor.mbin, seed)       (live-checked)
  2. materials  instantiate <model>_proc.scene.mbin: REFERENCE nodes load their
                SCENEGRAPH; a node whose name starts with '_' is kept only if the
                walk selected it (case-insensitive); MESH MATERIAL attributes are
                collected once each, in depth-first order.               (HYPOTHESIS)
  3. lists      per material, sampler gDiffuseMap (and gDiffuse2Map for sampler 1):
                path with up to 4 extensions stripped + ".TEXTURE.MBIN"
                (FUN_14063eaf0); materials without such a list are skipped.
  4. options    procedural_textures.choose_options(lists, seed, palette set)  (port)

Step 2 stands in for the model resource's material list (virtual call at
vtable+0xd8 in FUN_14063d400), which is not decompiled; its order fixes the
RNG order, so everything after step 1 is unverified.
"""
from __future__ import annotations

from dataclasses import dataclass

import descriptors
import game_files
import procedural_textures as pt
import scene_mbin as sm

SAMPLERS = ("gDiffuseMap", "gDiffuse2Map")


def texture_list_path(dds: str) -> str:
    path = dds.replace("\\", "/")
    folder, name = path.rsplit("/", 1) if "/" in path else ("", path)
    for _ in range(4):
        if "." in name:
            name = name.rsplit(".", 1)[0]
    return f"{folder}/{name}.TEXTURE.MBIN" if folder else f"{name}.TEXTURE.MBIN"


def _scene(path: str) -> sm.SceneNode | None:
    data = game_files.read(path)
    return sm.parse_scene(data) if data else None


def model_materials(scene_path: str, selected: set[str]) -> list[str]:
    """Hypothesis for the model resource's material list (see module doc)."""
    out: list[str] = []
    seen: set[str] = set()

    def walk(node: sm.SceneNode):
        if node.name.startswith("_") and node.name.upper() not in selected:
            return
        if node.type == "REFERENCE":
            ref = _scene(node.attributes.get("SCENEGRAPH", ""))
            if ref is not None:
                walk(ref)
            return
        mat = node.attributes.get("MATERIAL") if node.type == "MESH" else None
        if mat and game_files.norm(mat) not in seen:
            seen.add(game_files.norm(mat))
            out.append(mat)
        for child in node.children:
            walk(child)

    root = _scene(scene_path)
    if root is not None:
        walk(root)
    return out


@dataclass
class ShipColours:
    parts: list[str]
    materials: list[str]
    lists: list[list[str]]               # per sampler, texture-list paths in cache order
    options: list[list[pt.ChosenOption]]  # per sampler


def ship_colours(descriptor_path: str, seed: int, palette_set, name_filter: bytes = pt.EMPTY32,
                 library: descriptors.DescriptorLibrary | None = None) -> ShipColours:
    raw = game_files.read(descriptor_path)
    if raw is None:
        raise FileNotFoundError(descriptor_path)
    parts = descriptors.select(descriptors.DescriptorParser(raw).parse_root(), seed,
                               library or descriptors.DescriptorLibrary())
    scene_path = descriptor_path.upper().replace(".DESCRIPTOR.MBIN", ".SCENE.MBIN")
    mats = model_materials(scene_path, set(parts))
    per_sampler_paths: list[list[str]] = [[] for _ in SAMPLERS]
    per_sampler_lists: list[list[pt.TextureList]] = [[] for _ in SAMPLERS]
    for mat in mats:
        data = game_files.read(mat)
        if data is None:
            continue
        material = sm.parse_material(data)
        for k, sampler in enumerate(SAMPLERS):
            dds = material.samplers.get(sampler)
            if not dds:
                continue
            lp = texture_list_path(dds)
            lb = game_files.read(lp)
            if lb is not None:
                per_sampler_paths[k].append(lp)
                per_sampler_lists[k].append(pt.parse_texture_list(lb, lp))
    options = [pt.choose_options(lists, seed, palette_set, name_filter) if lists else []
               for lists in per_sampler_lists]
    return ShipColours(parts, mats, per_sampler_paths, options)

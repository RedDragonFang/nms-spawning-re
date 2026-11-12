#!/usr/bin/env python3
"""Minimal readers for TkSceneNodeData (*.scene.mbin) and TkMaterialData (*.material.mbin).

Layouts are from the game's reflection tables, build 26540391:
  TkSceneNodeData (0x80)   Attributes list(0x20) @0, Children list(0x80) @0x10,
                           InstanceTransforms @0x20, Name str @0x30, Type s16 @0x40,
                           Transform @0x50, NameHash u32 @0x74
  attribute (0x20)         Name s16 @0, Value str @0x10
  TkMaterialData           Name str @0x40, Samplers list(0x50) @0x50
  TkMaterialSampler (0x50) Map str @0x20, Name str @0x30
Lists and strings are baked: {i64 offset relative to the field, i32 count/len}.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass, field
from pathlib import Path

MBIN_HEADER = 0x20


def _str(b: bytes, at: int) -> str:
    rel, n = struct.unpack_from("<qi", b, at)
    if n <= 0:
        return ""
    return b[at + rel:at + rel + n].split(b"\0", 1)[0].decode("latin1")


def _fixed(b: bytes, at: int, n: int = 16) -> str:
    return b[at:at + n].split(b"\0", 1)[0].decode("latin1")


def _list(b: bytes, at: int):
    rel, n = struct.unpack_from("<qi", b, at)
    return at + rel, n


@dataclass
class SceneNode:
    name: str
    type: str
    attributes: dict[str, str]
    children: list["SceneNode"] = field(default_factory=list)

    def walk(self):
        yield self
        for c in self.children:
            yield from c.walk()


def _node(b: bytes, o: int) -> SceneNode:
    ao, an = _list(b, o)
    attrs = {}
    for i in range(an):
        a = ao + i * 0x20
        attrs.setdefault(_fixed(b, a), _str(b, a + 0x10))
    co, cn = _list(b, o + 0x10)
    node = SceneNode(_str(b, o + 0x30), _fixed(b, o + 0x40), attrs)
    node.children = [_node(b, co + i * 0x80) for i in range(cn)]
    return node


def parse_scene(data: bytes) -> SceneNode:
    return _node(data, MBIN_HEADER)


@dataclass
class Material:
    name: str
    samplers: dict[str, str]   # sampler name (gDiffuseMap, ...) -> texture path


def parse_material(data: bytes) -> Material:
    o = MBIN_HEADER
    so, sn = _list(data, o + 0x50)
    samplers = {}
    for i in range(sn):
        s = so + i * 0x50
        samplers.setdefault(_str(data, s + 0x30), _str(data, s + 0x20))
    return Material(_str(data, o + 0x40), samplers)


def game_path_to_file(root: Path, game_path: str) -> Path:
    """'MODELS\\A\\B.SCENE.MBIN' -> root/'models__a__b.scene.mbin' (extraction naming)."""
    return Path(root) / game_path.replace("\\", "/").lower().replace("/", "__")

#!/usr/bin/env python3
"""Procedural texture option choice (build 26540391) -- UNVERIFIED against live data.

Port of the cGcProceduralTextureManager path an AI ship takes after its part walk
(see okf/findings/ship-colour-palettes-26540391.md):

    FUN_14063d920 / FUN_14063db80  merge the layers of every texture list in the
                                   model's texture cache into option groups
                                   (cGcProceduralTextureDescriptor::
                                   cGcProceduralTextureOptionGroup)
    FUN_14063f2f0                  choose one option per group from the seed and
                                   colour it from the palette set

Inputs that are known: seed (= the part-walk seed, task+0x138), palette set
(palettes.palette_set; the system set for ship classes 2..6, otherwise the set
generated from the ship seed itself), filter (task+0x1a8 = first 32 bytes of the
pool entry). Input that is NOT known yet: the order of texture lists in the
cache, which follows scene/material load order. Group order fixes RNG order, so
results are only as good as that order.

MBIN layouts come from the game's reflection tables (0x144ebbaa0..0x144ebbdc0 and
0x144ec1350..0x144ec1610):
  TkProceduralTextureList  Layers[8] x 0x48 @0, AlwaysEnableUnnamedTextureLayers @0x240
  TkProceduralTextureLayer Group s16 @0, LinkedLayer s16 @0x10, Name s16 @0x20,
                           Textures list(0x60) @0x30, Probability f32 @0x40,
                           SelectToMatchBase u8 @0x44
  TkProceduralTexture      AverageColour f4 @0, Name s32 @0x10, TextureName @0x30,
                           Palette {ColourAlt, Index, Palette} @0x40,
                           Probability f32 @0x4c, TextureGameplayUse i32 @0x50,
                           Multiply u8 @0x54, OverrideAverageColour u8 @0x55
"""
from __future__ import annotations

import struct
from dataclasses import dataclass, field
from pathlib import Path

from prng import cTkPersonalRNG, cTkSeed

MBIN_HEADER = 0x20
NUM_LAYERS = 8
LAYER_SIZE = 0x48
TEXTURE_SIZE = 0x60
INV_2_32 = 2.3283064370807974e-10

# TkPaletteTexture.ColourAlt
PRIMARY, ALT1, ALT2, ALT3, ALT4, UNIQUE, MATCH_GROUND, NONE = range(8)
# TkProceduralTexture.TextureGameplayUse
IGNORE_NAME, MATCH_NAME, DO_NOT_MATCH_NAME = range(3)

EMPTY16 = bytes(16)
BASE16 = b"BASE" + bytes(12)
EMPTY32 = bytes(32)


def f32(x: float) -> float:
    return struct.unpack("<f", struct.pack("<f", x))[0]


def _text(raw: bytes) -> str:
    return raw.split(b"\0", 1)[0].decode("latin1")


@dataclass
class Texture:
    name: bytes                 # 32 raw bytes
    texture_name: str
    colour_alt: int
    index: int
    palette: int
    probability: float
    gameplay_use: int

    @property
    def label(self) -> str:
        return _text(self.name)


@dataclass
class Layer:
    group: bytes                # 16 raw bytes
    name: bytes                 # 16 raw bytes
    probability: float
    select_to_match_base: bool
    textures: list[Texture]

    @property
    def label(self) -> str:
        return _text(self.name)


@dataclass
class TextureList:
    path: str
    layers: list[Layer]


def parse_texture_list(data: bytes, path: str = "") -> TextureList:
    layers = []
    for i in range(NUM_LAYERS):
        lo = MBIN_HEADER + i * LAYER_SIZE
        rel, count = struct.unpack_from("<qi", data, lo + 0x30)
        textures = []
        for j in range(count):
            to = lo + 0x30 + rel + j * TEXTURE_SIZE
            srel, slen = struct.unpack_from("<qi", data, to + 0x30)
            so = to + 0x30 + srel
            alt, idx, pal = struct.unpack_from("<iii", data, to + 0x40)
            prob, use = struct.unpack_from("<fi", data, to + 0x4c)
            textures.append(Texture(data[to + 0x10:to + 0x30],
                                    data[so:so + slen].split(b"\0", 1)[0].decode("latin1"),
                                    alt, idx, pal, prob, use))
        prob, = struct.unpack_from("<f", data, lo + 0x40)
        layers.append(Layer(data[lo:lo + 0x10], data[lo + 0x20:lo + 0x30], prob,
                            bool(data[lo + 0x44]), textures))
    return TextureList(path, layers)


def load_texture_list(path: Path) -> TextureList:
    return parse_texture_list(Path(path).read_bytes(), str(path))


# --- merge (FUN_14063db80) ---------------------------------------------------

@dataclass
class Option:
    name: bytes
    colour_alt: int
    index: int
    palette: int
    count: int
    weight: float


@dataclass
class Group:
    name: bytes
    group: bytes
    count: int
    probability: float
    select_to_match_base: bool
    options: list[Option] = field(default_factory=list)


def _passes(tex: Texture, filt: bytes) -> bool:
    if tex.gameplay_use == MATCH_NAME:
        return filt == tex.name
    if tex.gameplay_use == DO_NOT_MATCH_NAME:
        return filt == EMPTY32
    return True


def merge_layer(groups: list[Group], layer: Layer, filt: bytes = EMPTY32) -> None:
    if not layer.textures:
        return
    for g in groups:
        if g.name == layer.name and g.group == layer.group:
            g.count += 1
            g.probability = f32(g.probability + layer.probability)
            g.select_to_match_base |= layer.select_to_match_base
            for tex in layer.textures:
                for o in g.options:
                    if o.name == tex.name and o.colour_alt == tex.colour_alt and o.palette == tex.palette:
                        o.count += 1
                        o.weight = f32(o.weight + tex.probability)
                        break
                else:
                    if _passes(tex, filt):
                        g.options.append(Option(tex.name, tex.colour_alt, tex.index,
                                                tex.palette, 1, tex.probability))
            return
    g = Group(layer.name, layer.group, 1, layer.probability, layer.select_to_match_base)
    for tex in layer.textures:
        if _passes(tex, filt):
            g.options.append(Option(tex.name, tex.colour_alt, tex.index, tex.palette, 1,
                                    tex.probability))
    if g.options:
        groups.append(g)


def build_groups(lists: list[TextureList], filt: bytes = EMPTY32) -> list[Group]:
    """FUN_14063d920: every cache texture list, layers 0..7, in order."""
    groups: list[Group] = []
    for tl in lists:
        for layer in tl.layers:
            merge_layer(groups, layer, filt)
    return groups


# --- choice (FUN_14063f2f0) --------------------------------------------------

@dataclass
class ChosenOption:
    """TkProceduralTextureChosenOption (0x60)."""
    layer: str
    group: str
    option: str
    colour_alt: int
    index: int
    palette: int
    colour: tuple | None


def _colour(alt: int, palette: int, pset, custom, forced: bool):
    if alt == MATCH_GROUND or forced:
        return custom
    if alt == NONE:
        return (0.0, 0.0, 0.0, 0.0)
    slot = alt if alt < 4 else 3
    return tuple(pset[palette][0][slot])


def _rng(seed) -> cTkPersonalRNG:
    rng = cTkPersonalRNG()
    if isinstance(seed, cTkSeed) and not seed.valid:
        rng.s0, rng.s1 = 1, 0
    else:
        rng.reseed_scrambled(seed)
    return rng


def _is_base(name: bytes) -> bool:
    return name in (BASE16, EMPTY16)


def choose_options(lists: list[TextureList], seed, pset, filt: bytes = EMPTY32,
                   custom_colour=None, forced: bool = False) -> list[ChosenOption]:
    groups = build_groups(lists, filt)
    rng = _rng(seed)
    out: list[tuple] = []   # (raw layer, raw group, raw option, alt, index, palette, colour)

    # Phase 1: one record per group.
    for g in groups:
        g.probability = f32(g.probability / g.count)
        rec = [g.name, g.group, EMPTY32, 0, -1, 4, None]
        if g.probability > 0.0:
            r = rng._shuffle()
            if f32(r * INV_2_32) < g.probability and not g.select_to_match_base:
                total = 0.0
                for o in g.options:
                    o.weight = f32(o.weight / o.count)
                    total = f32(total + o.weight)
                u = f32(f32(rng._shuffle() * INV_2_32) * total)
                cum = 0.0
                for o in g.options:
                    cum = f32(cum + o.weight)
                    if u < cum:
                        rec[2:6] = [o.name, o.colour_alt, -1, o.palette]
                        rec[6] = _colour(o.colour_alt, o.palette, pset, custom_colour, forced)
                        break
        out.append(rec)

    # Phase 2: each list's first BASE/unnamed layer gets a default if not covered.
    for tl in lists:
        for layer in tl.layers:
            if not _is_base(layer.name) or not layer.textures:
                continue
            covered, name_match = False, -1
            for rec in out:
                if rec[0] == layer.name and rec[1] == layer.group:
                    for j, tex in enumerate(layer.textures):
                        if tex.name == rec[2]:
                            name_match = j
                            if tex.palette == rec[5] and tex.colour_alt == rec[3]:
                                covered = True
                                break
                    if covered:
                        break
            if not covered:
                pick = name_match
                if pick < 0 or not _passes(layer.textures[pick], filt):
                    pick = next((j for j, t in enumerate(layer.textures)
                                 if t.gameplay_use not in (MATCH_NAME, DO_NOT_MATCH_NAME)
                                 or _passes(t, filt)), -1)
                if pick >= 0:
                    t = layer.textures[pick]
                    out.append([layer.name, layer.group, t.name, t.colour_alt, -1, t.palette,
                                _colour(t.colour_alt, t.palette, pset, custom_colour, forced)])
            break

    # Phase 3: SelectToMatchBase groups copy the option chosen for their base layer.
    for gi, g in enumerate(groups):
        r = rng._shuffle()
        if not (f32(r * INV_2_32) < g.probability and g.select_to_match_base):
            continue
        rec = out[gi]
        for base in out:
            if _is_base(base[0]) and base[1] == g.group:
                o = next((o for o in g.options if o.name == base[2]), None)
                if o is not None:
                    rec[2], rec[3], rec[5] = base[2], o.colour_alt, o.palette
                    rec[6] = _colour(o.colour_alt, o.palette, pset, custom_colour, forced)
                    break

    return [ChosenOption(_text(l), _text(g), _text(o), a, i, p, c) for l, g, o, a, i, p, c in out]

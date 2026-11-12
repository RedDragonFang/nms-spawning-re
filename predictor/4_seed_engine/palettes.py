#!/usr/bin/env python3
"""Seeded colour-palette sets (build 26540391).

Port of the palette-set generator the game runs once per solar system and that
AI ships (cGcAISpaceshipManager::CacheShips) pass to their procedural textures:

    FUN_14063a460(table, 0x10, 0, &system_seed, 0x42, out)   -- palette set
    FUN_14063ab90(table, biome, sub, palette, 5, colours, idx, rng) -- one palette
    FUN_14021fe40(table, biome, sub, palette, idx)           -- colour lookup

`table` is the palette manager at [*(0x146f6c288)+0x72b610]+0x523090. Slot
(biome 0x10 = "All", sub 0) is the base table, i.e.
metadata/simulation/solarsystem/colours/basecolourpalettes.mbin: 66 palettes of
64 RGBA float colours + i32 NumColours (0x410 bytes each) after a 0x20 header.

The system generator (FUN_141680920) writes the set to the start of the
solar-system object (66 x 0x70: 5 RGBA colours, then 5 i32 indices) and the
seed to +0x2480; CacheShips reads the seed back from there.
"""
from __future__ import annotations

import struct
from pathlib import Path

from prng import cTkPersonalRNG, cTkSeed

NUM_PALETTES = 0x42
COLOURS_PER_PALETTE = 5        # Primary + Alternative1..4
PALETTE_STRIDE = 0x410         # 64 x float4 + NumColours
MBIN_HEADER = 0x20
DUP_EPS = 2.3283064e-10        # squared RGB distance treated as "same colour"
MAX_RETRIES = 0x40

ROOT = Path(__file__).resolve().parents[1]
BASE_PALETTES = ROOT / "data/palettes/basecolourpalettes.mbin"


class PaletteTable:
    """One GcPaletteData table: 66 palettes x (64 colours, NumColours)."""

    def __init__(self, data: bytes):
        need = MBIN_HEADER + NUM_PALETTES * PALETTE_STRIDE
        if len(data) != need:
            raise ValueError(f"palette table is {len(data):#x} bytes, expected {need:#x}")
        self.colours = []
        self.num_colours = []
        for p in range(NUM_PALETTES):
            o = MBIN_HEADER + p * PALETTE_STRIDE
            self.colours.append([struct.unpack_from("<4f", data, o + 16 * i) for i in range(64)])
            self.num_colours.append(struct.unpack_from("<i", data, o + 0x400)[0])

    @classmethod
    def load(cls, path: Path = BASE_PALETTES) -> "PaletteTable":
        return cls(Path(path).read_bytes())

    def remap(self, palette: int, idx: int) -> int:
        """FUN_14021fe40 index mask by NumColours (idempotent on valid picks)."""
        n = self.num_colours[palette]
        lo3 = idx & 7
        if n == 1:
            return 0
        if n == 2:
            return (lo3 // 4 + (idx >> 5) * 8) * 4
        if n == 3:
            return lo3
        if n == 4:
            return (lo3 // 2 + (idx >> 4) * 8) * 2
        return idx

    def colour(self, palette: int, idx: int):
        return self.colours[palette][self.remap(palette, idx)]


def _pick_index(n: int, a: int, b: int) -> int:
    """FUN_14063ab90 first pick from two 3-bit draws a (row) and b (column)."""
    if n == 1:
        return 0
    if n == 2:
        return ((a >> 2) * 8 + (b >> 2)) * 4
    if n == 3:
        return b
    if n == 4:
        return ((b >> 1) + (a >> 1) * 8) * 2
    return b + a * 8


def fill_palette(table: PaletteTable, palette: int, rng: cTkPersonalRNG,
                 count: int = COLOURS_PER_PALETTE):
    """FUN_14063ab90 for the base table: `count` distinct colours of one palette.

    Each pick advances the RNG twice; the top 3 bits of each new low word are
    the (row, column) of the 8x8 palette. A colour equal to one already chosen
    is replaced by the next index (mod 64), at most 64 times.
    """
    colours, indices = [], []
    n = table.num_colours[palette]
    for _ in range(count):
        a = rng._shuffle() >> 29
        b = rng._shuffle() >> 29
        idx = _pick_index(n, a, b)
        col = table.colour(palette, idx)
        tries = 0
        while tries < MAX_RETRIES:
            r, g, bl = col[0], col[1], col[2]
            if not any((c[0] - r) ** 2 + (c[1] - g) ** 2 + (c[2] - bl) ** 2 < DUP_EPS
                       for c in colours):
                break
            idx = (idx + 1) & 0x3F
            col = table.colour(palette, idx)
            tries += 1
        colours.append(col)
        indices.append(idx)
    return colours, indices


def _scrambled(seed: cTkSeed | int) -> cTkPersonalRNG:
    rng = cTkPersonalRNG()
    if isinstance(seed, cTkSeed) and not seed.valid:
        rng.s0, rng.s1 = 1, 0
    else:
        rng.reseed_scrambled(seed)
    return rng


def _copy(rng: cTkPersonalRNG) -> cTkPersonalRNG:
    out = cTkPersonalRNG()
    out.s0, out.s1 = rng.s0, rng.s1
    return out


def palette_set(seed: cTkSeed | int, table: PaletteTable | None = None):
    """FUN_14063a460(table, 0x10, 0, seed, 0x42, out).

    Returns a list of 66 (colours[5], indices[5]) tuples.
    Draw order: palettes 0..0x33 from the scrambled seed (state saved before
    palette 10); child seed A -> palettes 0x20,0x23,0x22,0x25,0x21,0x24, each
    restarting from A; child seed B -> palettes 0 and 0x33, each restarting from
    B; a seed drawn from the state after 0x33 -> palettes 0x34..0x41, except 0x38,
    which continues the state saved before palette 10.
    """
    table = table or PaletteTable.load()
    out = [None] * NUM_PALETTES
    rng = _scrambled(seed)
    saved = None
    for p in range(0x34):
        if p == 10:
            saved = _copy(rng)
        out[p] = fill_palette(table, p, rng)

    seed_a = rng.gen_seed()
    seed_b = rng.gen_seed()
    for p in (0x20, 0x23, 0x22, 0x25, 0x21, 0x24):
        out[p] = fill_palette(table, p, _scrambled(seed_a))
    rb = _scrambled(seed_b)
    out[0] = fill_palette(table, 0, _copy(rb))
    rb = _scrambled(seed_b)
    out[0x33] = fill_palette(table, 0x33, rb)

    rc = _scrambled(rb.gen_seed())
    for p in range(0x34, NUM_PALETTES):
        out[p] = fill_palette(table, p, saved if p == 0x38 else rc)
    return out


def pack_palette_set(pset) -> bytes:
    """Serialise as the in-memory layout (66 x 0x70) for comparison with captures."""
    buf = bytearray(NUM_PALETTES * 0x70)
    for p, (cols, idx) in enumerate(pset):
        o = p * 0x70
        for i, c in enumerate(cols):
            struct.pack_into("<4f", buf, o + 16 * i, *c)
        struct.pack_into("<5i", buf, o + 0x50, *idx)
    return bytes(buf)

"""Biome tables for the system generator (build 26540391), parsed from game files.

Layouts from the reflection tables:
  GcBiomeListPerStarType   StarType[5] x GcBiomeList(0x88) @0, AbandonedYellow @0x2a8,
                           LushYellow @0x330, AbandonedLifeChance f32[4] @0x3b8,
                           LifeChance f32[4] @0x3c8, ConvertDeadToWeird f32 @0x3d8
  GcBiomeList (0x88)       BiomeProbability f32[17] @0, PrimeBiomeProbability f32[17] @0x44
  GcBiomeFileList          BiomeFiles[17] x {list FileOptions} @0, ValidGiantPlanetBiome
                           list<i32> @0x130, ValidPurpleMoonBiome @0x140,
                           ValidStartPlanetBiome @0x150
  GcBiomeFileListOption    Filename str @0, PurpleSystemWeight f32 @0x10,
  (0x20)                   SubType i32 @0x14, Weight f32 @0x18
Biome enum: Lush Toxic Scorched Radioactive Frozen Barren Dead Weird Red Green Blue
Test Swamp Lava Waterworld GasGiant (0..15).
"""
import struct
from functools import lru_cache

import game_files

BIOMES = ("Lush", "Toxic", "Scorched", "Radioactive", "Frozen", "Barren", "Dead", "Weird",
          "Red", "Green", "Blue", "Test", "Swamp", "Lava", "Waterworld", "GasGiant")
H = 0x20  # MBIN header


def _list(b, at):
    rel, n = struct.unpack_from("<qi", b, at)
    return at + rel, n


def _ints(b, at):
    o, n = _list(b, at)
    return [struct.unpack_from("<i", b, o + 4 * i)[0] for i in range(n)]


@lru_cache(maxsize=None)
def file_list(name="biomefilenames"):
    b = game_files.read(f"metadata/simulation/solarsystem/biomes/{name}.mbin")
    files = []
    for k in range(17):
        o, n = _list(b, H + k * 0x10)
        files.append([{"purple_weight": struct.unpack_from("<f", b, o + i * 0x20 + 0x10)[0],
                       "subtype": struct.unpack_from("<i", b, o + i * 0x20 + 0x14)[0],
                       "weight": struct.unpack_from("<f", b, o + i * 0x20 + 0x18)[0]}
                      for i in range(n)])
    return {"files": files,
            "giant": _ints(b, H + 0x130),
            "purple_moon": _ints(b, H + 0x140),
            "start": _ints(b, H + 0x150)}


@lru_cache(maxsize=None)
def star_lists():
    b = game_files.read("metadata/simulation/solarsystem/biomes/biomelistperstartype.mbin")
    f = lambda at, n: list(struct.unpack_from(f"<{n}f", b, H + at))
    return {"star": [f(i * 0x88, 34) for i in range(5)],
            "abandoned_yellow": f(0x2a8, 34),
            "lush_yellow": f(0x330, 34),
            "abandoned_life": f(0x3b8, 4),
            "life": f(0x3c8, 4),
            "dead_to_weird": f(0x3d8, 1)[0]}

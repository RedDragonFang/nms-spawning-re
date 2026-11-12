#!/usr/bin/env python3
"""NMS 5.97 crashed-ship / planet-building seed cascade (Track B).

Ports the recovered portions of cGcPlanetBuildingGenerator::SetupBuildingFilenames
(FUN_1414dc770). See docs/crash_site_generation.md for the call graph.

STATUS: the per-building seed *mix* (FUN_1414dc770) is faithful from the binary.
The region-grid/decorator placement is NOT ported. `planet_base` (cGcPlanet+0x31a0)
is CONFIRMED (2026-06-30, live, 12/12 planets across two sessions) bit-exact equal
to `galaxy.planet_seed()` -- see docs/crash_site_generation.md item 4 and
`5_validation/validate_crash_sites.py::validate_planet_seed_anchor`. The same
session also validated `building_content_seed(0, planet_seed)` against a live
`cGcBuildingSpawnData+0x68` read on all 6 planets of one system (exact match,
6/6). What is NOT yet validated: whether the mix's `slot_index` argument varies
per building the way FUN_1414dc770 implies, or whether the observed +0x68 field
is a per-planet constant always computed with index 0. Do not assume index
parity without a fresh live check across multiple *distinct* building slots.

Current placement trail:
  FUN_14115b500 -> FUN_141183140 -> FUN_1414d5d10 -> optional FUN_1414d6820
fills cGcRegionDecoratorBuildings::sAddBuildingParams, then FUN_141188ac0
appends/dedupes the 0x960-byte record.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from pathlib import Path
import struct

from prng import (
    KI_RAND_CONTEXT,
    MASK32,
    cTkPersonalRNG,
    cTkSeed,
    u64,
)

MASK64 = (1 << 64) - 1
DEFAULT_BUILDING_TABLE = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "crash_sites"
    / "raw"
    / "planetbuildingtable.mbin"
)

# Murmur3/CityHash-style 64-bit mix constant used at SetupBuildingFilenames+0x68
# (binary literal -0x622015F714C7D297). Finalizer shift is 47 (0x2f).
BUILD_MIX_K = 0x9DDFEA08EB382D69
BUILD_MIX_SHIFT = 47
RAND_FLOAT_SCALE = 1.0 / 4294967296.0
PLACEMENT_TABLE_SLOTS = 10
MAX_ADD_BUILDING_PARAMS = 41
TERRAIN_QUANTIZE = 1.0 / 65536.0  # DAT_1448672b4
TERRAIN_JITTER = struct.unpack("<f", struct.pack("<I", 0x3C23D70A))[0]  # 0.01f
TERRAIN_HASH_A = 113.0
TERRAIN_HASH_B = 57.0
TERRAIN_HASH_XOR = 0x003D0000
# FUN_1418215f0 Voronoi-search scalars (see terrain_sector_record).
TERRAIN_SECTOR_EPSILON = struct.unpack(  # DAT_1448672a4 ~= 1e-6
    "<f", struct.pack("<I", 0x358637BD)
)[0]
TERRAIN_SECTOR_BEST_INIT = 160000.0  # DAT_14486a02c
TERRAIN_NOISE_INPUT_SCALE = 0.05
TERRAIN_NOISE_DISPLACE_SCALE = 5.0
TERRAIN_NOISE_F3 = 1.0 / 3.0
TERRAIN_NOISE_G3 = 1.0 / 6.0
TERRAIN_NOISE_SCALE = 28.0
TERRAIN_NOISE_AMPLITUDE_DECAY = 0.5
TERRAIN_NOISE_OFFSETS = (
    (0.189422607421875, 0.99371337890625, 0.4781646728515625),
    (0.4046478271484375, 0.276611328125, 0.9230499267578125),
    (0.82122802734375, 0.1710968017578125, 0.6842803955078125),
)
TERRAIN_NOISE_PERM = (
    151, 160, 137, 91, 90, 15, 131, 13, 201, 95, 96, 53, 194, 233, 7, 225,
    140, 36, 103, 30, 69, 142, 8, 99, 37, 240, 21, 10, 23, 190, 6, 148,
    247, 120, 234, 75, 0, 26, 197, 62, 94, 252, 219, 203, 117, 35, 11, 32,
    57, 177, 33, 88, 237, 149, 56, 87, 174, 20, 125, 136, 171, 168, 68, 175,
    74, 165, 71, 134, 139, 48, 27, 166, 77, 146, 158, 231, 83, 111, 229, 122,
    60, 211, 133, 230, 220, 105, 92, 41, 55, 46, 245, 40, 244, 102, 143, 54,
    65, 25, 63, 161, 1, 216, 80, 73, 209, 76, 132, 187, 208, 89, 18, 169,
    200, 196, 135, 130, 116, 188, 159, 86, 164, 100, 109, 198, 173, 186, 3,
    64, 52, 217, 226, 250, 124, 123, 5, 202, 38, 147, 118, 126, 255, 82, 85,
    212, 207, 206, 59, 227, 47, 16, 58, 17, 182, 189, 28, 42, 223, 183, 170,
    213, 119, 248, 152, 2, 44, 154, 163, 70, 221, 153, 101, 155, 167, 43,
    172, 9, 129, 22, 39, 253, 19, 98, 108, 110, 79, 113, 224, 232, 178, 185,
    112, 104, 218, 246, 97, 228, 251, 34, 242, 193, 238, 210, 144, 12, 191,
    179, 162, 241, 81, 51, 145, 235, 249, 14, 239, 107, 49, 192, 214, 31,
    181, 199, 106, 157, 184, 84, 204, 176, 115, 121, 50, 45, 127, 4, 150,
    254, 138, 236, 205, 93, 222, 114, 67, 29, 24, 72, 243, 141, 128, 195,
    78, 66, 215, 61, 156, 180,
)
TERRAIN_NOISE_GRAD = (
    (1.0, 0.0, 1.0), (0.0, 1.0, 1.0), (-1.0, 0.0, 1.0), (0.0, -1.0, 1.0),
    (1.0, 0.0, -1.0), (0.0, 1.0, -1.0), (-1.0, 0.0, -1.0), (0.0, -1.0, -1.0),
    (1.0, -1.0, 0.0), (1.0, 1.0, 0.0), (-1.0, 1.0, 0.0), (-1.0, -1.0, 0.0),
    (1.0, 0.0, 1.0), (-1.0, 0.0, 1.0), (0.0, 1.0, -1.0), (0.0, -1.0, -1.0),
)

# Native sublattice basis tables from FUN_1418215f0, indexed by face:
#   FACE_U      == DAT_144dc1530 (candidate walk "u" axis, decompile v17)
#   FACE_V      == DAT_144dc1580 (candidate walk "v" axis, decompile v16)
#   FACE_NORMAL == DAT_144dc15d0 (face normal, decompile v21) -- same order,
#   so a native sublattice index is directly a FACE_NORMAL index.
FACE_U = (
    (0.0, 1.0, 0.0),
    (0.0, -1.0, 0.0),
    (0.0, 0.0, 1.0),
    (0.0, 0.0, -1.0),
    (1.0, 0.0, 0.0),
    (-1.0, 0.0, 0.0),
)
FACE_V = (
    (1.0, 0.0, 0.0),
    (-1.0, 0.0, 0.0),
    (0.0, 1.0, 0.0),
    (0.0, -1.0, 0.0),
    (0.0, 0.0, -1.0),
    (0.0, 0.0, 1.0),
)
FACE_NORMAL = (
    (0.0, 0.0, -1.0),
    (0.0, 0.0, 1.0),
    (1.0, 0.0, 0.0),
    (-1.0, 0.0, 0.0),
    (0.0, -1.0, 0.0),
    (0.0, 1.0, 0.0),
)


@dataclass(frozen=True)
class WorldPosition:
    """World-space planet position as stored on a placed building."""

    x: float
    y: float
    z: float
    w: float = 0.0


@dataclass(frozen=True)
class LatLong:
    """NMS planet latitude/longitude in degrees."""

    latitude: float
    longitude: float
    radius: float


@dataclass(frozen=True)
class PlacementTableCell:
    """One 0xc-byte planet placement-table cell from cGcPlanet+0x32b8/+table.

    FUN_1414d5d10 reads ten of these cells:
      +0x0 int32  building index into the planet's cGcBuildingSpawnData rows
      +0x4 float  probability threshold
      +0x8 bool   enabled
    """

    building_index: int
    probability: float
    enabled: bool = True


@dataclass(frozen=True)
class PlacementSelection:
    """Primary, ungrouped result emitted by FUN_1414d5d10."""

    table_slot: int
    building_index: int
    seed: int
    accepted: bool
    reject_reason: str | None = None
    rng_state: tuple[int, int] = (0, 0)
    probability_roll: float | None = None


@dataclass(frozen=True)
class SectorPlacement:
    """Primary placement attempt for one `FUN_141183140` sector record."""

    sample_index: int
    sector_record: TerrainSectorRecord
    rng_seed: int
    selection: PlacementSelection
    generated_params: "GeneratedBuildingParams | None" = None


@dataclass(frozen=True)
class GeneratedBuildingParams:
    """Logical cGcRegionDecoratorBuildings::sAddBuildingParams record.

    The native record is 0x960 bytes and contains 41 candidate building slots.
    This dataclass keeps the field-level meaning so count/type/location code can
    be tested without raw stack-layout coupling.
    """

    input_position: WorldPosition
    center_position: WorldPosition
    sector_id: int
    positions: tuple[WorldPosition, ...]
    directions: tuple[WorldPosition, ...] = ()
    distances: tuple[float, ...] = ()
    seeds: tuple[int | None, ...] = ()
    building_indices: tuple[int, ...] = ()
    initial_settlement_flags: tuple[bool, ...] = ()

    def normalized(self) -> "GeneratedBuildingParams":
        """Return a copy padded/truncated to the native 41-slot shape."""

        def pad_tuple(values, fill):
            values = tuple(values[:MAX_ADD_BUILDING_PARAMS])
            return values + (fill,) * (MAX_ADD_BUILDING_PARAMS - len(values))

        return GeneratedBuildingParams(
            input_position=self.input_position,
            center_position=self.center_position,
            sector_id=self.sector_id & MASK64,
            positions=pad_tuple(self.positions, WorldPosition(0.0, 0.0, 0.0, 0.0)),
            directions=pad_tuple(self.directions, WorldPosition(0.0, 0.0, 0.0, 0.0)),
            distances=pad_tuple(self.distances, 0.0),
            seeds=pad_tuple(self.seeds, None),
            building_indices=pad_tuple(self.building_indices, -1),
            initial_settlement_flags=pad_tuple(self.initial_settlement_flags, False),
        )


@dataclass(frozen=True)
class CrashSite:
    """Crash-relevant placed building row extracted from generated params."""

    params_index: int
    slot_index: int
    building_index: int
    crash_type: str
    seed: int | None
    position: WorldPosition
    lat_long: LatLong


@dataclass(frozen=True)
class TerrainSectorRecord:
    """0x30-byte sector/sample record produced by FUN_142b2c550/FUN_1418215f0."""

    sector_id: int
    distance: float
    surface_position: WorldPosition
    cube_position: WorldPosition
    face_normal: WorldPosition
    face_index: int


@dataclass(frozen=True)
class TerrainSectorSweep:
    """Consumer-side sector sweep setup from `FUN_14115b500`."""

    source_positions: tuple[WorldPosition, ...]
    sector_records: tuple[TerrainSectorRecord, ...]
    sample_order: tuple[int, ...]
    region_seed_offset: int


@dataclass(frozen=True)
class TerrainSampleGridDescriptor:
    """Inputs consumed by `FUN_14117fbb0`/`FUN_14115df30` to build samples."""

    x_count: int
    y_count: int
    x_step: float
    y_step: float
    radius: float
    basis_x: tuple[float, float, float, float]
    basis_y: tuple[float, float, float, float]
    basis_z: tuple[float, float, float, float]
    origin: tuple[float, float, float, float]
    face_normal: tuple[float, float, float, float]
    x_start_index: int = -1
    y_start_index: int = -1


@dataclass(frozen=True)
class GroupedBuildingOffset:
    """Descriptor-fed grouped-building slot consumed by FUN_1414d6820's tail.

    The native function obtains these offsets from grouped-building resources,
    transforms them around the accepted primary building, then writes the same
    `sAddBuildingParams` arrays used by the ungrouped path. This dataclass is the
    fixture/capture-fed form of those native local offsets; it does not derive
    the resource layout from a planet address.
    """

    slot_index: int
    local_offset: tuple[float, float, float]
    building_index: int | None = None
    seed: int | None = None
    local_direction: tuple[float, float, float] | None = None
    distance: float | None = None
    initial_settlement: bool = False


@dataclass(frozen=True)
class CrashSitePredictionStatus:
    """Feature-status object returned by the web/API predictor."""

    placement_selector_ported: bool = True
    generated_params_dedupe_ported: bool = True
    generated_params_extractor_ported: bool = True
    terrain_sector_transform_ported: bool = True
    terrain_sampler_wrapper_ported: bool = True
    terrain_noise_jitter_ported: bool = True
    terrain_sector_sweep_consumer_ported: bool = True
    terrain_sample_grid_generator_ported: bool = True
    primary_sector_loop_ported: bool = True
    descriptor_fed_sector_enumeration_ported: bool = True
    grouped_building_offsets_ported: bool = True
    sector_enumeration_ported: bool = False
    planet_base_derivation_ported: bool = False


class DecoratorRNG:
    """Two-uint32 PersonalRNG state as FUN_1414d5d10 consumes it.

    The decorator path mostly draws raw 32-bit shuffle outputs, not full cTkSeed
    values. This class deliberately exposes that lower-level state so the port
    can mirror the decompiled assignment points.
    """

    __slots__ = ("s0", "s1")

    def __init__(self, seed: int | cTkSeed | tuple[int, int]):
        if isinstance(seed, tuple):
            self.s0 = int(seed[0]) & MASK32
            self.s1 = int(seed[1]) & MASK32
        elif isinstance(seed, cTkSeed):
            self.s0 = seed.value & MASK32
            self.s1 = (seed.value >> 32) & MASK32
        else:
            value = int(seed) & MASK64
            self.s0 = value & MASK32
            self.s1 = (value >> 32) & MASK32

    @property
    def state(self) -> tuple[int, int]:
        return self.s0, self.s1

    def shuffle(self) -> int:
        w = u64(self.s0 * KI_RAND_CONTEXT + self.s1)
        self.s0 = w & MASK32
        self.s1 = (w >> 32) & MASK32
        return self.s0

    def gen_float(self) -> float:
        return self.shuffle() * RAND_FLOAT_SCALE

    def gen_int_inclusive(self, lo: int, hi: int) -> int:
        span = int(hi) - int(lo) + 1
        if span <= 0:
            raise ValueError("invalid inclusive range")
        return int(lo) + ((self.shuffle() * span) >> 32)

    def gen_seed_value(self) -> int:
        lo = self.shuffle()
        lo2 = self.shuffle()
        fin = u64((lo2 >> 1) ^ ((lo2 << 32) | lo))
        return cTkPersonalRNG._final(fin)


def world_position_to_lat_long(position: WorldPosition | tuple[float, float, float]) -> LatLong:
    """Convert a placed building world position to NMS planet lat/long.

    Validated convention from the handoff:
      lat  = degrees(asin(y / radius))
      long = degrees(atan2(x, z))
    """

    if isinstance(position, WorldPosition):
        x, y, z = position.x, position.y, position.z
    else:
        x, y, z = position
    radius = math.sqrt(x * x + y * y + z * z)
    if radius == 0.0:
        raise ValueError("cannot convert zero vector to lat/long")
    ratio = max(-1.0, min(1.0, y / radius))
    return LatLong(
        latitude=math.degrees(math.asin(ratio)),
        longitude=math.degrees(math.atan2(x, z)),
        radius=radius,
    )


def _bits_to_f32(bits: int) -> float:
    return struct.unpack("<f", struct.pack("<I", bits & 0xFFFFFFFF))[0]


def _f32_bits(value: float) -> int:
    return struct.unpack("<I", struct.pack("<f", float(value)))[0]


def _dot3(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _add3(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _mul3(a, scale: float):
    return (a[0] * scale, a[1] * scale, a[2] * scale)


def _sub3(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _length3(a: tuple[float, float, float]) -> float:
    return math.sqrt(_dot3(a, a))


def _normalize3(a: tuple[float, float, float]) -> tuple[float, float, float]:
    length = _length3(a)
    if length == 0.0:
        raise ValueError("cannot normalize zero vector")
    return (a[0] / length, a[1] / length, a[2] / length)


def _cross3(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _position3(position: WorldPosition) -> tuple[float, float, float]:
    return (position.x, position.y, position.z)


def _fallback_tangent(up: tuple[float, float, float]) -> tuple[float, float, float]:
    axis = (0.0, 1.0, 0.0) if abs(up[1]) < 0.9 else (1.0, 0.0, 0.0)
    tangent = _cross3(axis, up)
    return _normalize3(tangent)


def _f32(value: float) -> float:
    """Round to IEEE-754 binary32, matching one scalar SSE operation."""

    return struct.unpack("<f", struct.pack("<f", value))[0]


def _terrain_jitter_word(value: float) -> int:
    bits = _f32_bits(value)
    word = (((bits ^ TERRAIN_HASH_XOR) >> 16) ^ bits) * 9 & MASK32
    return ((word >> 4) ^ word) * 0x1B873593 & 0xFFFFFFFF


def _terrain_jitter_float(word: int) -> float:
    # ((word >> 15 ^ word) & 0x7fffff | 0x3f800000) reinterpreted as float, - 1.0
    bits = (((word >> 15) ^ word) & 0x7FFFFF) | 0x3F800000
    return _bits_to_f32(bits) - 1.0


def _terrain_float_hash_component(value: float) -> int:
    bits = _f32_bits(value)
    low = _f32_bits(value * -2.0)
    return ((bits >> 1) ^ ((bits << 32) | low)) & MASK64


def _terrain_noise_hash(i: int, j: int, k: int) -> int:
    p = TERRAIN_NOISE_PERM
    return p[(i + p[(j + p[k & 0xFF]) & 0xFF]) & 0xFF] & 0x0F


def _terrain_noise_corner(hash_value: int, x: float, y: float, z: float) -> float:
    t = 0.6 - x * x - y * y - z * z
    if t <= 0.0:
        return 0.0
    gx, gy, gz = TERRAIN_NOISE_GRAD[hash_value & 0x0F]
    t2 = t * t
    return t2 * t2 * (gx * x + gy * y + gz * z)


def terrain_noise3(
    position: WorldPosition | tuple[float, float, float],
    *,
    octaves: int = 2,
) -> float:
    """Scalar port of `FUN_14181e8f0` 3D simplex octave noise."""

    if isinstance(position, WorldPosition):
        x, y, z = position.x, position.y, position.z
    else:
        x, y, z = position
    if octaves <= 0:
        return 0.0

    total = 0.0
    frequency = 1.0
    amplitude = 1.0
    amplitude_sum = 0.0
    for _ in range(octaves):
        xin, yin, zin = x * frequency, y * frequency, z * frequency
        s = (xin + yin + zin) * TERRAIN_NOISE_F3
        i = math.floor(xin + s)
        j = math.floor(yin + s)
        k = math.floor(zin + s)
        t = (i + j + k) * TERRAIN_NOISE_G3
        x0 = xin - (i - t)
        y0 = yin - (j - t)
        z0 = zin - (k - t)

        if x0 >= y0:
            if y0 >= z0:
                i1, j1, k1 = 1, 0, 0
                i2, j2, k2 = 1, 1, 0
            elif x0 >= z0:
                i1, j1, k1 = 1, 0, 0
                i2, j2, k2 = 1, 0, 1
            else:
                i1, j1, k1 = 0, 0, 1
                i2, j2, k2 = 1, 0, 1
        else:
            if y0 < z0:
                i1, j1, k1 = 0, 0, 1
                i2, j2, k2 = 0, 1, 1
            elif x0 < z0:
                i1, j1, k1 = 0, 1, 0
                i2, j2, k2 = 0, 1, 1
            else:
                i1, j1, k1 = 0, 1, 0
                i2, j2, k2 = 1, 1, 0

        x1 = x0 - i1 + TERRAIN_NOISE_G3
        y1 = y0 - j1 + TERRAIN_NOISE_G3
        z1 = z0 - k1 + TERRAIN_NOISE_G3
        x2 = x0 - i2 + 2.0 * TERRAIN_NOISE_G3
        y2 = y0 - j2 + 2.0 * TERRAIN_NOISE_G3
        z2 = z0 - k2 + 2.0 * TERRAIN_NOISE_G3
        x3 = x0 - 0.5
        y3 = y0 - 0.5
        z3 = z0 - 0.5

        n = (
            _terrain_noise_corner(_terrain_noise_hash(i, j, k), x0, y0, z0)
            + _terrain_noise_corner(_terrain_noise_hash(i + i1, j + j1, k + k1), x1, y1, z1)
            + _terrain_noise_corner(_terrain_noise_hash(i + i2, j + j2, k + k2), x2, y2, z2)
            + _terrain_noise_corner(_terrain_noise_hash(i + 1, j + 1, k + 1), x3, y3, z3)
        )
        total += n * TERRAIN_NOISE_SCALE * amplitude
        amplitude_sum += amplitude
        frequency *= 2.0
        amplitude *= TERRAIN_NOISE_AMPLITUDE_DECAY

    return total / amplitude_sum


def terrain_noise_jitter_position(
    position: WorldPosition | tuple[float, float, float],
) -> WorldPosition:
    """Port the three pre-sector noise offsets in `FUN_14115aea0`."""

    if isinstance(position, WorldPosition):
        x, y, z = position.x, position.y, position.z
    else:
        x, y, z = position
    displaced = []
    for offset in TERRAIN_NOISE_OFFSETS:
        sample = (
            (x + offset[0]) * TERRAIN_NOISE_INPUT_SCALE,
            (y + offset[1]) * TERRAIN_NOISE_INPUT_SCALE,
            (z + offset[2]) * TERRAIN_NOISE_INPUT_SCALE,
        )
        displaced.append(terrain_noise3(sample, octaves=2) * TERRAIN_NOISE_DISPLACE_SCALE)
    return WorldPosition(x + displaced[0], y + displaced[1], z + displaced[2])


def terrain_hash_position(cube_position: WorldPosition, salt: int) -> int:
    """Port the final sector-id hash at the end of FUN_1418215f0."""

    x = _terrain_float_hash_component(cube_position.x)
    h = u64(x * 0x64DD81482CBD31D7)
    xh = u64((h >> 33 ^ h) * 0xE36AA5C613612997)
    xh = (xh >> 33) ^ xh

    y = _terrain_float_hash_component(cube_position.y)
    z = _terrain_float_hash_component(cube_position.z)
    yh = u64(y * 0x64DD81482CBD31D7)
    zh = u64(z * 0x64DD81482CBD31D7)
    yh = u64((yh >> 33 ^ yh) * 0xE36AA5C613612997)
    zh = u64((zh >> 33 ^ zh) * 0xE36AA5C613612997)

    h = u64(((yh >> 33) ^ yh ^ xh) * BUILD_MIX_K)
    h = u64(((h >> BUILD_MIX_SHIFT) ^ h ^ xh) * BUILD_MIX_K)
    mixed = u64(((h >> BUILD_MIX_SHIFT) ^ h) * BUILD_MIX_K)
    h = u64(((zh >> 33) ^ mixed ^ zh) * BUILD_MIX_K)
    h = u64(((h >> BUILD_MIX_SHIFT) ^ h ^ mixed) * BUILD_MIX_K)
    mixed = u64(((h >> BUILD_MIX_SHIFT) ^ h) * BUILD_MIX_K)
    h = u64(((int(salt) & MASK32) ^ mixed) * BUILD_MIX_K)
    h = u64(((h >> BUILD_MIX_SHIFT) ^ h ^ mixed) * BUILD_MIX_K)
    return u64(((h >> BUILD_MIX_SHIFT) ^ h) * BUILD_MIX_K)


_F32 = struct.Struct("<f")
_U32 = struct.Struct("<I")
_F32_PI_OVER_6 = _F32.unpack(_F32.pack(math.pi / 6.0))[0]  # 0.5235988f literal


def _floor_to_grid(value: float) -> int:
    """Native `(float)(longlong)q - (q < t)` floor of an f32 value."""

    q = _f32(value)
    t = int(q)  # cvttss2si truncates toward zero
    return t - 1 if q < t else t


def _sign_f32(value: float) -> float:
    if value > 0.0:
        return 1.0
    if value < 0.0:
        return -1.0
    return 0.0


def _terrain_face_for_position(
    sample: WorldPosition | tuple[float, float, float],
) -> tuple[int, tuple[float, float, float]]:
    """Dominant-axis cube-face select at the top of FUN_1418215f0.

    Tie order is native: y wins unless x or z is strictly larger, then x wins
    unless z is strictly larger. Returns (FACE_NORMAL index, normal).
    """

    if isinstance(sample, WorldPosition):
        x, y, z = sample.x, sample.y, sample.z
    else:
        x, y, z = sample
    ax, ay, az = abs(_f32(x)), abs(_f32(y)), abs(_f32(z))
    if not (ay < ax or ay < az):
        normal = (0.0, _sign_f32(y), 0.0)
    elif not (ax < ay or ax < az):
        normal = (_sign_f32(x), 0.0, 0.0)
    else:
        normal = (0.0, 0.0, _sign_f32(z))
    try:
        return FACE_NORMAL.index(normal), normal
    except ValueError:
        raise ValueError("cannot map zero vector to terrain sector") from None


def _terrain_classify_sublattice(vector: tuple[float, float, float]) -> int:
    """Six-way `dist^2 < 1e-6` classification against FACE_NORMAL (default 0)."""

    for index, normal in enumerate(FACE_NORMAL):
        dy = _f32(vector[1] - normal[1])
        dx = _f32(vector[0] - normal[0])
        dz = _f32(vector[2] - normal[2])
        dist = _f32(_f32(_f32(dy * dy) + _f32(dx * dx)) + _f32(dz * dz))
        if dist < TERRAIN_SECTOR_EPSILON:
            return index
    return 0


def _terrain_cell_hash_words(x: float, y: float, z: float) -> tuple[int, int, int]:
    """Jitter words for integer cell coords: returns (word_x, word_y, word_z)."""

    a, b = TERRAIN_HASH_A, TERRAIN_HASH_B
    word_z = _terrain_jitter_word(_f32(_f32(_f32(x * a) + y) + _f32(z * b)))
    word_y = _terrain_jitter_word(_f32(_f32(_f32(y * a) + _f32(x * b)) + z))
    word_x = _terrain_jitter_word(_f32(_f32(_f32(y * b) + x) + _f32(z * a)))
    return word_x, word_y, word_z


def _terrain_cell_cube(
    cell: tuple[float, float, float], sub_index: int
) -> tuple[float, float, float]:
    """Jittered cube-space feature point for an integer lattice cell."""

    x, y, z = cell
    word_x, word_y, word_z = _terrain_cell_hash_words(x, y, z)
    u_axis = FACE_U[sub_index]
    v_axis = FACE_V[sub_index]
    out = []
    for axis, base, word in ((0, x, word_x), (1, y, word_y), (2, z, word_z)):
        spread = _f32(u_axis[axis] + v_axis[axis])
        jitter = _f32(_f32(spread * _terrain_jitter_float(word)) * TERRAIN_JITTER)
        out.append(_f32(jitter + base))
    return out[0], out[1], out[2]


def _terrain_cube_to_surface(
    cube: tuple[float, float, float], sub_index: int, radius: float, grid_scale: float
) -> tuple[float, float, float]:
    """Project a cube feature point onto the planet sphere (native f32 order)."""

    eps = TERRAIN_QUANTIZE
    nx, ny, nz = FACE_NORMAL[sub_index]
    dx = _f32(cube[0] / grid_scale)
    dy = _f32(cube[1] / grid_scale)
    dz = _f32(cube[2] / grid_scale)
    d = _f32(_f32(_f32(dy * ny) + _f32(dx * nx)) + _f32(dz * nz))
    if d != 0.0:
        dx, dy, dz = _f32(dx / d), _f32(dy / d), _f32(dz / d)
    pair = None
    if abs(nx) <= eps:
        if eps < abs(ny):
            pair = (_f32(dz * dz), _f32(dx * dx))
        elif eps < abs(nz):
            pair = (_f32(dy * dy), _f32(dx * dx))
    else:
        pair = (_f32(dz * dz), _f32(dy * dy))
    if pair is not None:
        r = _f32(math.sqrt(_f32(_f32(pair[0] + pair[1]) + 1.0)))
        dx, dy, dz = _f32(dx / r), _f32(dy / r), _f32(dz / r)
    dy = _f32(d * dy)
    dx = _f32(d * dx)
    dz = _f32(d * dz)
    length = _f32(math.sqrt(_f32(_f32(_f32(dy * dy) + _f32(dx * dx)) + _f32(dz * dz))))
    return (
        _f32(_f32(dx / length) * radius),
        _f32(_f32(dy / length) * radius),
        _f32(_f32(dz / length) * radius),
    )


def _terrain_distance(
    surface: tuple[float, float, float], sample: tuple[float, float, float]
) -> float:
    ex = _f32(surface[0] - sample[0])
    ez = _f32(surface[2] - sample[2])
    ey = _f32(surface[1] - sample[1])
    return _f32(_f32(_f32(ey * ey) + _f32(ex * ex)) + _f32(ez * ez))


def terrain_sector_record(
    position: WorldPosition | tuple[float, float, float],
    *,
    salt: int,
    radius: float,
    grid_scale: float,
) -> TerrainSectorRecord:
    """Port the terrain sample -> 0x30-byte sector-record transform.

    Float32-faithful transliteration of the Voronoi nearest-feature-point
    search (5.97 `FUN_1418215f0`, current build `FUN_1419c2cb0`; identical
    logic and constants). Every scalar SSE op is rounded through `_f32` in
    native order; the binary has no FMA contractions, so this is bit-exact by
    construction. Do not "simplify" the expression grouping.

    Steps: dominant-axis face select; 1/65536 lattice quantize; 3x3 walk over
    (u, v) cells with six-way sublattice classification and cube-edge
    wrap-around; jitter hashed from integer lattice coords (113/57 weights);
    projection to the sphere of `radius`; nearest candidate wins; its cube
    point is hashed with `salt` into the sector id.

    Degenerate native inputs (grid_scale < 1, or a sample >= 160000 units from
    every candidate) leave the native outputs uninitialised; this port raises
    ValueError instead.
    """

    if isinstance(position, WorldPosition):
        sample = (_f32(position.x), _f32(position.y), _f32(position.z))
    else:
        sample = tuple(_f32(c) for c in position)
    radius = _f32(radius)
    grid_scale = _f32(grid_scale)
    if radius <= 0.0:
        raise ValueError("radius must be positive")
    if grid_scale < 1.0:
        raise ValueError("grid_scale must be >= 1 (native search selects nothing)")

    face_index, normal = _terrain_face_for_position(sample)
    dominant = abs(_dot3(sample, normal))
    normalized = tuple(
        normal[axis] if normal[axis] != 0.0 else _f32(sample[axis] / dominant)
        for axis in range(3)
    )
    coords = tuple(
        _f32(
            _floor_to_grid(_f32(_f32(_f32(c * grid_scale) * 65536.0) + 0.5))
            * TERRAIN_QUANTIZE
        )
        for c in normalized
    )
    u_axis = FACE_U[face_index]
    v_axis = FACE_V[face_index]
    n_axis = FACE_NORMAL[face_index]
    fu = float(math.floor(_dot3(u_axis, coords)))
    fv = float(math.floor(_dot3(v_axis, coords)))
    base = tuple(
        _f32(_f32(_f32(v_axis[a] * fv) + _f32(u_axis[a] * fu)) + _f32(n_axis[a] * grid_scale))
        for a in range(3)
    )
    gsi = int(grid_scale)

    best_distance = _f32(TERRAIN_SECTOR_BEST_INIT)
    best = None
    for du in (-1, 0, 1):
        for dv in (-1, 0, 1):
            offset = tuple(
                _f32(_f32(u_axis[a] * du) + _f32(v_axis[a] * dv)) for a in range(3)
            )
            iu = int(_dot3(u_axis, _add3(base, _mul3(u_axis, du))))
            sub_index = face_index
            if iu == gsi:
                sub_index = _terrain_classify_sublattice(u_axis)
            else:
                iv = int(_dot3(v_axis, _add3(base, _mul3(v_axis, dv))))
                if iv == gsi:
                    sub_index = _terrain_classify_sublattice(v_axis)
                elif iu < -gsi or iu > gsi:
                    offset = tuple(_f32(v_axis[a] * dv - n_axis[a]) for a in range(3))
                    sub_index = _terrain_classify_sublattice(_mul3(u_axis, -du))
                elif iv < -gsi or iv > gsi:
                    offset = tuple(_f32(u_axis[a] * du - n_axis[a]) for a in range(3))
                    sub_index = _terrain_classify_sublattice(_mul3(v_axis, -dv))
            cell = tuple(float(int(offset[a]) + int(base[a])) for a in range(3))
            cube = _terrain_cell_cube(cell, sub_index)
            surface = _terrain_cube_to_surface(cube, sub_index, radius, grid_scale)
            dist_sq = _terrain_distance(surface, sample)
            if not (_f32(best_distance * best_distance) <= dist_sq):
                best = (cube, surface, sub_index)
                best_distance = _f32(math.sqrt(dist_sq))

    if best is None:
        raise ValueError("terrain sector transform selected no candidate (>=160000 away)")
    cube, surface, sub_index = best
    cube_position = WorldPosition(*cube)
    return TerrainSectorRecord(
        sector_id=terrain_hash_position(cube_position, salt),
        distance=_f32(math.sqrt(_terrain_distance(surface, sample))),
        surface_position=WorldPosition(*surface),
        cube_position=cube_position,
        face_normal=WorldPosition(*FACE_NORMAL[sub_index]),
        face_index=sub_index,
    )


def terrain_sector_records(
    positions: list[WorldPosition | tuple[float, float, float]]
    | tuple[WorldPosition | tuple[float, float, float], ...],
    *,
    salt: int,
    radius: float,
    grid_scale: float,
) -> list[TerrainSectorRecord]:
    """Batch wrapper for the `FUN_142b2c550` loop over sample positions."""

    return [
        terrain_sector_record(
            position,
            salt=salt,
            radius=radius,
            grid_scale=grid_scale,
        )
        for position in positions
    ]


def terrain_sampler_sector_records(
    positions: list[WorldPosition | tuple[float, float, float]]
    | tuple[WorldPosition | tuple[float, float, float], ...],
    *,
    salt: int,
    planet_radius: float,
    grid_scale: float,
    apply_noise: bool = True,
) -> list[TerrainSectorRecord]:
    """Port the `FUN_14115aea0 -> FUN_142b2c550` sampler wrapper.

    The native function applies three `FUN_14181e8f0` noise offsets to each
    incoming sample, then calls `FUN_142b2c550` with `planet_radius * 0.5`.
    In NMS 5.97 the effective sector grid scale is also supplied as
    `planet_radius * 0.5`; callers that intentionally exercise synthetic grids
    can still pass an explicit scale for regression coverage.
    """

    sampled = (
        [terrain_noise_jitter_position(position) for position in positions]
        if apply_noise
        else positions
    )
    return terrain_sector_records(
        sampled,
        salt=salt,
        radius=planet_radius * 0.5,
        grid_scale=grid_scale,
    )


def terrain_region_seed_offset(seed_basis: int) -> int:
    """Port the 32-bit hash derived from `param_1+0x3a0` in `FUN_14115b500`."""

    value = int(seed_basis) & MASK64
    lo = value & MASK32
    hi = (value >> 32) & MASK32
    h = (lo & 0xFFFF) + 0x1B873593
    h = (((value >> 5) & 0x07FFF800) ^ ((h * 0x10000) & MASK32) ^ h) & MASK32
    h = (h + (hi & 0xFFFF) + (h >> 11)) & MASK32
    h = (((hi >> 5) & 0x07FFF800) ^ ((h * 0x10000) & MASK32) ^ h) & MASK32
    h = (h + (h >> 11)) & MASK32
    h = ((h * 8) ^ h) & MASK32
    h = (h + (h >> 5)) & MASK32
    h = ((h * 0x10) ^ h) & MASK32
    h = (h + (h >> 17)) & MASK32
    h = ((h * 0x02000000) ^ h) & MASK32
    return (h + (h >> 6)) & MASK32


def region_salt_from_voxel_seed(voxel_generator_seed: int) -> int:
    """Region `salt` for the sector hash = terrain_region_seed_offset(seed64).

    `seed64` is the authored cTkSeed at `cGcRegionTerrain+0xab0` (the voxel
    generator template's configured seed). `FUN_14115a7c0` copies it to
    `param_1+0x3a0` and `terrain_region_seed_offset()` ports the hash applied
    there.

    Writer scans resolved `+0xab0` as template/authored data copied or
    deserialized into the region terrain object, not a clean planet-seed-derived
    value. Supply it from a live `mpRegion` capture or from a validated
    GcVoxelGeneratorData extractor.
    """

    return terrain_region_seed_offset(int(voxel_generator_seed) & MASK64)


def terrain_sector_grid_scale(planet_radius: float) -> float:
    """Native sector scale from `FUN_14115aea0`: `planet_radius * 0.5`."""

    if planet_radius <= 0.0:
        raise ValueError("planet_radius must be positive")
    return float(planet_radius) * 0.5


def terrain_sector_record_from_native_inputs(
    position: WorldPosition | tuple[float, float, float],
    *,
    voxel_generator_seed: int,
    planet_radius: float,
) -> TerrainSectorRecord:
    """Build a sector record from captured/native terrain inputs.

    This is the non-guessing path for a known sample position: live/authored
    voxel seed -> sector salt, planet radius -> native grid scale, then the
    already-ported `FUN_1418215f0` transform. It does not derive the sample
    windows or enumerate a planet by address.
    """

    grid_scale = terrain_sector_grid_scale(planet_radius)
    return terrain_sector_record(
        position,
        salt=region_salt_from_voxel_seed(voxel_generator_seed),
        radius=grid_scale,
        grid_scale=grid_scale,
    )


# ---------------------------------------------------------------------------
# Building-placement Voronoi lattice (re-ported 2026-11-10 after data loss).
#
# Seed path, 5.97 -> current build (same logic, planet fields shifted +0xE0):
#   cGcPlanet::Generate       FUN_14154f870 -> FUN_1416c5a40
#   Voronoi setup / divisions FUN_1414d9490 -> FUN_141638d00
#   placement (seed draws)    FUN_1414db6d0 -> FUN_14163b270
#   sector transform          FUN_1418215f0 -> FUN_1419c2cb0
# ---------------------------------------------------------------------------

# cGcPlanet::Generate stores 250.0f (0x437a0000) into GcPlanetBuildingData
# Spacing immediately before the Voronoi setup call (5.97 +0x3294, current
# +0x3374); both current call sites (FUN_1416c5a40, FUN_1416c7db0) do the same.
DEFAULT_VORONOI_SPACING = 250.0
PLANET_GENERATION_SUBSEED_COUNT = 26
VORONOI_SUBSEED_INDEX = 3


# Size class -> radius in 1024-unit steps (current FUN_1416a2bd0; 5.97
# FUN_14153b950). Two tables, selected by the global byte at 0x1452f0a2c; every
# live radius so far (98304, 130048, 64512, 15360) fits the "set" table.
# The size class (planet +0x3b80, 5.97 +0x3aa0) equals the system generator's
# body type in galaxy.planet_layout: 0 Large, 1 Medium, 2 Small, 3 Moon, 4 Giant.
PLANET_SIZE_UNITS = {0: 128, 1: 96, 2: 64, 3: 16, 4: 512}
PLANET_SIZE_UNITS_FLAG_CLEAR = {0: 32, 1: 24, 2: 16, 3: 4, 4: 128}
PLANET_SIZE_UNITS_DEFAULT = 8


def planet_radius_for_size_class(size_class: int, *, flag_set: bool = True) -> float:
    """Port FUN_141638d00's radius: (2^ceil(log2 n) - max(1, 2^ceil(log2 n) - n)) * 32 * 32.

    That is n*1024, or (n-1)*1024 when n is a power of two.
    """

    table = PLANET_SIZE_UNITS if flag_set else PLANET_SIZE_UNITS_FLAG_CLEAR
    n = table.get(int(size_class), PLANET_SIZE_UNITS_DEFAULT)
    p = int(_f32(2.0 ** math.ceil(math.log2(n))))
    return float((p - max(1, p - n)) * 32 * 32)


def planet_radius_from_address(packed_ua: int) -> float:
    """Planet radius for the address's planet index (1-based P bits), offline."""

    from galaxy import planet_layout_from_address

    planet = (int(packed_ua) >> 52) & 0xF
    if planet == 0:
        raise ValueError("address has no planet index")
    layout = planet_layout_from_address(int(packed_ua) & ~(0xF << 52))
    return planet_radius_for_size_class(layout[planet - 1]["type"])


def locate_building_sector_by_address(mseed: int, packed_ua: int) -> LatLong | None:
    """mSeed -> lat/long from a planet address alone (seed + radius derived)."""

    from galaxy import planet_seed

    return locate_building_sector_by_seed(
        mseed,
        planet_seed=planet_seed(packed_ua),
        planet_radius=planet_radius_from_address(packed_ua),
    )


def planet_generation_subseeds(planet_seed: int) -> tuple[int, ...]:
    """The 26 sub-seeds cGcPlanet::Generate draws from the planet seed.

    A cTkPersonalRNG is scramble-seeded from the planet seed, then 13
    iterations each store two consecutive GenSeed draws (stack entries
    0x10 apart; entry index = (0x248 - stack offset) / 0x10 in 5.97).
    """

    rng = cTkPersonalRNG()
    rng.reseed_scrambled(planet_seed)
    return tuple(rng.gen_uint64() for _ in range(PLANET_GENERATION_SUBSEED_COUNT))


def planet_voronoi_seeds(planet_seed: int) -> tuple[int, int]:
    """(VoronoiPointSeed, VoronoiSectorSeed) derived from a planet seed.

    Generate re-scramble-seeds the shared RNG from sub-seed entry 3 before the
    Voronoi setup; the placement function's first two RNG uses are
    `((s0 * 10000) >> 32) + 1` draws stored to VoronoiPointSeed then
    VoronoiSectorSeed (current +0x33dc / +0x33e0).
    """

    rng = cTkPersonalRNG()
    rng.reseed_scrambled(planet_generation_subseeds(planet_seed)[VORONOI_SUBSEED_INDEX])
    point_seed = ((rng._shuffle() * 10000) >> 32) + 1
    sector_seed = ((rng._shuffle() * 10000) >> 32) + 1
    return point_seed, sector_seed


def voronoi_point_divisions(planet_radius: float, spacing: float = DEFAULT_VORONOI_SPACING) -> float:
    """VoronoiPointDivisions = 2 * ceilf((2r / spacing) * f32(pi/6) * 0.5), in f32."""

    r = _f32(planet_radius)
    if r <= 0.0 or spacing <= 0.0:
        raise ValueError("planet_radius and spacing must be positive")
    q = _f32(_f32(r + r) / _f32(spacing))
    q = _f32(_f32(q * _F32_PI_OVER_6) * 0.5)
    c = float(math.ceil(q))
    return _f32(c + c)


def _building_grid_scale(voronoi_divisions: float) -> float:
    return _f32(_f32(voronoi_divisions) * 0.5)


def building_sector_cell_cube(
    face_index: int, i: int, j: int, *, grid_scale: float
) -> tuple[tuple[float, float, float], int]:
    """Integer lattice cell (face, u=i, v=j) -> (cell coords, sublattice index).

    Cells on the +grid_scale edge of a face belong to the neighbouring
    sublattice, exactly as the native 3x3 walk classifies its centre cell.
    """

    gsi = int(grid_scale)
    u_axis, v_axis, n_axis = FACE_U[face_index], FACE_V[face_index], FACE_NORMAL[face_index]
    cell = tuple(
        float(int(u_axis[a] * i + v_axis[a] * j + n_axis[a] * grid_scale)) for a in range(3)
    )
    if i == gsi:
        sub_index = _terrain_classify_sublattice(u_axis)
    elif j == gsi:
        sub_index = _terrain_classify_sublattice(v_axis)
    else:
        sub_index = face_index
    return cell, sub_index


def _fast_cell_sector_id(x: int, y: int, z: int, sub_index: int, salt: int) -> tuple[tuple[float, float, float], int]:
    """Enumeration fast path: integer cell -> (cube, sector_id).

    Same arithmetic as `_terrain_cell_cube` + `terrain_hash_position`; the
    hash-word inputs are small integers and so exact in f32, which lets the
    redundant roundings be skipped.
    """

    pack, unpack = _F32.pack, _U32.unpack
    words = (
        _terrain_jitter_word(float(y * 57 + x + z * 113)),
        _terrain_jitter_word(float(y * 113 + x * 57 + z)),
        _terrain_jitter_word(float(x * 113 + y + z * 57)),
    )
    u_axis, v_axis = FACE_U[sub_index], FACE_V[sub_index]
    cube = []
    for axis, base in ((0, x), (1, y), (2, z)):
        spread = u_axis[axis] + v_axis[axis]
        if spread == 0.0:
            cube.append(float(base))
            continue
        jitter = _f32(_terrain_jitter_float(words[axis]) * TERRAIN_JITTER)
        cube.append(_f32(spread * jitter + base))
    cube_t = (cube[0], cube[1], cube[2])
    return cube_t, terrain_hash_position(WorldPosition(*cube_t), salt)


def enumerate_building_sector_ids(
    *,
    voronoi_sector_seed: int,
    voronoi_divisions: float,
    faces: tuple[int, ...] | None = None,
):
    """Yield (face_index, i, j, cube, sector_id) for every building lattice cell.

    sector_id is a pure function of (integer cell, grid_scale =
    VoronoiPointDivisions * 0.5, salt = VoronoiSectorSeed); no world frame or
    radius is needed. Cells shared by two faces are yielded once.
    """

    grid_scale = _building_grid_scale(voronoi_divisions)
    gsi = int(grid_scale)
    seen: set[tuple[float, float, float, int]] = set()
    for face_index in faces if faces is not None else range(len(FACE_NORMAL)):
        for i in range(-gsi, gsi + 1):
            for j in range(-gsi, gsi + 1):
                cell, sub_index = building_sector_cell_cube(face_index, i, j, grid_scale=grid_scale)
                key = (cell[0], cell[1], cell[2], sub_index)
                if key in seen:
                    continue
                seen.add(key)
                cube, sector_id = _fast_cell_sector_id(
                    int(cell[0]), int(cell[1]), int(cell[2]), sub_index, voronoi_sector_seed
                )
                yield face_index, i, j, cube, sector_id


def building_placement_sector_record(
    position: WorldPosition | tuple[float, float, float],
    *,
    voronoi_sector_seed: int,
    planet_radius: float,
    voronoi_divisions: float,
) -> TerrainSectorRecord:
    """Sector record on the building-placement path.

    Live-captured inputs (2026-07-02): salt = VoronoiSectorSeed (uint),
    radius = full planet radius, grid_scale = VoronoiPointDivisions * 0.5.
    """

    return terrain_sector_record(
        position,
        salt=voronoi_sector_seed,
        radius=planet_radius,
        grid_scale=_building_grid_scale(voronoi_divisions),
    )


def building_sector_record_for_cell(
    face_index: int,
    i: int,
    j: int,
    *,
    voronoi_sector_seed: int,
    planet_radius: float,
    voronoi_divisions: float,
) -> TerrainSectorRecord:
    """Sector record for a lattice cell, round-tripped through the transform.

    Projects the cell's feature point onto the sphere, then runs the full
    `terrain_sector_record` search from that surface point and checks it wins
    its own cell.
    """

    grid_scale = _building_grid_scale(voronoi_divisions)
    cell, sub_index = building_sector_cell_cube(face_index, i, j, grid_scale=grid_scale)
    cube = _terrain_cell_cube(cell, sub_index)
    surface = _terrain_cube_to_surface(cube, sub_index, _f32(planet_radius), grid_scale)
    record = building_placement_sector_record(
        surface,
        voronoi_sector_seed=voronoi_sector_seed,
        planet_radius=planet_radius,
        voronoi_divisions=voronoi_divisions,
    )
    if (record.cube_position.x, record.cube_position.y, record.cube_position.z) != cube:
        raise ValueError(
            f"cell ({face_index}, {i}, {j}) surface point resolves to a different sector"
        )
    return record


def locate_building_sector_by_seed(
    mseed: int,
    *,
    planet_seed: int,
    planet_radius: float,
    spacing: float = DEFAULT_VORONOI_SPACING,
    faces: tuple[int, ...] | None = None,
) -> LatLong | None:
    """Given a genuine per-building mSeed, find its lat/long purely offline.

    mSeed IS the enumerated sector_id (mseed_equals_building_sector_id), so
    this brute-force-matches `enumerate_building_sector_ids` (itself derived
    from planet_seed alone via `planet_voronoi_seeds`/`voronoi_point_divisions`,
    no live struct reads beyond planet_seed + planet_radius) and projects the
    matching lattice cell onto the sphere. Replaces the old live
    matrix-signature heap scan (`scan_crashed_ships.find_matrix_pos`), which
    was unreliable -- see okf/tools/scan_crashed_ships.md.
    """

    _, voronoi_sector_seed = planet_voronoi_seeds(planet_seed)
    voronoi_divisions = voronoi_point_divisions(planet_radius, spacing)
    for face_index, i, j, _cube, sector_id in enumerate_building_sector_ids(
        voronoi_sector_seed=voronoi_sector_seed,
        voronoi_divisions=voronoi_divisions,
        faces=faces,
    ):
        if sector_id == mseed:
            record = building_sector_record_for_cell(
                face_index, i, j,
                voronoi_sector_seed=voronoi_sector_seed,
                planet_radius=planet_radius,
                voronoi_divisions=voronoi_divisions,
            )
            return world_position_to_lat_long(record.surface_position)
    return None



def terrain_sector_sample_order(count: int) -> tuple[int, ...]:
    """Port the `lVar21` order-buffer fill in `FUN_14115b500`."""

    if count < 0:
        raise ValueError("count must be non-negative")
    return tuple(range(int(count)))


def terrain_sector_sweep_from_samples(
    positions: list[WorldPosition | tuple[float, float, float]]
    | tuple[WorldPosition | tuple[float, float, float], ...],
    *,
    seed_basis: int,
    salt: int,
    planet_radius: float,
    grid_scale: float,
) -> TerrainSectorSweep:
    """Port the sector-record consumer side of `FUN_14115b500`.

    The native caller supplies three float arrays and a count. This helper takes
    those already-enumerated sample positions, applies the recovered
    `FUN_14115aea0` sampler path, builds the native sequential sample-order
    buffer, and exposes the per-planet hash offset used by later biome/resource
    sampling calls.
    """

    source = tuple(
        position if isinstance(position, WorldPosition) else WorldPosition(*position)
        for position in positions
    )
    return TerrainSectorSweep(
        source_positions=source,
        sector_records=tuple(
            terrain_sampler_sector_records(
                source,
                salt=salt,
                planet_radius=planet_radius,
                grid_scale=grid_scale,
            )
        ),
        sample_order=terrain_sector_sample_order(len(source)),
        region_seed_offset=terrain_region_seed_offset(seed_basis),
    )


def terrain_grid_map_position(
    grid_position: tuple[float, float, float],
    descriptor: TerrainSampleGridDescriptor,
) -> WorldPosition:
    """Port `FUN_14115df30` grid-coordinate -> planet-surface position math."""

    gx, gy, gz = grid_position
    bx, by, bz, origin = (
        descriptor.basis_x,
        descriptor.basis_y,
        descriptor.basis_z,
        descriptor.origin,
    )
    p = (
        gx * bx[0] + gy * by[0] + gz * bz[0] + origin[0],
        gx * bx[1] + gy * by[1] + gz * bz[1] + origin[1],
        gx * bx[2] + gy * by[2] + gz * bz[2] + origin[2],
        gx * bx[3] + gy * by[3] + gz * bz[3] + origin[3] + 1.0,
    )
    normal = descriptor.face_normal
    plane_distance = _dot3(p[:3], normal[:3]) - descriptor.radius
    p = (
        p[0] - plane_distance * normal[0],
        p[1] - plane_distance * normal[1],
        p[2] - plane_distance * normal[2],
        p[3] - plane_distance * normal[3],
    )
    normal_dot = _dot3(p[:3], normal[:3])
    if normal_dot != 0.0:
        inv = 1.0 / normal_dot
        p = (p[0] * inv, p[1] * inv, p[2] * inv, p[3] * inv)

    ax, ay, az = abs(normal[0]), abs(normal[1]), abs(normal[2])
    if ax >= ay and ax >= az:
        tangent_len_sq = p[1] * p[1] + p[2] * p[2]
    elif ay >= ax and ay >= az:
        tangent_len_sq = p[0] * p[0] + p[2] * p[2]
    else:
        tangent_len_sq = p[0] * p[0] + p[1] * p[1]

    surface_radius = descriptor.radius + plane_distance
    scale = 1.0 / math.sqrt(tangent_len_sq + 1.0)
    candidate = (
        scale * p[0] * normal_dot,
        scale * p[1] * normal_dot,
        scale * p[2] * normal_dot,
    )
    length = _length3(candidate)
    if length == 0.0:
        return WorldPosition(0.0, 0.0, 0.0, 0.0)
    final_scale = surface_radius / length
    return WorldPosition(
        candidate[0] * final_scale,
        candidate[1] * final_scale,
        candidate[2] * final_scale,
        scale * p[3] * normal_dot * surface_radius,
    )


def terrain_sample_grid_positions(
    descriptor: TerrainSampleGridDescriptor,
) -> tuple[WorldPosition, ...]:
    """Port the sample-array fill loop in `FUN_14117fbb0`."""

    if descriptor.x_count < 0 or descriptor.y_count < 0:
        raise ValueError("grid counts must be non-negative")
    positions: list[WorldPosition] = []
    for y in range(descriptor.y_count):
        y_coord = (descriptor.y_start_index + y) * descriptor.y_step
        for x in range(descriptor.x_count):
            x_coord = (descriptor.x_start_index + x) * descriptor.x_step
            positions.append(
                terrain_grid_map_position((y_coord, 0.0, x_coord), descriptor)
            )
    return tuple(positions)


def terrain_sector_sweep_from_grid(
    descriptor: TerrainSampleGridDescriptor,
    *,
    seed_basis: int,
    salt: int,
    grid_scale: float,
) -> TerrainSectorSweep:
    """Generate the `FUN_14117fbb0` samples, then consume them as `FUN_14115b500`."""

    return terrain_sector_sweep_from_samples(
        terrain_sample_grid_positions(descriptor),
        seed_basis=seed_basis,
        salt=salt,
        planet_radius=descriptor.radius * 2.0,
        grid_scale=grid_scale,
    )


def terrain_cube_face_grid_descriptor(
    face_index: int,
    *,
    x_count: int,
    y_count: int,
    step: float,
    radius: float,
    x_start_index: int = 0,
    y_start_index: int = 0,
) -> TerrainSampleGridDescriptor:
    """Build a cube-face sample grid descriptor for descriptor-fed enumeration.

    This is the explicit-input version of the `FUN_14117fbb0` sample-grid path:
    callers provide the face, integer bounds, step, and radius that the native
    terrain object would normally carry. It does not derive those fields from a
    planet seed; it makes captured/template-backed sector sweeps repeatable.
    """

    if not 0 <= int(face_index) < len(FACE_NORMAL):
        raise ValueError("face_index must be in range 0..5")
    if x_count < 0 or y_count < 0:
        raise ValueError("grid counts must be non-negative")
    if step <= 0.0:
        raise ValueError("step must be positive")
    if radius <= 0.0:
        raise ValueError("radius must be positive")

    face = int(face_index)
    normal = FACE_NORMAL[face]
    # terrain_sample_grid_positions passes (y_coord, 0, x_coord). Bind rows to
    # the face V axis and columns to the face U axis to keep x/y grid bounds
    # intuitive to the caller.
    basis_x = FACE_V[face]
    basis_z = FACE_U[face]
    return TerrainSampleGridDescriptor(
        x_count=int(x_count),
        y_count=int(y_count),
        x_step=float(step),
        y_step=float(step),
        radius=float(radius),
        basis_x=(basis_x[0], basis_x[1], basis_x[2], 0.0),
        basis_y=(0.0, 0.0, 0.0, 0.0),
        basis_z=(basis_z[0], basis_z[1], basis_z[2], 0.0),
        origin=(
            normal[0] * radius,
            normal[1] * radius,
            normal[2] * radius,
            0.0,
        ),
        face_normal=(normal[0], normal[1], normal[2], 0.0),
        x_start_index=int(x_start_index),
        y_start_index=int(y_start_index),
    )


def terrain_cube_face_grid_descriptors(
    *,
    x_count: int,
    y_count: int,
    step: float,
    radius: float,
    faces: tuple[int, ...] | list[int] = (0, 1, 2, 3, 4, 5),
    x_start_index: int = 0,
    y_start_index: int = 0,
) -> tuple[TerrainSampleGridDescriptor, ...]:
    """Build one sample-grid descriptor per requested cube face."""

    return tuple(
        terrain_cube_face_grid_descriptor(
            face,
            x_count=x_count,
            y_count=y_count,
            step=step,
            radius=radius,
            x_start_index=x_start_index,
            y_start_index=y_start_index,
        )
        for face in faces
    )


def terrain_sector_sweep_from_cube_face_grids(
    *,
    x_count: int,
    y_count: int,
    step: float,
    radius: float,
    seed_basis: int,
    salt: int,
    grid_scale: float,
    faces: tuple[int, ...] | list[int] = (0, 1, 2, 3, 4, 5),
    x_start_index: int = 0,
    y_start_index: int = 0,
) -> TerrainSectorSweep:
    """Enumerate sector records across arbitrary cube-face grid windows.

    This composes the ported grid mapper, sampler jitter, sector transform, and
    sweep consumer. It is intentionally descriptor-fed: complete address-only
    planet enumeration still needs the terrain generator to provide the native
    grid windows and template seed/salt.
    """

    positions: list[WorldPosition] = []
    for descriptor in terrain_cube_face_grid_descriptors(
        x_count=x_count,
        y_count=y_count,
        step=step,
        radius=radius,
        faces=faces,
        x_start_index=x_start_index,
        y_start_index=y_start_index,
    ):
        positions.extend(terrain_sample_grid_positions(descriptor))
    return terrain_sector_sweep_from_samples(
        tuple(positions),
        seed_basis=seed_basis,
        salt=salt,
        planet_radius=radius * 2.0,
        grid_scale=grid_scale,
    )


def primary_sector_loop_from_cube_face_grids(
    placement_table: list[PlacementTableCell] | tuple[PlacementTableCell, ...],
    *,
    x_count: int,
    y_count: int,
    step: float,
    radius: float,
    seed_basis: int,
    salt: int,
    grid_scale: float,
    faces: tuple[int, ...] | list[int] = (0, 1, 2, 3, 4, 5),
    x_start_index: int = 0,
    y_start_index: int = 0,
    scene_code_by_building_index: dict[int, str] | None = None,
) -> tuple[list[GeneratedBuildingParams], list[SectorPlacement]]:
    """Run primary building selection for an arbitrary cube-face sector sweep."""

    sweep = terrain_sector_sweep_from_cube_face_grids(
        x_count=x_count,
        y_count=y_count,
        step=step,
        radius=radius,
        seed_basis=seed_basis,
        salt=salt,
        grid_scale=grid_scale,
        faces=faces,
        x_start_index=x_start_index,
        y_start_index=y_start_index,
    )
    return primary_sector_loop_from_sweep(
        sweep,
        placement_table,
        scene_code_by_building_index=scene_code_by_building_index,
    )


def crash_prediction_status() -> CrashSitePredictionStatus:
    """Current offline Track-B capability status."""

    return CrashSitePredictionStatus()


def _same_position(a: WorldPosition, b: WorldPosition) -> bool:
    return a.x == b.x and a.y == b.y and a.z == b.z and a.w == b.w


def generated_params_equal_for_dedupe(
    a: GeneratedBuildingParams,
    b: GeneratedBuildingParams,
) -> bool:
    """Port the semantic duplicate test in FUN_141188ac0.

    The binary checks sector/input identity first, then walks all 41 slots. For
    slots whose building index is non-negative it also compares the slot position
    and seed payload. Float comparison is exact, matching the decompiled `==`.
    """

    a = a.normalized()
    b = b.normalized()
    if not _same_position(a.input_position, b.input_position):
        return False
    if a.sector_id != b.sector_id:
        return False
    for i in range(MAX_ADD_BUILDING_PARAMS):
        if a.building_indices[i] != b.building_indices[i]:
            return False
        if a.building_indices[i] >= 0:
            if not _same_position(a.positions[i], b.positions[i]):
                return False
            if a.seeds[i] != b.seeds[i]:
                return False
            if a.initial_settlement_flags[i] != b.initial_settlement_flags[i]:
                return False
    return True


def append_generated_params_dedup(
    records: list[GeneratedBuildingParams],
    candidate: GeneratedBuildingParams,
) -> bool:
    """Append `candidate` unless it already exists, as FUN_141188ac0 does.

    Returns True when the candidate was appended.
    """

    candidate = candidate.normalized()
    for existing in records:
        if generated_params_equal_for_dedupe(existing, candidate):
            return False
    records.append(candidate)
    return True


def grouped_building_tangent_frame(
    center_position: WorldPosition,
    direction_hint: WorldPosition | None = None,
) -> tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]:
    """Return right/up/forward axes for descriptor-fed grouped offsets.

    `FUN_1414d6820` builds an orthonormal frame around the primary building before
    scattering the grouped slots. The primary position supplies local planet-up;
    the primary direction is projected into the tangent plane as the forward
    hint. If the hint is radial or absent, a deterministic tangent fallback keeps
    fixture replay stable.
    """

    up = _normalize3(_position3(center_position))
    forward = None
    if direction_hint is not None:
        raw = _position3(direction_hint)
        projected = _sub3(raw, _mul3(up, _dot3(raw, up)))
        if _length3(projected) > 1e-12:
            forward = _normalize3(projected)
    if forward is None:
        forward = _fallback_tangent(up)
    right = _normalize3(_cross3(forward, up))
    forward = _normalize3(_cross3(up, right))
    return right, up, forward


def _transform_grouped_vector(
    local: tuple[float, float, float],
    frame: tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]],
) -> tuple[float, float, float]:
    right, up, forward = frame
    return (
        local[0] * right[0] + local[1] * up[0] + local[2] * forward[0],
        local[0] * right[1] + local[1] * up[1] + local[2] * forward[1],
        local[0] * right[2] + local[1] * up[2] + local[2] * forward[2],
    )


def apply_grouped_building_offsets(
    params: GeneratedBuildingParams,
    offsets: list[GroupedBuildingOffset] | tuple[GroupedBuildingOffset, ...],
) -> GeneratedBuildingParams:
    """Apply descriptor/capture-supplied grouped offsets to generated params.

    This ports the evidence-backed, reusable part of `FUN_1414d6820`: after the
    primary selector has emitted extra grouped seeds and building indices, slot
    transforms are written into the 41-entry positions/directions/distances
    arrays. The harder native step -- deriving grouped layout resources from the
    building table -- remains separate and must be supplied by fixtures/captures.
    """

    out = params.normalized()
    positions = list(out.positions)
    directions = list(out.directions)
    distances = list(out.distances)
    seeds = list(out.seeds)
    building_indices = list(out.building_indices)
    flags = list(out.initial_settlement_flags)

    center = positions[0]
    hint = directions[0] if directions else None
    frame = grouped_building_tangent_frame(center, hint)
    center_tuple = _position3(center)
    for offset in offsets:
        slot = int(offset.slot_index)
        if not 0 <= slot < MAX_ADD_BUILDING_PARAMS:
            raise ValueError("grouped slot index out of range")
        world_delta = _transform_grouped_vector(tuple(offset.local_offset), frame)
        world = _add3(center_tuple, world_delta)
        positions[slot] = WorldPosition(world[0], world[1], world[2], center.w)

        if offset.local_direction is not None:
            direction = _normalize3(_transform_grouped_vector(tuple(offset.local_direction), frame))
        elif _length3(world_delta) > 1e-12:
            direction = _normalize3(world_delta)
        else:
            direction = frame[1]
        directions[slot] = WorldPosition(direction[0], direction[1], direction[2], 0.0)
        distances[slot] = (
            float(offset.distance)
            if offset.distance is not None
            else _length3(world_delta)
        )
        if offset.seed is not None:
            seeds[slot] = int(offset.seed) & MASK64
        if offset.building_index is not None:
            building_indices[slot] = int(offset.building_index)
        flags[slot] = bool(offset.initial_settlement)

    return GeneratedBuildingParams(
        input_position=out.input_position,
        center_position=out.center_position,
        sector_id=out.sector_id,
        positions=tuple(positions),
        directions=tuple(directions),
        distances=tuple(distances),
        seeds=tuple(seeds),
        building_indices=tuple(building_indices),
        initial_settlement_flags=tuple(flags),
    ).normalized()


def crash_sites_from_generated_params(
    records: list[GeneratedBuildingParams] | tuple[GeneratedBuildingParams, ...],
    building_records: list[dict] | tuple[dict, ...] | dict[int, dict],
) -> list[CrashSite]:
    """Extract crash-site count/type/location rows from generated params.

    `building_records` should map `mpaiBuildingIndices[n]` to a record containing
    `building_class` and/or `scene_paths`; for runtime captures, build that map
    from the planet's cGcBuildingSpawnData rows.
    """

    if isinstance(building_records, dict):
        by_index = building_records
    else:
        by_index = {i: record for i, record in enumerate(building_records)}
    out: list[CrashSite] = []
    for params_index, params in enumerate(records):
        params = params.normalized()
        for slot_index, building_index in enumerate(params.building_indices):
            if building_index < 0:
                continue
            record = by_index.get(building_index)
            if not record:
                continue
            crash_type = classify_crash_building_record(record)
            if not crash_type:
                continue
            position = params.positions[slot_index]
            out.append(
                CrashSite(
                    params_index=params_index,
                    slot_index=slot_index,
                    building_index=building_index,
                    crash_type=crash_type,
                    seed=params.seeds[slot_index],
                    position=position,
                    lat_long=world_position_to_lat_long(position),
                )
            )
    return out


# Slot roll in FUN_1414d5d10 (5.97, objdump 0x1414d5daf) == current build
# 0x1416355xx: `(float)(double(s0) * N) + 0.0f`, then `* 999.0f` and cvttss2si.
# N is the double 2^-32 + 2^-64 (5.97 DAT_1448683a0, current 0x144bf46c8);
# 999.0f is 5.97 DAT_144869f64 / current 0x144bf62f8.
SLOT_ROLL_NORMALIZER = 2.0 ** -32 + 2.0 ** -64
SLOT_ROLL_SCALE = 999.0
SLOT_ROLL_TABLE_SIZE = 1000


def slot_roll_unit_float(word: int) -> float:
    """Native f32 unit float from a shuffle word (double multiply, cvtpd2ps, +0.0f)."""

    return _f32(_f32(float(int(word) & MASK32) * SLOT_ROLL_NORMALIZER) + 0.0)


def slot_roll_index(word: int) -> int:
    """Native planet placement-table index in [0, 999] from a shuffle word."""

    return int(_f32(slot_roll_unit_float(word) * SLOT_ROLL_SCALE))


def select_primary_building_for_sector(
    rng: DecoratorRNG | int | cTkSeed | tuple[int, int],
    placement_table: list[PlacementTableCell] | tuple[PlacementTableCell, ...],
    *,
    sector_seed: int,
    scene_code_by_building_index: dict[int, str] | None = None,
) -> PlacementSelection:
    """Port the primary selection/rejection part of FUN_1414d5d10.

    This is the deterministic core that chooses a building index from the
    ten-cell placement table and emits the first `mpaSeeds` value. It intentionally
    stops before FUN_1414d6820, whose grouped-building spatial adjustment remains
    a separate port target.
    """

    state = rng if isinstance(rng, DecoratorRNG) else DecoratorRNG(rng)
    if len(placement_table) != SLOT_ROLL_TABLE_SIZE:
        raise ValueError(
            f"placement_table must be the native {SLOT_ROLL_TABLE_SIZE}-entry planet table"
        )

    slot = slot_roll_index(state.shuffle())
    probability_roll = slot_roll_unit_float(state.shuffle())
    cell = placement_table[slot]

    if not cell.enabled:
        return PlacementSelection(
            table_slot=slot,
            building_index=cell.building_index,
            seed=int(sector_seed) & MASK64,
            accepted=False,
            reject_reason="disabled-cell",
            rng_state=state.state,
            probability_roll=probability_roll,
        )
    if cell.probability <= probability_roll:
        return PlacementSelection(
            table_slot=slot,
            building_index=cell.building_index,
            seed=int(sector_seed) & MASK64,
            accepted=False,
            reject_reason="probability",
            rng_state=state.state,
            probability_roll=probability_roll,
        )
    if cell.building_index == -1:
        return PlacementSelection(
            table_slot=slot,
            building_index=cell.building_index,
            seed=int(sector_seed) & MASK64,
            accepted=False,
            reject_reason="invalid-building-index",
            rng_state=state.state,
            probability_roll=probability_roll,
        )
    if cell.building_index == -1:
        return PlacementSelection(
            table_slot=slot,
            building_index=cell.building_index,
            seed=int(sector_seed) & MASK64,
            accepted=False,
            reject_reason="invalid-building-index",
            rng_state=state.state,
            probability_roll=probability_roll,
        )

    if scene_code_by_building_index:
        scene_code = scene_code_by_building_index.get(cell.building_index)
        if scene_code in ("$", "9"):
            return PlacementSelection(
                table_slot=slot,
                building_index=cell.building_index,
                seed=int(sector_seed) & MASK64,
                accepted=False,
                reject_reason=f"scene-code-{scene_code}",
                rng_state=state.state,
                probability_roll=probability_roll,
            )

    return PlacementSelection(
        table_slot=slot,
        building_index=cell.building_index,
        seed=int(sector_seed) & MASK64,
        accepted=True,
        rng_state=state.state,
        probability_roll=probability_roll,
    )


def sector_selector_rng_seed(sector_id: int) -> int:
    """Port the `local_918[0]` seed mix before `FUN_1414d5d10`.

    `FUN_141183140` derives this from the 64-bit terrain sector id immediately
    before invoking the placement selector.
    """

    sid = int(sector_id) & MASK64
    low = sid & MASK32
    high = (sid >> 32) & MASK32
    rotated = ((low >> 16) | (low << 16)) & MASK32
    low_nonzero = low + (1 if low == 0 else 0)
    return u64(low_nonzero * 0x5A76F899 + (rotated ^ high ^ low))


def place_primary_building_for_sector(
    sector_record: TerrainSectorRecord,
    placement_table: list[PlacementTableCell] | tuple[PlacementTableCell, ...],
    *,
    sample_index: int = 0,
    scene_code_by_building_index: dict[int, str] | None = None,
) -> SectorPlacement:
    """Bridge `FUN_141183140` sector records into `FUN_1414d5d10`.

    This ports the primary, ungrouped placement path. Grouped offsets from
    `FUN_1414d6820` remain a separate step, so accepted rows contain slot 0 only.
    """

    rng_seed = sector_selector_rng_seed(sector_record.sector_id)
    selection = select_primary_building_for_sector(
        rng_seed,
        placement_table,
        sector_seed=sector_record.sector_id,
        scene_code_by_building_index=scene_code_by_building_index,
    )
    params = None
    if selection.accepted:
        params = GeneratedBuildingParams(
            input_position=sector_record.surface_position,
            center_position=sector_record.surface_position,
            sector_id=sector_record.sector_id,
            positions=(sector_record.surface_position,),
            directions=(sector_record.face_normal,),
            distances=(sector_record.distance,),
            seeds=(selection.seed,),
            building_indices=(selection.building_index,),
        ).normalized()
    return SectorPlacement(
        sample_index=sample_index,
        sector_record=sector_record,
        rng_seed=rng_seed,
        selection=selection,
        generated_params=params,
    )


def primary_sector_loop_from_sweep(
    sweep: TerrainSectorSweep,
    placement_table: list[PlacementTableCell] | tuple[PlacementTableCell, ...],
    *,
    scene_code_by_building_index: dict[int, str] | None = None,
) -> tuple[list[GeneratedBuildingParams], list[SectorPlacement]]:
    """Port the primary `FUN_141183140` loop over a prepared sector sweep."""

    records: list[GeneratedBuildingParams] = []
    placements: list[SectorPlacement] = []
    for sample_index in sweep.sample_order:
        sector_record = sweep.sector_records[sample_index]
        placement = place_primary_building_for_sector(
            sector_record,
            placement_table,
            sample_index=sample_index,
            scene_code_by_building_index=scene_code_by_building_index,
        )
        placements.append(placement)
        if placement.generated_params is not None:
            append_generated_params_dedup(records, placement.generated_params)
    return records, placements


@dataclass(frozen=True)
class PlanetaryBuildingRestrictions:
    """GcPlanetaryBuildingRestrictions at cGcBuildingDefinitionData+0x94."""

    requires_corrupt_sentinels: bool = False
    requires_relic_world: bool = False
    requires_scrap_world: bool = False
    requires_water: bool = False


@dataclass(frozen=True)
class BuildingDefinitionData:
    """Runtime cGcBuildingDefinitionData fields used by FUN_1414db6d0.

    The in-memory structure is 0xa0 bytes. The raw MBIN body carries the same
    schema but contains embedded list payloads, so this model represents the
    already-materialized runtime row consumed by the generator.
    """

    density: tuple[float, ...] = ()
    flatten_type: int = 0       # +0x70 FlattenType (NOT used by the count gates)
    water_placement: int = 0    # +0x74 WaterPlacement; ==3 is the no-water gate
    num_models_to_generate: int = 0
    num_overrides_to_generate: int = 0
    num_overrides_to_generate_waterworlds: int = 0
    restrictions: PlanetaryBuildingRestrictions = PlanetaryBuildingRestrictions()
    enabled_when_planet_has_no_npcs: bool = False
    gives_shelter: bool = False
    ignore_particles_in_aabb: bool = False


@dataclass(frozen=True)
class TerrainAcceptanceSpawnRow:
    """Fields read from one cGcBuildingSpawnData row by FUN_1414d6680.

    The native row stride is 0xe0. The terrain acceptance gate reads only:
      +0x9c int32  water/placement mode
      +0xb4 float  maximum accepted terrain height
      +0xbc float  minimum accepted terrain height
    """

    placement_mode: int
    max_height: float
    min_height: float


CRASH_SCENE_MARKERS = (
    ("DISTRESSSIGNAL", "DISTRESSSIGNAL"),
    ("NPCDISTRESS", "NPCDISTRESS"),
    ("CRASHEDFREIGHTER", "CRASHEDFREIGHTER"),
    ("CRASHSITE", "CRASHSITE"),
)


def _density_at(definition: BuildingDefinitionData, index: int) -> float:
    if index < 0 or index >= len(definition.density):
        return 0.0
    return definition.density[index]


def building_cell_allowed(
    definition: BuildingDefinitionData,
    *,
    has_corrupt_sentinels: bool = False,
    is_relic_world: bool = False,
    is_scrap_world: bool = False,
    has_water: bool = False,
) -> bool:
    """Port of FUN_14150deb0's planet restriction predicate."""

    r = definition.restrictions
    if r.requires_corrupt_sentinels and not has_corrupt_sentinels:
        return False
    if r.requires_water and not has_water:
        return False
    if r.requires_relic_world and not is_relic_world:
        return False
    if r.requires_scrap_world and not is_scrap_world:
        return False
    return True


def building_definition_emits(
    definition: BuildingDefinitionData,
    building_index: int,
    probability: float,
    planet_building_type: int,
    generation_mode: int,
    density_index: int,
    *,
    planet_has_no_npcs_override: bool = False,
    used_in_cluster: bool = False,
) -> bool:
    """Faithful port of FUN_1414fae20's boolean return.

    Whether a building definition emits its NumModels for the current region cell.

    Structure (decompile, re-verified 2026-06-28 against the live Korvax counts):
        C1a  = (!EnabledWhenNoNPCs && !no_npcs) || Density[density_index] <= 0
        C3   = generation_mode == 7 || NumModels < 1
        COND = (C1a && !mabUsedInCluster[cell]) || C3       # OR, not AND
        not_special = cell not in {2,7,21}  (bitmask 0x200084, cell <= 0x15)
        emit = !(COND && not_special)
               || (COND && not_special && inner_override_nonzero)

    NOTES:
    - `probability` is the planet WATER LEVEL (the decompiler mislabels the float
      register; the engine tests `0 < water` and `water != sentinels`).
    - `used_in_cluster` = mabUsedInCluster[building_index], marked from the building
      table's ClusterLayouts membership list (table+0xfc00) at generation start.
      FUN_1414fae20 tests this byte for zero, so missing runtime membership makes
      cluster cells look unused and suppresses their model contribution.
    """

    enabled = definition.enabled_when_planet_has_no_npcs
    density = _density_at(definition, density_index)
    c1a = (not enabled and not planet_has_no_npcs_override) or density <= 0.0
    c3 = generation_mode == 7 or definition.num_models_to_generate < 1
    cond = (c1a and not used_in_cluster) or c3
    not_special = not (
        building_index <= 0x15 and ((0x200084 >> (building_index & 0x1F)) & 1) != 0
    )

    if cond and not_special:
        water_present = probability > 0.0 and probability not in WATER_LEVEL_SENTINELS
        if (enabled or planet_has_no_npcs_override) and (
            water_present or definition.water_placement != 3
        ):
            count = definition.num_overrides_to_generate_waterworlds
            if count < 0 or planet_building_type != 0xE:
                count = definition.num_overrides_to_generate
            if count != 0:
                return True
        return False

    return True


# DAT_144c5e998 / DAT_144c5e9a0 water-level sentinels compared against the
# planet water level in FUN_1414db6d0 / FUN_1414fae20. Assumed 1.0 / 100.0 (same
# assumption already used in building_definition_emits); pin exact values via a
# .rdata read if a count mismatch traces back here.
WATER_LEVEL_SENTINELS = (1.0, 100.0)

# Number of region grid cells iterated by FUN_1414db6d0 (the 0x3f loop). Each
# cell index maps 1:1 to a GcBuildingDefinitionData row (stride 0xa0).
REGION_CELL_COUNT = 0x3F

# Live Korvax target (2026-06-28): normal planet types 0/1/3 use the full 63-cell
# cluster-active mask except cells 36 and 45. Those two cells contribute the
# uniform +7 residual when treated as active. Sparse planet_type=6 uses the
# captured ClusterLayouts mask from cluster_membership_runtime.json.
NORMAL_REGION_CLUSTER_CELLS = frozenset(set(range(REGION_CELL_COUNT)) - {36, 45})
SPARSE_REGION_CLUSTER_PLANET_TYPES = frozenset({6})

# Scene-code cells that receive an ADDITIONAL count contribution in the second
# pass (FUN_1414db6d0 lines 138-187): switch cases 0x24-0x32 and 0x39-0x3b, with
# the 0x24 ('$') and 0x39 ('9') scene-code sentinels rejected.
SCENE_CODE_CELLS = tuple(
    c for c in (*range(0x24, 0x33), 0x39, 0x3A, 0x3B) if c not in (0x24, 0x39)
)
# The second pass uses a fixed generation_mode of 8 for the emission predicate.
SCENE_CODE_GENERATION_MODE = 8


@dataclass(frozen=True)
class PlanetPlacementContext:
    """Per-planet inputs FUN_1414db6d0 reads from cGcPlanet (param_5) + params.

    Field provenance (cGcPlanet offsets / call params), for when these are wired
    from offline planet generation or a live capture:
      planet_type                 = *(planet+0x3238)   (0xE == waterworld)
      relic_gate_value            = *(planet+0x323c)   (count pass: relic-ish gate
                                    is_relic = not(planet_type==7 or this != 3))
      water_level                 = *(planet+0x30f8)
      has_corrupt_sentinels       = *(planet+0x344c + race*0x18) == 3
      is_scrap_world              = *(planet+0x3a4e)   (byte flag)
      generation_mode             = param_2            (the `!= 7` gate)
      density_index               = param_3            (selects density[] slot)
      planet_has_no_npcs_override = param_7
    """

    planet_type: int
    relic_gate_value: int
    water_level: float
    has_corrupt_sentinels: bool = False
    is_scrap_world: bool = False
    generation_mode: int = 0
    density_index: int = 0
    planet_has_no_npcs_override: bool = False


# 1/2^32 — the DAT_1448683a0 normaliser turning a 32-bit RNG draw into [0,1).
RNG_NORMALISE = 1.0 / (1 << 32)


def region_table_index_clamp(
    counts: list[int] | tuple[int, ...],
    pointers_non_null: list[bool] | tuple[bool, ...],
    region: int,
    requested_index: int,
) -> int:
    """Port FUN_140233ce0: clamp/repair a region-table index.

    Returns `requested_index` if it is in range and its table slot is non-null;
    otherwise the first non-null slot; otherwise 0. `counts[region]` is the table
    length and `pointers_non_null[region][i]` whether slot i is populated
    (the engine reads generator+(region+9)*0x10 and generator+0x8c+region*0x10).
    """

    count = counts[region]
    slots = pointers_non_null[region]
    if 0 <= requested_index < count and slots[requested_index]:
        return requested_index
    for i in range(count):
        if slots[i]:
            return i
    return 0


def weighted_attribute_index(
    weights: list[float] | tuple[float, ...],
    rng: cTkPersonalRNG,
) -> int:
    """Port the cumulative-weight attribute pick in FUN_141556110.

    Planet attributes (e.g. cGcPlanet+0x344c race/corrupt, +0x3458) are chosen by
    one PersonalRNG step turned into a [0, sum(weights)) threshold, then bracketed
    against the cumulative weights:
        threshold = sum(weights) * (rng_draw / 2^32)
        return first i where  cum_i <= threshold < cum_i + weights[i]
    The same bounded weighted-roll shape recurs for the other attribute fields;
    the per-field 4-element weight tables come from the planet/solar generator
    data (generator+0x50 / +0x80; candidate source gcsolargenerationglobals).
    """

    rng._shuffle()
    threshold = sum(weights) * ((rng.s0 & MASK32) * RNG_NORMALISE)
    cumulative = 0.0
    for i, w in enumerate(weights):
        if cumulative <= threshold < cumulative + w:
            return i
        cumulative += w
    return 0


def region_building_count(
    building_defs: list[BuildingDefinitionData] | tuple[BuildingDefinitionData, ...],
    ctx: PlanetPlacementContext,
    *,
    scene_code_pass: bool = True,
    used_in_cluster_cells: set[int] | frozenset[int] | None = None,
) -> tuple[int, list[int]]:
    """Port the FUN_1414db6d0 first pass (lines 67-137): total building count.

    For each of the 63 region cells (== building-definition rows) it applies the
    cell-allowed predicate (FUN_14150deb0) and accumulates the per-cell emit
    count: an override count (waterworld vs normal) gated by EnabledWhenNoNPCs /
    WaterPlacement, plus NumModels when the emission predicate (FUN_1414fae20)
    passes and generation_mode != 7. Returns (total, per_cell_counts).

    `total` is the size FUN_1414db6d0 allocates for the cGcPlanet+0x32b8
    cGcBuildingSpawnData array -> validate against live array sizes.

    `used_in_cluster_cells` is the set of cell indices marked in mabUsedInCluster
    (from the building table's ClusterLayouts membership, table+0xfc00). It is the
    runtime data needed for FUN_1414fae20's emit predicate to be exact; when None
    (offline default) cluster cells are treated as not-in-cluster, which over-counts
    cluster cells slightly (the documented residual). Supply it from a live capture
    for an exact count.
    """

    if used_in_cluster_cells is None:
        captured_cluster_cells = load_cluster_membership()
        if captured_cluster_cells is not None and ctx.planet_type in SPARSE_REGION_CLUSTER_PLANET_TYPES:
            used_in_cluster_cells = captured_cluster_cells
        elif captured_cluster_cells is not None:
            used_in_cluster_cells = NORMAL_REGION_CLUSTER_CELLS
    cluster_cells = used_in_cluster_cells or frozenset()
    is_relic = not (ctx.planet_type == 7 or ctx.relic_gate_value != 3)
    has_water = ctx.water_level > 0.0
    water_is_sentinel = ctx.water_level <= 0.0 or ctx.water_level in WATER_LEVEL_SENTINELS

    total = 0
    per_cell: list[int] = []
    for cell, d in enumerate(building_defs[:REGION_CELL_COUNT]):
        if not building_cell_allowed(
            d,
            has_corrupt_sentinels=ctx.has_corrupt_sentinels,
            is_relic_world=is_relic,
            is_scrap_world=ctx.is_scrap_world,
            has_water=has_water,
        ):
            per_cell.append(0)
            continue

        # iVar22: override count (lines 92-102). +0x74 (flatten_type) == 3 is the
        # "no-water placement" gate; EnabledWhenNoNPCs / param_7 the NPC gate.
        if (
            (not d.enabled_when_planet_has_no_npcs and not ctx.planet_has_no_npcs_override)
            or (water_is_sentinel and d.water_placement == 3)
        ):
            count = 0
        else:
            count = d.num_overrides_to_generate_waterworlds
            if count < 0 or ctx.planet_type != 0xE:
                count = d.num_overrides_to_generate

        if building_definition_emits(
            d,
            cell,
            ctx.water_level,
            ctx.planet_type,
            ctx.generation_mode,
            ctx.density_index,
            planet_has_no_npcs_override=ctx.planet_has_no_npcs_override,
            used_in_cluster=cell in cluster_cells,
        ) and ctx.generation_mode != 7:
            count += d.num_models_to_generate

        total += count
        per_cell.append(count)

    # Second pass (lines 138-187): scene-code cells get an extra contribution.
    # Gated in-engine by a global condition (assumed active for a normal loaded
    # planet); generation_mode is hardcoded to 8 and there is no `!= 7` gate on
    # the NumModels add.
    if scene_code_pass:
        for cell in SCENE_CODE_CELLS:
            if cell >= len(building_defs):
                continue
            d = building_defs[cell]
            if (
                (not d.enabled_when_planet_has_no_npcs and not ctx.planet_has_no_npcs_override)
                or (water_is_sentinel and d.water_placement == 3)
            ):
                count = 0
            else:
                count = d.num_overrides_to_generate_waterworlds
                if count < 0 or ctx.planet_type != 0xE:
                    count = d.num_overrides_to_generate
            if building_definition_emits(
                d,
                cell,
                ctx.water_level,
                ctx.planet_type,
                SCENE_CODE_GENERATION_MODE,
                ctx.density_index,
                planet_has_no_npcs_override=ctx.planet_has_no_npcs_override,
                used_in_cluster=cell in cluster_cells,
            ):
                count += d.num_models_to_generate
            total += count
            per_cell[cell] += count

    return total, per_cell


# Placement-table size per cell (FUN_1414db6d0 inner loop runs to iVar4 < 10).
PLACEMENT_TABLE_SIZE = 10

# "Guaranteed" slot probability, DAT_144869904 -- live-confirmed 2026-07-03
# (placement_table_live_20260703.json::globals.DAT_144869904_guaranteed_prob)
# to be exactly 1.0, not an unbounded sentinel: every written slot (including
# disabled/default ones) carries probability 1.0 except the single boundary
# slot of a sub-1.0 density, which carries frac(density) instead.
GUARANTEED_PROBABILITY = 1.0

# FUN_1414d6680 terrain acceptance thresholds, pinned from NMS.exe .rdata
# 2026-07-04:
#   DAT_144869c88 = 5.0
#   DAT_144869d98 = 35.0
#   DAT_144869dd8 = 60.0
TERRAIN_ACCEPT_WATER_SURFACE_WINDOW = 5.0
TERRAIN_ACCEPT_UNDERWATER_MODE3_DEPTH = 35.0
TERRAIN_ACCEPT_DEEP_REJECT_DEPTH = 60.0


def terrain_acceptance_gate_1414d6680(
    slope_value: float,
    terrain_height: float,
    water_level: float,
    spawn_row: TerrainAcceptanceSpawnRow,
    *,
    holder_force_accept: bool = False,
) -> bool:
    """Port FUN_1414d6680's slope/water/height-band accept predicate.

    Objdump-pinned ABI (2026-07-04): xmm0 is the normal/slope-derived value
    returned by FUN_14115c4d0, xmm1 is terrain height, xmm2 is planet water
    level, r9 is the spawn-data holder at planet+0x3258, and [rsp+0x28] is the
    cGcBuildingSpawnData row index. This helper takes the dereferenced row
    fields directly so it can be used by both live-capture validators and the
    eventual FUN_1414d58a0 wrapper.
    """

    shallow_water_window = (
        water_level > 0.0
        and terrain_height < water_level + TERRAIN_ACCEPT_WATER_SURFACE_WINDOW
    )

    if holder_force_accept:
        water_mode_ok = True
    elif spawn_row.placement_mode == 3:
        water_mode_ok = (
            shallow_water_window
            and terrain_height <= water_level - TERRAIN_ACCEPT_UNDERWATER_MODE3_DEPTH
        )
    else:
        too_deep = terrain_height < water_level - TERRAIN_ACCEPT_DEEP_REJECT_DEPTH
        water_mode_ok = (
            not too_deep
            and (not shallow_water_window or spawn_row.placement_mode in (1, 2))
        )

    return (
        spawn_row.min_height <= terrain_height <= spawn_row.max_height
        and water_mode_ok
        and 0.0 <= slope_value <= GUARANTEED_PROBABILITY
    )


def region_placement_table(
    definition: BuildingDefinitionData,
    ctx: PlanetPlacementContext,
    *,
    building_index: int,
    cluster_used: bool = False,
    scene_path_present: bool = False,
) -> list[PlacementTableCell]:
    """Port the 10-entry placement table inner loop (FUN_1414db6d0 lines 296-381).

    Each region cell builds a 10-slot table that `select_primary_building_for_sector`
    (FUN_1414d5d10) consumes. The slots encode a density-based fractional fill of
    the cell's building (`building_index` is constant across the cell's slots ==
    the cell's base index into the cGcPlanet+0x32b8 spawn array):

      active_count = ceil(density)   (density = definition.density[density_index];
                                      forced to 1 when density rounds to 0 but the
                                      cell is used in a cluster -- the iVar20==0
                                      cluster special-case)
      slot s enabled  iff  s < active_count AND the cell can place
                           (density>0 or cluster_used) AND num_models>0
                           AND generation_mode != 7 AND not scene_path_present
      slot probability = GUARANTEED (1.0) for every written slot, EXCEPT the
                           final active slot (s == active_count-1) carries
                           frac(density) instead, but ONLY when density < 1.0
                           -- live-confirmed 2026-07-03
                           (DAT_144869904 == 1.0): once density >= 1.0 every
                           slot, including the boundary one, is probability 1.0.
      disabled slots keep the same default probability 1.0 (irrelevant --
                           `select_primary_building_for_sector` checks
                           `enabled` before `probability`) so a freshly
                           defaulted table entry matches the live capture's
                           `{0, 1.0, disabled}` rows exactly.

    `scene_path_present` mirrors the `bVar2` gate (a non-empty scene-path string
    with DAT_144f7888d set) which disables all slots. The shelter/water override
    sub-path (lines 319-327/357-365), which can re-enable a slot via override
    counts, is not modelled here; it affects only override-driven cells.
    """

    density = _density_at(definition, ctx.density_index)
    active = math.ceil(density)
    if active == 0 and cluster_used:
        active = 1  # iVar20==0 + cluster_used special-case (iVar4 = 1)

    can_place = (
        (density > 0.0 or cluster_used)
        and definition.num_models_to_generate > 0
        and ctx.generation_mode != 7
        and not scene_path_present
    )

    frac = density - math.floor(density)
    cells: list[PlacementTableCell] = []
    for s in range(PLACEMENT_TABLE_SIZE):
        enabled = can_place and s < active
        if enabled and s == active - 1 and density < 1.0:
            probability = frac  # boundary slot carries the fractional count
        else:
            probability = GUARANTEED_PROBABILITY
        cells.append(
            PlacementTableCell(
                building_index=building_index,
                probability=probability,
                enabled=enabled,
            )
        )
    return cells


# Size of the planet-wide table at cGcPlanet+0x32C8 (1000 entries, 10 per
# region cell -- live-confirmed 2026-07-03, see
# okf/open_questions/sector_placement_table_filter.md). Only the first
# REGION_CELL_COUNT (0x3F) cells have a building-definition row; the
# remaining cells stay at their default `{0, GUARANTEED_PROBABILITY,
# disabled}` value, matching the live capture.
PLANET_PLACEMENT_TABLE_CELLS = 100
PLANET_PLACEMENT_TABLE_SIZE = PLANET_PLACEMENT_TABLE_CELLS * PLACEMENT_TABLE_SIZE


def planet_placement_table(
    building_defs: list[BuildingDefinitionData] | tuple[BuildingDefinitionData, ...],
    ctx: PlanetPlacementContext,
    *,
    used_in_cluster_cells: set[int] | frozenset[int] | None = None,
) -> list[PlacementTableCell]:
    """Build the full 1000-entry planet-wide placement table (FUN_1414db6d0).

    Ports the corrected mechanism confirmed live 2026-07-03
    (`placement_table_live_20260703.json`): ONE planet-wide table, cell `c`
    occupying slots `c*10 .. c*10+9`; a cell's `building_index` (`bi`) is the
    running cumulative first-pass-EMIT base -- i.e. the same per-cell count
    `region_building_count` already computes (override count, plus
    NumModelsToGenerate when `building_definition_emits` passes, including its
    scene-code second-pass addition for cells in `SCENE_CODE_CELLS`) -- summed
    over cells `0..cell-1` in ascending order. Cells failing
    `building_cell_allowed` are skipped entirely and keep the table's default
    `{0, GUARANTEED_PROBABILITY, disabled}` cells (they still consume `bi`
    space of 0, since their `per_cell` count is 0).

    Live-validated exact (`validate_crash_sites.validate_planet_placement_table`)
    for cells `0..~26` (including the cell-20 selector row) on 6/6 fixture
    planets, and for the full table + total active-slot count on 4/6 planets
    (ptype 6/2/1/2, i.e. all but the ptype-4 k=3 planet). Two residuals remain
    open past that point (recorded in
    okf/open_questions/sector_placement_table_filter.md rather than fixed
    here): the `used_in_cluster_cells` mask attributes some emit counts to the
    wrong cell for ptype != 6 planets starting around cell 27 (cumulative
    total still comes out right -- e.g. spawn_count 229/223/224 match exactly
    -- so cells are getting the right COUNT, just some of it credited to a
    neighbouring cell), and the ptype-4/density-index-5 case additionally
    drifts in total count (223 predicted vs 209 live).
    """

    if used_in_cluster_cells is None:
        captured_cluster_cells = load_cluster_membership()
        if captured_cluster_cells is not None and ctx.planet_type in SPARSE_REGION_CLUSTER_PLANET_TYPES:
            used_in_cluster_cells = captured_cluster_cells
        elif captured_cluster_cells is not None:
            used_in_cluster_cells = NORMAL_REGION_CLUSTER_CELLS
    cluster_cells = used_in_cluster_cells or frozenset()

    is_relic = not (ctx.planet_type == 7 or ctx.relic_gate_value != 3)
    has_water = ctx.water_level > 0.0

    _, per_cell = region_building_count(
        building_defs, ctx, used_in_cluster_cells=cluster_cells
    )

    default_cell = PlacementTableCell(
        building_index=0, probability=GUARANTEED_PROBABILITY, enabled=False
    )
    table: list[PlacementTableCell] = [default_cell] * PLANET_PLACEMENT_TABLE_SIZE

    bi = 0
    for cell in range(REGION_CELL_COUNT):
        d = building_defs[cell]
        if building_cell_allowed(
            d,
            has_corrupt_sentinels=ctx.has_corrupt_sentinels,
            is_relic_world=is_relic,
            is_scrap_world=ctx.is_scrap_world,
            has_water=has_water,
        ):
            cell_table = region_placement_table(d, ctx, building_index=bi)
            base = cell * PLACEMENT_TABLE_SIZE
            table[base : base + PLACEMENT_TABLE_SIZE] = cell_table
        bi += per_cell[cell]

    return table


# GcBuildingClassification.BuildingClassEnum, read from the current binary's
# reflection table ({u64 value, char* name} pairs at 0x144f8da80, 63 entries).
# The 63 building-definition cells index this enum directly (cell 16 = Portal,
# override-only; cell 20 = DistressSignal, the crashed-ship selector row).
BUILDING_CLASS_NAMES = (
    "None", "TerrainResource", "Shelter", "Abandoned", "Terminal", "Shop",
    "Outpost", "Waypoint", "Beacon", "RadioTower", "Observatory", "Depot",
    "Factory", "Harvester", "Plaque", "Monolith", "Portal", "Ruin", "Debris",
    "DamagedMachine", "DistressSignal", "LandingPad", "Base", "MissionTower",
    "CrashedFreighter", "GraveInCave", "StoryGlitch", "TreasureRuins",
    "GameStartSpawn", "WaterCrashedFreighter", "WaterTreasureRuins",
    "WaterAbandoned", "WaterDistressSignal", "NPCDistressSignal", "NPCDebris",
    "LargeBuilding", "Settlement_Hub", "Settlement_LandingZone", "Settlement_Bar",
    "Settlement_Tower", "Settlement_Market", "Settlement_Small",
    "Settlement_SmallIndustrial", "Settlement_Medium", "Settlement_Large",
    "Settlement_Monument", "Settlement_SheriffsOffice", "Settlement_Double",
    "Settlement_Farm", "Settlement_Factory", "Settlement_Clump", "DroneHive",
    "SentinelDistressSignal", "AbandonedRobotCamp", "RobotHead", "DigSite",
    "AncientGuardian", "Settlement_Hub_Builders", "Settlement_FishPond",
    "Settlement_Builders_RoboArm", "CargoDrop", "ScrapYard", "Crashed_Swarm",
)
PORTAL_CELL = BUILDING_CLASS_NAMES.index("Portal")
DISTRESS_SIGNAL_CELL = BUILDING_CLASS_NAMES.index("DistressSignal")


def live_table_cell_ranges(
    per_cell_counts: list[int] | tuple[int, ...],
) -> list[tuple[int, int, int]]:
    """Spawn-row ranges per building-definition cell: [(cell, start, end), ...].

    The cGcBuildingSpawnData array is filled cell by cell in ascending order,
    each cell contributing its first-pass emit count (`region_building_count`'s
    per-cell list, or a live capture's). `end` is exclusive; empty cells are
    omitted. Row numbers are therefore per-planet: never treat a row index as a
    class id (2026-07-08 lesson: row 33 was Portal on 229/223-row planets but
    DistressSignal on a 209-row one).
    """

    ranges = []
    start = 0
    for cell, count in enumerate(per_cell_counts):
        if count < 0:
            raise ValueError("per-cell counts must be non-negative")
        if count:
            ranges.append((cell, start, start + count))
        start += count
    return ranges


def spawn_row_building_class(
    row: int,
    per_cell_counts: list[int] | tuple[int, ...],
) -> tuple[int, str] | None:
    """Attribute one spawn-array row to (cell, BuildingClassEnum name)."""

    for cell, start, end in live_table_cell_ranges(per_cell_counts):
        if start <= row < end:
            name = BUILDING_CLASS_NAMES[cell] if cell < len(BUILDING_CLASS_NAMES) else None
            return cell, name
    return None


def site_building_class(
    sector_id: int,
    placement_table: list[PlacementTableCell] | tuple[PlacementTableCell, ...],
) -> tuple[str | None, PlacementSelection]:
    """BuildingClassEnum name placed at a Voronoi site, or None if the roll rejects.

    class = table_slot // 10 (cell == BuildingClassEnum value). Checked on build
    26540391: 895/902 site IDs found in live memory are accepted, against 7.6%
    of random sites (okf finding offline-building-defs-and-type-attribution).
    Terrain acceptance, overrides and grouped members are not modelled.
    """

    selection = select_primary_building_for_sector(
        sector_selector_rng_seed(sector_id), placement_table, sector_seed=sector_id
    )
    if not selection.accepted:
        return None, selection
    cell = selection.table_slot // PLACEMENT_TABLE_SIZE
    name = BUILDING_CLASS_NAMES[cell] if cell < len(BUILDING_CLASS_NAMES) else None
    return name, selection


# --- Override placement: the game-start chain (build 26540391 FUN_14163a320) ---
#
# Override buildings (NumOverridesToGenerate) are not slot-rolled. FUN_14163a320
# fills the planet's override list (planet+0x33b8 ptr / +0x33c0 count, 0x30-byte
# entries {sector_id @+0x10, valid @+0x18, building_index @+0x20}); the sector
# loop FUN_1412b6f40 places an entry's building when a sector's ID matches it.
#
# Positions come from a cTkPersonalRNG scramble-seeded from the planet seed
# (planet+0x3b60). Each sample takes two draws, u = 1-2r1 and theta = 2*pi*r2,
# giving the point (cos(theta)*s, u, sin(theta)*s) * radius with s = sqrt(1-u*u),
# which is snapped to its Voronoi building sector by FUN_141635770 (sector loop
# in find mode, plus acceptance tests not modelled here).
#
# Shelter (2), DistressSignal (20) and GameStartSpawn (28) form one chain: a
# random first point, then links 500..600 m apart, then a last link 800..1000 m
# away (runtime globals at 0x14535ce90..9c). The tolerance widens by
# (attempt*0.002)^2. The retry counter is not reset per link, so the whole chain
# must complete within 101 samples or it restarts with the next block of 101.
# The DistressSignal override (the "starter" crashed ship) is the chain's first
# point, i.e. the first accepted sample of the first block whose chain completes.
OVERRIDE_CHAIN_BLOCK = 101
OVERRIDE_CHAIN_MID_BAND = (500.0, 600.0)
OVERRIDE_CHAIN_LAST_BAND = (800.0, 1000.0)
_TWO_PI_F32 = struct.unpack("<f", struct.pack("<f", 2.0 * math.pi))[0]


def override_sphere_sample(rng: cTkPersonalRNG) -> tuple[float, float, float]:
    """One FUN_14163a320 sphere sample (unit direction), consuming two draws.

    Uses math.sin/cos; the game uses its own float polynomials (FUN_1402015c0 /
    FUN_1402014e0), so directions can differ in the last float bits.
    """

    r1 = rng._shuffle()
    u = _f32(1.0 - _f32(_f32(r1 * SLOT_ROLL_NORMALIZER) * 2.0))
    s = math.sqrt(max(0.0, _f32(1.0 - _f32(u * u))))
    theta = _f32(_f32(rng._shuffle() * SLOT_ROLL_NORMALIZER) * _TWO_PI_F32)
    return (math.cos(theta) * s, u, math.sin(theta) * s)


def override_sample_sectors(
    planet_seed: int,
    *,
    planet_radius: float,
    voronoi_divisions: float,
    count: int,
) -> list[TerrainSectorRecord]:
    """Building-sector records of the first `count` override sphere samples."""

    rng = cTkPersonalRNG()
    rng.reseed_scrambled(planet_seed)
    _, sector_seed = planet_voronoi_seeds(planet_seed)
    out = []
    for _ in range(count):
        d = override_sphere_sample(rng)
        out.append(building_placement_sector_record(
            tuple(_f32(c * planet_radius) for c in d),
            voronoi_sector_seed=sector_seed,
            planet_radius=planet_radius,
            voronoi_divisions=voronoi_divisions,
        ))
    return out


def override_crash_candidates(
    planet_seed: int,
    *,
    planet_radius: float,
    voronoi_divisions: float,
    blocks: int = 20,
    per_block: int = 4,
) -> list[tuple[int, TerrainSectorRecord]]:
    """Candidate sites for the planet's DistressSignal override, most likely first.

    The override is the first accepted sample of the first chain block that
    completes; acceptance (terrain/water) is not modelled, so this returns the
    first `per_block` samples of each block as (sample_index, record).
    """

    recs = override_sample_sectors(
        planet_seed, planet_radius=planet_radius, voronoi_divisions=voronoi_divisions,
        count=blocks * OVERRIDE_CHAIN_BLOCK,
    )
    return [
        (b * OVERRIDE_CHAIN_BLOCK + i, recs[b * OVERRIDE_CHAIN_BLOCK + i])
        for b in range(blocks) for i in range(per_block)
    ]


def override_crash_site(
    planet_seed: int,
    *,
    planet_radius: float,
    voronoi_divisions: float,
    height_at,
    water_level: float,
    max_samples: int = 20 * OVERRIDE_CHAIN_BLOCK,
) -> tuple[int, TerrainSectorRecord, float] | None:
    """First override sample on land: the DistressSignal override's site.

    `height_at(position)` returns terrain height above the radius at a
    planet-local surface position (e.g. terrain_elevation on a captured terrain
    context). A land class passes FUN_141636570 when height >= water + 5 (and
    above water - 60). Only the chain's first link is modelled: when the rest of
    the chain fails within its 101-sample block the game restarts at the next
    block, which this does not detect, so the answer can be the start of a block
    that later restarts. Checked on the live planet (samples 0 and 1 underwater,
    sample 2 = in-memory site 0xfc8dc93a835c6eb1).
    """

    for index, rec in enumerate(override_sample_sectors(
        planet_seed, planet_radius=planet_radius, voronoi_divisions=voronoi_divisions,
        count=max_samples,
    )):
        p = rec.surface_position
        height = height_at((p.x, p.y, p.z))
        if height >= water_level + TERRAIN_ACCEPT_WATER_SURFACE_WINDOW:
            return index, rec, height
    return None


DEFAULT_OFFLINE_DEFS = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "crash_sites"
    / "fixtures"
    / "building_definitions_offline.json"
)

# BuildingClassEnum cells whose buildings are crash sites of some kind.
CRASH_CLASS_CELLS = tuple(
    BUILDING_CLASS_NAMES.index(name)
    for name in (
        "DistressSignal", "CrashedFreighter", "WaterCrashedFreighter",
        "WaterDistressSignal", "NPCDistressSignal", "SentinelDistressSignal",
        "Crashed_Swarm",
    )
)


def classify_crash_building_record(record: dict) -> str | None:
    """Return a crash-site label for a record, if any.

    Prefers `building_class` (a BuildingClassEnum name, e.g. from
    site_building_class); falls back to scene-path markers.
    """

    building_class = record.get("building_class")
    if building_class in {BUILDING_CLASS_NAMES[c] for c in CRASH_CLASS_CELLS}:
        return building_class
    for path in record.get("scene_paths", ()) or ():
        upper = str(path).upper()
        for marker, label in CRASH_SCENE_MARKERS:
            if marker in upper:
                return label
    return None


def catalog_crash_type_counts(path: Path | str | None = None) -> dict[str, int]:
    """NumModelsToGenerate per crash-site building class, from the definitions.

    Before 2026-11-11 this counted "VEHICLECRASH" records in what turned out to
    be a foliage table read at the wrong pak offset (okf finding
    hgpak-offset-base-bug). It now reads the real GcBuildingDefinitionData rows.
    """

    defs = load_building_definitions(path)
    return {
        BUILDING_CLASS_NAMES[cell]: defs[cell].num_models_to_generate
        for cell in CRASH_CLASS_CELLS
    }


DEFAULT_RUNTIME_DEFS = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "crash_sites"
    / "fixtures"
    / "building_definitions_runtime.json"
)

DEFAULT_CLUSTER_MEMBERSHIP = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "crash_sites"
    / "fixtures"
    / "cluster_membership_runtime.json"
)


def load_cluster_membership(
    path: Path | str = DEFAULT_CLUSTER_MEMBERSHIP,
) -> frozenset[int] | None:
    """Load live-captured mabUsedInCluster cell membership, if present.

    Produced by tools/dump_runtime_building_defs.py from the runtime
    GcBuildingDefinitionTable.ClusterLayouts list at table+0xfc00. Returns None
    when the fixture is absent so offline validation can keep skipping the exact
    cluster correction until a read-only live capture lands.
    """
    import json

    p = Path(path)
    if not p.exists():
        return None
    data = json.loads(p.read_text())
    cells = data.get("used_in_cluster_cells", data.get("cells", ()))
    return frozenset(int(c) for c in cells)


def load_runtime_building_defs(
    path: Path | str = DEFAULT_RUNTIME_DEFS,
) -> list[BuildingDefinitionData]:
    """Load the live-captured GcBuildingDefinitionData[63] rows as dataclasses.

    Captured by tools/dump_runtime_building_defs.py via the static pointer chain
    (see docs/crash_site_generation.md), so these are the EXACT NMS 5.97 runtime
    density/restriction/count values the placement predicates expect -- unlike the
    offline table fixture (load_building_definitions), which has the same rows.
    Feed a row straight into building_cell_allowed / building_definition_emits.
    """
    import json

    data = json.loads(Path(path).read_text())
    rows: list[BuildingDefinitionData] = []
    for e in data["entries"]:
        r = e["PlanetRestrictions"]
        rows.append(
            BuildingDefinitionData(
                density=tuple(e["Density"]),
                flatten_type=e["Flattening"],
                water_placement=e["WaterPlacement"],
                num_models_to_generate=e["NumModelsToGenerate"],
                num_overrides_to_generate=e["NumOverridesToGenerate"],
                num_overrides_to_generate_waterworlds=e["NumOverridesToGenerateWaterworlds"],
                restrictions=PlanetaryBuildingRestrictions(
                    requires_corrupt_sentinels=r["RequiresCorruptSentinels"],
                    requires_relic_world=r["RequiresRelicWorld"],
                    requires_scrap_world=r["RequiresScrapWorld"],
                    requires_water=r["RequiresWater"],
                ),
                enabled_when_planet_has_no_npcs=e["EnabledWhenPlanetHasNoNPCs"],
                gives_shelter=e["GivesShelter"],
                ignore_particles_in_aabb=e["IgnoreParticlesInAABB"],
            )
        )
    return rows


def load_building_definitions(
    path: Path | str | None = None,
) -> list[BuildingDefinitionData]:
    """GcBuildingDefinitionData[63] rows: explicit path, else runtime capture, else offline.

    The offline fixture is parsed from the game's planetbuildingtable.mbin by
    2_mbin_analysis/parse_planetbuildingtable.py and has the same format as the
    runtime dump, so both load through load_runtime_building_defs.
    """

    if path is None:
        path = DEFAULT_RUNTIME_DEFS if DEFAULT_RUNTIME_DEFS.exists() else DEFAULT_OFFLINE_DEFS
    return load_runtime_building_defs(path)


DEFAULT_PLANET_ATTRS = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "crash_sites"
    / "fixtures"
    / "planet_attrs_runtime.json"
)

DEFAULT_PLACED_CRASHED_SHIPS = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "crash_sites"
    / "fixtures"
    / "placed_crashed_ships_runtime.json"
)

# Rebuilt 2026-11-10: this constant was lost in log reconstruction (merged into
# the one above); path taken from load_known_site_roundtrip_fixture's usage.
DEFAULT_KNOWN_SITE_ROUNDTRIP = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "crash_sites"
    / "fixtures"
    / "known_site_roundtrip.json"
)


def load_planet_attrs_fixture(path: Path | str = DEFAULT_PLANET_ATTRS) -> dict | None:
    """Load the live-captured per-planet cGcPlanet attribute fixture, if present.

    Produced by tools/capture_planet_attrs.py (the documented convergence point):
    one in-game read of the 6 baseline planets' generation-attribute fields. These
    are the per-planet inputs region_building_count needs but the offline solar
    generator port does not yet derive (vtable-dispatched; separate effort). The
    capture also records each planet's live +0x32b8 array size, so the fixture is
    self-validating. Returns the parsed dict, or None when no capture exists yet.
    """
    import json

    p = Path(path)
    if not p.exists():
        return None
    return json.loads(p.read_text())


def load_placed_crashed_ships_fixture(
    path: Path | str = DEFAULT_PLACED_CRASHED_SHIPS,
) -> dict | None:
    """Load the durable placed-crashed-ship scan, if present.

    Produced by tools/scan_crashed_ships.py from placed cGcBuilding objects. This
    is not a generative terrain sweep; it is an offline, shareable catalog of
    sites observed/captured for a specific system, including per-crash mSeed and
    resolved base ship model when available.
    """
    import json

    p = Path(path)
    if not p.exists():
        return None
    return json.loads(p.read_text())


def load_known_site_roundtrip_fixture(
    path: Path | str = DEFAULT_KNOWN_SITE_ROUNDTRIP,
) -> dict | None:
    """Load curated known-site round-trip cases, if present.

    These fixtures pin captured placed-site rows that can be replayed through
    `GeneratedBuildingParams` and crash extraction without pretending the native
    terrain-sector inputs are known. Cases may later include
    `terrain_selector_inputs`; until then the missing fields are explicit data.
    """
    import json

    p = Path(path)
    if not p.exists():
        return None
    return json.loads(p.read_text())


def placement_context_from_attrs(record: dict, **call_params) -> "PlanetPlacementContext":
    """Build a PlanetPlacementContext from one captured planet-attrs record.

    `record` is one element of load_planet_attrs_fixture()["planets"] (the shape
    tools/capture_planet_attrs.py writes). call_params override the FUN_1414db6d0
    call-site inputs (generation_mode/density_index/planet_has_no_npcs_override),
    which are not cGcPlanet fields.
    """

    return PlanetPlacementContext(
        planet_type=int(record["planet_type"]),
        relic_gate_value=int(record["relic_gate"]),
        water_level=float(record["water_level"]),
        has_corrupt_sentinels=(int(record["corrupt_race"]) == 3),
        is_scrap_world=bool(record["scrap_flag"]),
        generation_mode=int(call_params.get("generation_mode", 0)),
        density_index=int(call_params.get("density_index", 0)),
        planet_has_no_npcs_override=bool(
            call_params.get("planet_has_no_npcs_override", False)
        ),
    )


def building_content_seed(slot_index: int, planet_base: int) -> int:
    """cGcBuildingSpawnData+0x68 content seed (FUN_1414dc770 lines 90-94).

    For a VEHICLECRASH building this is the crashed ship's appearance seed.

        h = (index ^ p) * K
        h = ((h >> 47) ^ h ^ p) * K
        seed = ((h >> 47) ^ h) * K
    """
    p = planet_base & MASK64
    k = BUILD_MIX_K
    s = BUILD_MIX_SHIFT
    h = u64((slot_index ^ p) * k)
    h = u64(((h >> s) ^ h ^ p) * k)
    return u64(((h >> s) ^ h) * k)


class PlanetBaseValueNotDerivable(NotImplementedError):
    """Raised because cGcPlanet+0x31a0 is NOT offline-derivable (confirmed final).

    Both writers were re-read from the decompile (2026-06-27, path A):
      - FUN_141547f90:196-207 draws +0x31a0 as a gen_seed() from a PersonalRNG
        whose state is seeded by FUN_142b24b40 / FUN_142b2b470 -- both literally
        call GetTickCount64(). Wall-clock entropy, re-seeded right before the draw.
      - FUN_141554cd0:+0x85 copies +0x31a0 from a runtime region-prefab row.
    Neither uses the planet seed, so +0x31a0 (and the cGcBuildingSpawnData+0x68
    content seed FMix'd from it in FUN_1414dc770) is per-session random.

    This is NOT a blocker for the offline finder: validated crash IDENTITY comes
    from the per-building region-RNG seed (mpaSeeds / cGcBuilding.mSeed), which IS
    planet-seed-derived and shareable. The +0x68 def seed "resolves degenerately"
    and is not the identity source. Do not depend on planet_base. See
    docs/crash_site_generation.md item 4 and the Track-B handoff.
    """


def planet_base_value(planet_rng: cTkPersonalRNG) -> int:  # pragma: no cover
    """planet_base (cGcPlanet+0x31a0) is per-session random, not seed-derivable.

    Kept so any caller that still reaches for it fails loudly. The offline finder
    must use the region-RNG mpaSeeds path instead (see class docstring). Pass a
    live-captured value only for one-off +0x68 content-seed experiments.
    """
    raise PlanetBaseValueNotDerivable(
        "cGcPlanet+0x31a0 is GetTickCount64-seeded / prefab-copied (not offline "
        "derivable); use the region-RNG mpaSeeds identity path instead"
    )


def building_instance_seed(rng: cTkPersonalRNG) -> int:
    """Per-building instance seed: one PersonalRNG step + FMix02 (lines 75-83).

    Advances `rng` in place (the region RNG), exactly as the generator does.
    """
    return rng.gen_seed().value


def region_count_draws(rng: cTkPersonalRNG) -> tuple[int, int]:
    """Draw the two per-region counters written at +0x32fc and +0x3300.

    FUN_1414db6d0 draws each as `(rng_u32 * 10000 >> 32) + 1` immediately
    before building placement setup.
    """
    rng._shuffle()
    first = ((rng.s0 * 10000) >> 32) + 1
    rng._shuffle()
    second = ((rng.s0 * 10000) >> 32) + 1
    return first, second


def predict_crashed_ship_seed(planet_base: int, slot_index: int) -> int:
    """Crashed ship appearance seed for a known crash-site building slot.

    Feed the result to descriptors.select(parse_file(<ship family>), seed) once
    the crash-site ship family/type is known for the slot.
    """
    return building_content_seed(slot_index, planet_base)


if __name__ == "__main__":
    # determinism / sensitivity smoke test
    base = 0x0123456789ABCDEF
    seeds = [predict_crashed_ship_seed(base, i) for i in range(4)]
    for i, s in enumerate(seeds):
        print(f"slot {i}: content_seed = {s:#018x}")
    assert predict_crashed_ship_seed(base, 0) == seeds[0], "non-deterministic"
    r = cTkPersonalRNG(cTkSeed(base))
    print("instance_seed[0] =", hex(building_instance_seed(r)))
    print("instance_seed[1] =", hex(building_instance_seed(r)))

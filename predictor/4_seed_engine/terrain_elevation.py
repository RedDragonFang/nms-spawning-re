"""Terrain elevation lookup for Track B crash-site acceptance.

Ports the single-point path through:

    FUN_14115b1a0 -> FUN_142982010 -> FUN_142b28870/FUN_14297c330

This module intentionally starts from a captured/native terrain context dump
rather than deriving the context from address-only planet generation. That keeps
the validated height function available for the next accept/reject work while
leaving the upstream terrain-parameter seed tree as a separate task.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import struct

DUMP_START = 0xA80

LAYER_OFFSETS = {
    "e5c": 0xE5C,
    "dd8": 0xDD8,
    "ac0": 0xAC0,
    "b44": 0xB44,
    "bc8": 0xBC8,
    "c4c": 0xC4C,
}
LAYER_HASH_LITERAL = {"e5c": 7, "dd8": 6, "ac0": 0, "b44": 1, "bc8": 2, "c4c": 3}

RIDGE_THRESHOLDS = struct.unpack(
    "<17f",
    bytes.fromhex(
        "0000000000000000295c4fbf295c4f3f48e13abf48e13a3f"
        "c3f528bf1f852b3f52b81ebfc3f5283ff6281cbfae47213f"
        "f6281cbf52b81e3f9a9919bff6281c3f9a9919bf"
    ),
)

TERRAIN_NOISE_F3 = 0.33333334
TERRAIN_NOISE_G3 = 0.16666667
TERRAIN_NOISE_SCALE = 28.0
TERRAIN_NOISE_AMPLITUDE_DECAY = 0.5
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
TERRAIN_NOISE_GRAD4 = (
    (0.0, 1.0, 0.0, 1.0), (0.0, 0.0, 1.0, 1.0),
    (0.0, -1.0, 0.0, 1.0), (0.0, 0.0, -1.0, 1.0),
    (0.0, 1.0, 0.0, -1.0), (0.0, 0.0, 1.0, -1.0),
    (0.0, -1.0, 0.0, -1.0), (0.0, 0.0, -1.0, -1.0),
    (0.0, 1.0, -1.0, 0.0), (0.0, 1.0, 1.0, 0.0),
    (0.0, -1.0, 1.0, 0.0), (0.0, -1.0, -1.0, 0.0),
    (0.0, 1.0, 0.0, 1.0), (0.0, -1.0, 0.0, 1.0),
    (0.0, 0.0, 1.0, -1.0), (0.0, 0.0, -1.0, -1.0),
)


@dataclass(frozen=True)
class TerrainLayerSample:
    """Debug details for one terrain layer contribution."""

    enabled: bool
    raw: float = 0.0
    clamped: float = 0.0
    remapped: float = 0.0
    quantized: float = 0.0
    hash_seed: int | None = None


def f32(value: float) -> float:
    return struct.unpack("<f", struct.pack("<f", value))[0]


def c_roundf(value: float) -> int:
    return math.floor(value + 0.5) if value >= 0.0 else math.ceil(value - 0.5)


def c_rem(a: int, b: int) -> int:
    return a - math.trunc(a / b) * b


def _u32(value: int) -> int:
    return value & 0xFFFFFFFF


def _perm_idx(index: int) -> int:
    return TERRAIN_NOISE_PERM[index & 0xFF]


def _field(dump: bytes, base: int, offset: int, fmt: str = "<f"):
    return struct.unpack_from(fmt, dump, base + offset - DUMP_START)[0]


def jenkins_voxel_seed_hash(seed64: int) -> int:
    """Port the FUN_14115b1a0 one-at-a-time hash of ctx+0xab0."""

    value = seed64 & 0xFFFFFFFFFFFFFFFF
    h = _u32((value & 0xFFFF) + 0x1B873593)
    h = _u32(((value >> 5) & 0x7FFF800) ^ _u32(h * 0x10000) ^ h)
    upper = (value >> 0x20) & 0xFFFFFFFF
    h = _u32(h + (upper & 0xFFFF) + (h >> 0xB))
    h = _u32(((upper >> 5) & 0x7FFF800) ^ _u32(h * 0x10000) ^ h)
    h = _u32((h >> 0xB) + h)
    h = _u32(_u32(h * 8) ^ h)
    h = _u32((h >> 5) + h)
    h = _u32(_u32(h * 0x10) ^ h)
    h = _u32((h >> 0x11) + h)
    h = _u32(_u32(h * 0x2000000) ^ h)
    h = _u32((h >> 6) + h)
    return h - (1 << 32) if h & 0x80000000 else h


def terrain_noise3_f32(position: tuple[float, float, float], octaves: int = 2) -> float:
    """Float32-shaped port of FUN_14181e8f0, used by ridge/terrace jitter."""

    x, y, z = position
    if octaves <= 0:
        return 0.0
    total = 0.0
    frequency = 1.0
    amplitude = 1.0
    amplitude_sum = 0.0

    def corner(hash_value: int, cx: float, cy: float, cz: float) -> float:
        t = f32(f32(f32(0.6 - f32(cx * cx)) - f32(cy * cy)) - f32(cz * cz))
        if t <= 0.0:
            return 0.0
        g = TERRAIN_NOISE_GRAD4[hash_value & 0xF]
        dot = f32(f32(f32(g[1] * cx) + f32(g[2] * cy)) + f32(g[3] * cz))
        t2 = f32(t * t)
        return f32(f32(f32(t2 * t2) * dot))

    for _ in range(octaves):
        xin = f32(x * frequency)
        yin = f32(y * frequency)
        zin = f32(z * frequency)
        s = f32(f32(f32(xin + yin) + zin) * TERRAIN_NOISE_F3)
        i = math.floor(f32(xin + s))
        j = math.floor(f32(yin + s))
        k = math.floor(f32(zin + s))
        t = f32((i + j + k) * TERRAIN_NOISE_G3)
        x0 = f32(xin - f32(i - t))
        y0 = f32(yin - f32(j - t))
        z0 = f32(zin - f32(k - t))

        if x0 >= y0:
            if y0 >= z0:
                i1, j1, k1, i2, j2, k2 = 1, 0, 0, 1, 1, 0
            elif x0 >= z0:
                i1, j1, k1, i2, j2, k2 = 1, 0, 0, 1, 0, 1
            else:
                i1, j1, k1, i2, j2, k2 = 0, 0, 1, 1, 0, 1
        else:
            if y0 < z0:
                i1, j1, k1, i2, j2, k2 = 0, 0, 1, 0, 1, 1
            elif x0 < z0:
                i1, j1, k1, i2, j2, k2 = 0, 1, 0, 0, 1, 1
            else:
                i1, j1, k1, i2, j2, k2 = 0, 1, 0, 1, 1, 0

        x1 = f32(f32(x0 - i1) + TERRAIN_NOISE_G3)
        y1 = f32(f32(y0 - j1) + TERRAIN_NOISE_G3)
        z1 = f32(f32(z0 - k1) + TERRAIN_NOISE_G3)
        x2 = f32(f32(x0 - i2) + f32(2.0 * TERRAIN_NOISE_G3))
        y2 = f32(f32(y0 - j2) + f32(2.0 * TERRAIN_NOISE_G3))
        z2 = f32(f32(z0 - k2) + f32(2.0 * TERRAIN_NOISE_G3))
        x3 = f32(x0 - 0.5)
        y3 = f32(y0 - 0.5)
        z3 = f32(z0 - 0.5)
        n = f32(
            f32(
                f32(corner(_perm_idx(_perm_idx(_perm_idx(k) + j) + i), x0, y0, z0))
                + f32(corner(_perm_idx(_perm_idx(_perm_idx(k + k1) + j + j1) + i + i1), x1, y1, z1))
            )
            + f32(
                f32(corner(_perm_idx(_perm_idx(_perm_idx(k + k2) + j + j2) + i + i2), x2, y2, z2))
                + f32(corner(_perm_idx(_perm_idx(_perm_idx(k + 1) + j + 1) + i + 1), x3, y3, z3))
            )
        )
        total = f32(total + f32(f32(n * TERRAIN_NOISE_SCALE) * amplitude))
        amplitude_sum = f32(amplitude_sum + amplitude)
        frequency = f32(frequency * 2.0)
        amplitude = f32(amplitude * TERRAIN_NOISE_AMPLITUDE_DECAY)
    return f32(total / amplitude_sum)


def ridge_noise_142b287c0(
    x: float,
    y: float,
    z: float,
    scale: float,
    threshold_index: int,
    hash_seed: int,
) -> float:
    offset_xy = c_rem(hash_seed, 13) * 64.0
    offset_z = c_rem(hash_seed, 17) * 64.0
    value = terrain_noise3_f32(
        ((x + offset_xy) / scale, (y + offset_xy) / scale, (z + offset_z) / scale),
        octaves=threshold_index,
    )
    low = RIDGE_THRESHOLDS[threshold_index * 2]
    high = RIDGE_THRESHOLDS[threshold_index * 2 + 1]
    return (value - low) / (high - low)


def ridge_curve(value: float, exponent: float) -> float:
    value = max(0.0, min(1.0, value))
    folded = value if value < 0.5 else 1.0 - value
    curved = math.pow(folded + folded, exponent) * 0.5
    return curved if value < 0.5 else 1.0 - curved


def fbm_14181f840(
    position: tuple[float, float, float],
    octaves: int,
    p3: float,
    p4: float,
    p5: float,
    p6: float,
    p7: float,
    p8: float,
    p9: float,
    p10: float,
    p11: float,
    p12: float,
    p13: float,
    p14: float,
    p15: float,
    p16: float,
) -> float:
    """Disassembly-verified scalar analytic-derivative simplex fBm."""

    x, y, z = position
    if octaves == 1:
        local104 = local100 = 1.0
        rounded_p4 = c_roundf(p4)
    else:
        local104 = local100 = 0.9
        rounded_p4 = c_roundf(p4)
        if octaves < 1:
            return 0.0

    p5 = p5 + p10
    local108 = local10c = local110 = local114 = 0.0
    local118 = local11c = local120 = local124 = 0.0
    local_res10 = 0.0
    localfc = 1.0
    local_f8 = 0.0

    fvar5 = max(0.0, rounded_p4)
    fvar6 = min(0.0, rounded_p4)

    def ffloor_round(value: float) -> int:
        ivalue = int(value)
        if value < ivalue:
            ivalue -= 1
        return ivalue

    for _ in range(octaves):
        fvar24 = y * localfc + local108
        fvar29 = x * localfc + local10c
        fvar23 = z * localfc + local_res10
        fvar19 = (fvar24 + fvar29 + fvar23) * 0.33333334

        ivar17 = ffloor_round(fvar19 + fvar29)
        ivar8 = ffloor_round(fvar19 + fvar24)
        uvar13 = ffloor_round(fvar19 + fvar23)

        fvar19 = (uvar13 + ivar8 + ivar17) * 0.16666667
        fvar29 = fvar29 - (ivar17 - fvar19)
        fvar24 = fvar24 - (ivar8 - fvar19)
        uvar9 = 1 if fvar24 <= fvar29 else 0
        fvar23 = fvar23 - (uvar13 - fvar19)
        uvar10 = 1 if fvar23 <= fvar24 else 0
        uvar15 = uvar10 & (uvar9 ^ 1)
        uvar7 = 1 if fvar29 <= fvar23 else 0
        uvar11 = uvar10 | (uvar9 ^ 1)
        uvar16 = uvar9 & (uvar7 ^ 1)
        uvar13b = uvar13 & 0xFF
        uvar9b = uvar9 | (uvar7 ^ 1)
        uvar14 = uvar7 & (uvar10 ^ 1)
        uvar7b = uvar7 | (uvar10 ^ 1)

        fvar42 = fvar29 - 0.5
        fvar43 = fvar24 - 0.5
        fvar44 = fvar23 - 0.5

        lvar1 = _perm_idx(_perm_idx(_perm_idx(uvar13b) + ivar8) + ivar17) & 0xF
        fvar45 = (fvar29 - uvar16) + 0.16666667
        fvar46 = (fvar24 - uvar15) + 0.16666667
        fvar47 = (fvar23 - uvar14) + 0.16666667
        fvar39 = (fvar29 - uvar9b) + 0.33333334
        fvar40 = (fvar24 - uvar11) + 0.33333334
        fvar41 = (fvar23 - uvar7b) + 0.33333334

        c0 = max(0.0, 0.6 - (fvar43 * fvar43 + fvar42 * fvar42 + fvar44 * fvar44))
        c1 = max(0.0, 0.6 - (fvar40 * fvar40 + fvar39 * fvar39 + fvar41 * fvar41))
        c2 = max(0.0, 0.6 - (fvar46 * fvar46 + fvar45 * fvar45 + fvar47 * fvar47))
        c3 = max(0.0, 0.6 - (fvar24 * fvar24 + fvar29 * fvar29 + fvar23 * fvar23))

        lvar2 = _perm_idx(_perm_idx(_perm_idx(uvar13b + uvar14) + uvar15 + ivar8) + uvar16 + ivar17) & 0xF
        lvar3 = _perm_idx(_perm_idx(_perm_idx(uvar13b + uvar7b) + uvar11 + ivar8) + uvar9b + ivar17) & 0xF
        lvar4 = _perm_idx(_perm_idx(_perm_idx((uvar13b + 1) & 0xFF) + ivar8 + 1) + ivar17 + 1) & 0xF

        fvar34, fvar36, fvar37, fvar38 = c0, c1, c2, c3
        fvar25, fvar26 = fvar34 * fvar34, fvar36 * fvar36
        fvar27, fvar28 = fvar37 * fvar37, fvar38 * fvar38
        fvar30, fvar31 = fvar25 * fvar25, fvar26 * fvar26
        fvar32, fvar33 = fvar27 * fvar27, fvar28 * fvar28

        g1 = TERRAIN_NOISE_GRAD4[lvar1]
        g2 = TERRAIN_NOISE_GRAD4[lvar2]
        g3 = TERRAIN_NOISE_GRAD4[lvar3]
        g4 = TERRAIN_NOISE_GRAD4[lvar4]

        fvar19v = g4[2] * fvar43 + g4[1] * fvar42 + g4[3] * fvar44
        fvar20v = g3[2] * fvar40 + g3[1] * fvar39 + g3[3] * fvar41
        fvar21v = g2[2] * fvar46 + g2[1] * fvar45 + g2[3] * fvar47
        fvar22v = g1[2] * fvar24 + g1[1] * fvar29 + g1[3] * fvar23

        fvar25b = fvar19v * fvar34 * fvar25
        fvar26b = fvar20v * fvar36 * fvar26
        fvar27b = fvar21v * fvar37 * fvar27
        fvar28b = fvar22v * fvar38 * fvar28

        fvar34sum = (
            fvar20v * fvar31 + fvar19v * fvar30 + fvar22v * fvar33 + fvar21v * fvar32
        ) * 28.0

        dx = fvar34sum * (
            (fvar27b * fvar45 + fvar28b * fvar29 + fvar26b * fvar39 + fvar25b * fvar42) * -8.0
            + fvar33 * g1[1] + fvar32 * g2[1] + fvar31 * g3[1] + fvar30 * g4[1]
        ) * 28.0
        noise_val = (fvar34sum * fvar34sum - fvar34sum) * fvar5 + fvar34sum
        dy = fvar34sum * (
            (fvar27b * fvar46 + fvar28b * fvar24 + fvar26b * fvar40 + fvar25b * fvar43) * -8.0
            + fvar33 * g1[2] + fvar32 * g2[2] + fvar31 * g3[2] + fvar30 * g4[2]
        ) * 28.0
        dz = fvar34sum * (
            (fvar27b * fvar47 + fvar28b * fvar23 + fvar26b * fvar41 + fvar25b * fvar44) * -8.0
            + fvar33 * g1[3] + fvar32 * g2[3] + fvar31 * g3[3] + fvar30 * g4[3]
        ) * 28.0

        local124 += dx * p8
        local120 += dy * p8
        local11c += dz * p8
        local118 += dx * 0.8
        local114 += dy * 0.8
        local110 += dz * 0.8
        local10c += dx * p3
        local108 += dy * p3
        local_res10 += dz * p3
        localfc *= p9

        local_f8 += (1.0 / (local120 * local120 + local124 * local124 + local11c * local11c + 1.0)) * (
            ((1.0 - abs(fvar34sum)) * 0.6 - noise_val) * abs(fvar6) + noise_val
        ) * local100

        t = max(0.0, min(1.0, local_f8))
        blended = ((3.0 - (t + t)) * t * t * p5 - p5) * p6 + p5
        p5 = p10
        local104 = local104 * blended
        local100 = (1.0 - p7 / (local114 * local114 + local118 * local118 + local110 * local110 + 1.0)) * local104

    out = local_f8
    if rounded_p4 == 0.0:
        out = (out + 1.0) * 0.5

    out = max(0.0, min(1.0, (out - p11) / (p12 - p11)))
    out = out * (p14 - p13) + p13

    doubled = out + out
    if out < 0.5:
        denom = ((1.0 / p15) - 2.0) * (1.0 - doubled) + 1.0
        out = (doubled / denom) * 0.5
    else:
        upper = doubled - 1.0
        denom = ((1.0 / (1.0 - p15)) - 2.0) * (1.0 - upper) + 1.0
        out = (upper / denom) * 0.5 + 0.5

    denom = ((1.0 / p16) - 2.0) * (1.0 - out) + 1.0
    return out / denom


def evaluate_layer(
    dump: bytes,
    name: str,
    x: float,
    y: float,
    z: float,
    seed_hash: int,
) -> TerrainLayerSample:
    """Evaluate one FUN_142982010 batch-of-1 terrain layer."""

    base = LAYER_OFFSETS[name]
    enabled = bool(dump[base + 0x80 - DUMP_START])
    if not enabled:
        return TerrainLayerSample(enabled=False)

    hash_combined = seed_hash + LAYER_HASH_LITERAL[name]
    offset_xy = c_rem(hash_combined, 13) * 64.0
    offset_z = c_rem(hash_combined, 17) * 64.0
    freq = _field(dump, base, 0x7C)
    inv_freq = 1.0 / freq
    qx = (offset_xy + x) * inv_freq
    qy = (offset_xy + y) * inv_freq
    qz = (offset_z + z) * inv_freq

    raw = fbm_14181f840(
        (qx, qy, qz),
        _field(dump, base, 0x14, "<i"),
        _field(dump, base, 0x18),
        _field(dump, base, 0x30),
        _field(dump, base, 0x04),
        _field(dump, base, 0x00),
        _field(dump, base, 0x2C),
        _field(dump, base, 0x38),
        _field(dump, base, 0x10),
        _field(dump, base, 0x0C),
        _field(dump, base, 0x20),
        _field(dump, base, 0x1C),
        _field(dump, base, 0x28),
        _field(dump, base, 0x24),
        _field(dump, base, 0x3C),
        _field(dump, base, 0x34),
    )

    clamped = min(1.0, max(0.0, raw))
    radius_field = _field(dump, base, 0x60)
    remap_radius = math.sqrt(max(0.5, radius_field))
    ridge_gain = 1.0
    ridge_scale = _field(dump, base, 0x64)
    if ridge_scale > 1.0 and 0.0 < radius_field < 1.0:
        # FUN_14297c330 uses two radii: the main remap is floored at 0.5,
        # while ridge jitter uses sqrt(layer+0x60) without that floor.
        ridge_radius = math.sqrt(radius_field)
        jitter = ridge_noise_142b287c0(
            x, y, z, ridge_scale * freq, 3, hash_combined
        )
        ridge_gain = ridge_curve(
            (jitter - (1.0 - ridge_radius)) / ridge_radius,
            _field(dump, base, 0x5C),
        )
    remapped = (clamped - (1.0 - remap_radius)) * (1.0 / remap_radius) * ridge_gain

    terrace_count = _field(dump, base, 0x58)
    if terrace_count != 0.0:
        terrace_jitter = 0.0
        terrace_scale = _field(dump, base, 0x50)
        if terrace_scale != 0.0:
            terrace_jitter = ridge_noise_142b287c0(
                x, y, z, terrace_scale, 1, hash_combined + 1
            )
        scaled = terrace_count * remapped
        band = math.floor(scaled)
        frac = scaled - band
        terrace_curve = ridge_curve(frac, _field(dump, base, 0x54, "<i"))
        terraced = (terrace_curve + band) / terrace_count
        remapped = (remapped - terraced) * terrace_jitter + terraced

    quantized = math.floor(remapped * _field(dump, base, 0x40) * 1024.0 + 0.5) * 0.0009765625
    return TerrainLayerSample(
        enabled=True,
        raw=raw,
        clamped=clamped,
        remapped=remapped,
        quantized=quantized,
        hash_seed=hash_combined,
    )


def terrain_elevation_details(
    dump: bytes,
    position: tuple[float, float, float],
) -> tuple[float, dict[str, TerrainLayerSample]]:
    """Return FUN_14115b1a0 height and per-layer debug samples."""

    x, y, z = position
    seed64 = struct.unpack_from("<Q", dump, 0xAB0 - DUMP_START)[0]
    seed_hash = jenkins_voxel_seed_hash(seed64)
    layers = {
        name: evaluate_layer(dump, name, x, y, z, seed_hash)
        for name in ("e5c", "dd8", "ac0", "b44", "bc8", "c4c")
    }

    local30 = layers["e5c"].quantized
    local34 = max(0.0, layers["dd8"].quantized)
    if dump[0xEDC - DUMP_START]:
        local34 = (local30 / _field(dump, 0, 0xE9C)) * local34 + local30

    base_height = _field(dump, 0, 0x1140)
    fvar5 = fvar6 = base_height

    def blend(layer_name: str, sign_offset: int, current: float) -> float:
        value = layers[layer_name].quantized
        sign = dump[sign_offset - DUMP_START]
        if sign == 0:
            return max(current, value)
        reduced = current - value
        return current if current <= reduced else reduced

    if dump[0xB40 - DUMP_START]:
        fvar5 = blend("ac0", 0xB41, fvar6)
    fvar6 = fvar5
    if dump[0xBC4 - DUMP_START]:
        fvar6 = blend("b44", 0xBC5, fvar5)
    fvar5 = fvar6
    if dump[0xC48 - DUMP_START]:
        fvar5 = blend("bc8", 0xC49, fvar6)
    fvar6 = fvar5
    if dump[0xCCC - DUMP_START]:
        fvar6 = blend("c4c", 0xCCD, fvar5)

    return fvar6 + local34, layers


def terrain_elevation(
    dump: bytes,
    position: tuple[float, float, float],
) -> float:
    """Port of FUN_14115b1a0 for one world-space position."""

    height, _layers = terrain_elevation_details(dump, position)
    return height


__all__ = [
    "TerrainLayerSample",
    "fbm_14181f840",
    "jenkins_voxel_seed_hash",
    "ridge_noise_142b287c0",
    "terrain_elevation",
    "terrain_elevation_details",
    "terrain_noise3_f32",
]

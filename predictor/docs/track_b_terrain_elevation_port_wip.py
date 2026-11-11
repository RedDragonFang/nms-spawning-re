"""WIP port of FUN_14115b1a0 (terrain elevation).

Disassembly-verified argument wiring (see AGENTS.md rule 7 and
docs/track_b_terrain_elevation_port_next_session.md for the full trace),
with later fixes kept in this WIP until the port is promoted deliberately
to 4_seed_engine/. As of 2026-07-04 this reproduces the 60 live samples in
terrain_elevation_live_20260704.json to rounding-level error; slope/water
and sentinel-mode acceptance are still separate objectives.

Usage: python3 docs/track_b_terrain_elevation_port_wip.py
(run from repo root; loads data/crash_sites/fixtures/terrain_elevation_live_20260704.json)
"""
import argparse
import json
import math
from pathlib import Path
import struct

FIXTURE_PATH = (
    Path(__file__).resolve().parents[1]
    / "data" / "crash_sites" / "fixtures" / "terrain_elevation_live_20260704.json"
)

DUMP_START = 0xA80

LAYER_OFFSETS = {"e5c": 0xE5C, "dd8": 0xDD8, "ac0": 0xAC0, "b44": 0xB44, "bc8": 0xBC8, "c4c": 0xC4C}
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


def f32(v):
    return struct.unpack("<f", struct.pack("<f", v))[0]


def _load_tables():
    fixture = json.loads(FIXTURE_PATH.read_text())
    perm = bytes.fromhex(fixture["noise_perm_table_hex"])
    grad = bytes.fromhex(fixture["noise_gradient_table_hex"])
    grad_f = [struct.unpack_from("<4f", grad, i * 16) for i in range(16)]
    return fixture, perm, grad_f


FIXTURE, PERM, GRAD_F = _load_tables()


def perm_idx(x):
    return PERM[x & 0xFF]


def terrain_noise3_f32(position, octaves=2):
    x, y, z = position
    if octaves <= 0:
        return 0.0
    total = 0.0
    frequency = 1.0
    amplitude = 1.0
    amplitude_sum = 0.0

    def corner(hash_value, cx, cy, cz):
        t = f32(f32(f32(0.6 - f32(cx * cx)) - f32(cy * cy)) - f32(cz * cz))
        if t <= 0.0:
            return 0.0
        g = GRAD_F[hash_value & 0xF]
        # FUN_14181e8f0's gradient table entries use +4/+8/+0xc as X/Y/Z.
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
                f32(corner(perm_idx(perm_idx(perm_idx(k) + j) + i), x0, y0, z0))
                + f32(corner(perm_idx(perm_idx(perm_idx(k + k1) + j + j1) + i + i1), x1, y1, z1))
            )
            + f32(
                f32(corner(perm_idx(perm_idx(perm_idx(k + k2) + j + j2) + i + i2), x2, y2, z2))
                + f32(corner(perm_idx(perm_idx(perm_idx(k + 1) + j + 1) + i + 1), x3, y3, z3))
            )
        )
        total = f32(total + f32(f32(n * TERRAIN_NOISE_SCALE) * amplitude))
        amplitude_sum = f32(amplitude_sum + amplitude)
        frequency = f32(frequency * 2.0)
        amplitude = f32(amplitude * TERRAIN_NOISE_AMPLITUDE_DECAY)
    return f32(total / amplitude_sum)


def u32(x):
    return x & 0xFFFFFFFF


def c_roundf(v):
    return math.floor(v + 0.5) if v >= 0.0 else math.ceil(v - 0.5)


def c_rem(a, b):
    return a - math.trunc(a / b) * b


def ridge_noise_142b287c0(a, b, c, scale, threshold_index, hash_seed):
    offset_a = c_rem(hash_seed, 13) * 64.0
    offset_b = offset_a
    offset_c = c_rem(hash_seed, 17) * 64.0
    sample = (
        (a + offset_a) / scale,
        (b + offset_b) / scale,
        (c + offset_c) / scale,
    )
    value = terrain_noise3_f32(sample, octaves=threshold_index)
    low = RIDGE_THRESHOLDS[threshold_index * 2]
    high = RIDGE_THRESHOLDS[threshold_index * 2 + 1]
    return (value - low) / (high - low)


def ridge_curve(v, exponent):
    v = max(0.0, min(1.0, v))
    folded = v if v < 0.5 else 1.0 - v
    curved = math.pow(folded + folded, exponent) * 0.5
    return curved if v < 0.5 else 1.0 - curved


def jenkins_iVar4(seed64):
    # Port of FUN_14115b1a0 lines 24-39 (one-at-a-time jenkins hash of the
    # 64-bit voxel-gen seed at ctx+0xab0).
    uVar1 = seed64 & 0xFFFFFFFFFFFFFFFF
    uVar3 = u32((uVar1 & 0xFFFF) + 0x1B873593)
    uVar3 = u32(((uVar1 >> 5) & 0x7FFF800) ^ u32(uVar3 * 0x10000) ^ uVar3)
    uVar2 = (uVar1 >> 0x20) & 0xFFFFFFFF
    uVar3 = u32(uVar3 + (uVar2 & 0xFFFF) + (uVar3 >> 0xB))
    uVar3 = u32(((uVar2 >> 5) & 0x7FFF800) ^ u32(uVar3 * 0x10000) ^ uVar3)
    uVar3 = u32((uVar3 >> 0xB) + uVar3)
    uVar3 = u32(u32(uVar3 * 8) ^ uVar3)
    uVar3 = u32((uVar3 >> 5) + uVar3)
    uVar3 = u32(u32(uVar3 * 0x10) ^ uVar3)
    uVar3 = u32((uVar3 >> 0x11) + uVar3)
    uVar3 = u32(u32(uVar3 * 0x2000000) ^ uVar3)
    iVar4 = u32((uVar3 >> 6) + uVar3)
    if iVar4 & 0x80000000:
        iVar4 -= 1 << 32
    return iVar4


def fbm_14181f840(pos, octaves, p3, p4, p5, p6, p7, p8, p9, p10, p11, p12, p13, p14, p15, p16):
    """Disassembly-verified port of FUN_14181f840 (scalar analytic-
    derivative simplex fBm). See the next-session doc for the exact
    param_N -> layer-struct-offset mapping this was called with."""
    x, y, z = pos
    if octaves == 1:
        local104 = local100 = 1.0
        fVar19 = c_roundf(p4)
    else:
        local104 = local100 = 0.9
        fVar19 = c_roundf(p4)
        if octaves < 1:
            return 0.0
    rounded_p4 = fVar19

    p5 = p5 + p10
    local108 = local10c = local110 = local114 = 0.0
    local118 = local11c = local120 = local124 = 0.0
    local_res10 = 0.0
    localfc = 1.0
    local_f8 = 0.0

    fVar5 = max(0.0, fVar19)
    fVar6 = min(0.0, fVar19)

    def ffloor_round(v):
        iv = int(v)
        if v < iv:
            iv -= 1
        return iv

    for _ in range(octaves):
        fVar24 = y * localfc + local108
        fVar29 = x * localfc + local10c
        fVar23 = z * localfc + local_res10
        fVar19 = (fVar24 + fVar29 + fVar23) * 0.33333334

        iVar17 = ffloor_round(fVar19 + fVar29)
        iVar8 = ffloor_round(fVar19 + fVar24)
        uVar13 = ffloor_round(fVar19 + fVar23)

        fVar19 = (uVar13 + iVar8 + iVar17) * 0.16666667
        fVar29 = fVar29 - (iVar17 - fVar19)
        fVar24 = fVar24 - (iVar8 - fVar19)
        uVar9 = 1 if fVar24 <= fVar29 else 0
        fVar23 = fVar23 - (uVar13 - fVar19)
        uVar10 = 1 if fVar23 <= fVar24 else 0
        uVar15 = uVar10 & (uVar9 ^ 1)
        uVar7 = 1 if fVar29 <= fVar23 else 0
        uVar11 = uVar10 | (uVar9 ^ 1)
        uVar16 = uVar9 & (uVar7 ^ 1)
        uVar13b = uVar13 & 0xFF
        uVar9b = uVar9 | (uVar7 ^ 1)
        uVar14 = uVar7 & (uVar10 ^ 1)
        uVar7b = uVar7 | (uVar10 ^ 1)

        fVar42 = fVar29 - 0.5
        fVar43 = fVar24 - 0.5
        fVar44 = fVar23 - 0.5

        lVar1 = perm_idx(perm_idx(perm_idx(uVar13b) + iVar8) + iVar17) & 0xF
        fVar45 = (fVar29 - uVar16) + 0.16666667
        fVar46 = (fVar24 - uVar15) + 0.16666667
        fVar47 = (fVar23 - uVar14) + 0.16666667
        fVar39 = (fVar29 - uVar9b) + 0.33333334
        fVar40 = (fVar24 - uVar11) + 0.33333334
        fVar41 = (fVar23 - uVar7b) + 0.33333334

        c0 = max(0.0, 0.6 - (fVar43 * fVar43 + fVar42 * fVar42 + fVar44 * fVar44))
        c1 = max(0.0, 0.6 - (fVar40 * fVar40 + fVar39 * fVar39 + fVar41 * fVar41))
        c2 = max(0.0, 0.6 - (fVar46 * fVar46 + fVar45 * fVar45 + fVar47 * fVar47))
        c3 = max(0.0, 0.6 - (fVar24 * fVar24 + fVar29 * fVar29 + fVar23 * fVar23))

        lVar2 = perm_idx(perm_idx(perm_idx(uVar13b + uVar14) + uVar15 + iVar8) + uVar16 + iVar17) & 0xF
        lVar3 = perm_idx(perm_idx(perm_idx(uVar13b + uVar7b) + uVar11 + iVar8) + uVar9b + iVar17) & 0xF
        lVar4 = perm_idx(perm_idx(perm_idx((uVar13b + 1) & 0xFF) + iVar8 + 1) + iVar17 + 1) & 0xF

        fVar34, fVar36, fVar37, fVar38 = c0, c1, c2, c3
        fVar25, fVar26, fVar27, fVar28 = fVar34 * fVar34, fVar36 * fVar36, fVar37 * fVar37, fVar38 * fVar38
        fVar30, fVar31, fVar32, fVar33 = fVar25 * fVar25, fVar26 * fVar26, fVar27 * fVar27, fVar28 * fVar28

        g1, g2, g3, g4 = GRAD_F[lVar1], GRAD_F[lVar2], GRAD_F[lVar3], GRAD_F[lVar4]

        fVar19v = g4[2] * fVar43 + g4[1] * fVar42 + g4[3] * fVar44
        fVar20v = g3[2] * fVar40 + g3[1] * fVar39 + g3[3] * fVar41
        fVar21v = g2[2] * fVar46 + g2[1] * fVar45 + g2[3] * fVar47
        fVar22v = g1[2] * fVar24 + g1[1] * fVar29 + g1[3] * fVar23

        fVar25b = fVar19v * fVar34 * fVar25
        fVar26b = fVar20v * fVar36 * fVar26
        fVar27b = fVar21v * fVar37 * fVar27
        fVar28b = fVar22v * fVar38 * fVar28

        fVar34sum = (fVar20v * fVar31 + fVar19v * fVar30 + fVar22v * fVar33 + fVar21v * fVar32) * 28.0

        dX = fVar34sum * (
            (fVar27b * fVar45 + fVar28b * fVar29 + fVar26b * fVar39 + fVar25b * fVar42) * -8.0
            + fVar33 * g1[1] + fVar32 * g2[1] + fVar31 * g3[1] + fVar30 * g4[1]
        ) * 28.0
        noiseVal = (fVar34sum * fVar34sum - fVar34sum) * fVar5 + fVar34sum
        dY = fVar34sum * (
            (fVar27b * fVar46 + fVar28b * fVar24 + fVar26b * fVar40 + fVar25b * fVar43) * -8.0
            + fVar33 * g1[2] + fVar32 * g2[2] + fVar31 * g3[2] + fVar30 * g4[2]
        ) * 28.0
        dZ = fVar34sum * (
            (fVar27b * fVar47 + fVar28b * fVar23 + fVar26b * fVar41 + fVar25b * fVar44) * -8.0
            + fVar33 * g1[3] + fVar32 * g2[3] + fVar31 * g3[3] + fVar30 * g4[3]
        ) * 28.0

        local124 += dX * p8
        local120 += dY * p8
        local11c += dZ * p8
        local118 += dX * 0.8
        local114 += dY * 0.8
        local110 += dZ * 0.8
        local10c += dX * p3
        local108 += dY * p3
        local_res10 += dZ * p3
        localfc *= p9

        local_f8 += (1.0 / (local120 * local120 + local124 * local124 + local11c * local11c + 1.0)) * (
            ((1.0 - abs(fVar34sum)) * 0.6 - noiseVal) * abs(fVar6) + noiseVal
        ) * local100

        t = max(0.0, min(1.0, local_f8))
        blended = ((3.0 - (t + t)) * t * t * p5 - p5) * p6 + p5
        p5 = p10
        local104 = local104 * blended
        local100 = (1.0 - p7 / (local114 * local114 + local118 * local118 + local110 * local110 + 1.0)) * local104

    # Return-value shaping at the tail of FUN_14181f840. Earlier WIP notes
    # incorrectly treated these six stack arguments as dead; objdump shows
    # they remap local_f8 after the octave loop.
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


def layer_field(dump, base, off, fmt="<f"):
    return struct.unpack_from(fmt, dump, base + off - DUMP_START)[0]


def evaluate_layer_details(dump, name, x, y, z, iVar4):
    base = LAYER_OFFSETS[name]
    enable = dump[base + 0x80 - DUMP_START]
    if not enable:
        return {
            "enabled": False,
            "raw": 0.0,
            "clamped": 0.0,
            "remapped": 0.0,
            "quantized": 0.0,
        }
    hash_combined = iVar4 + LAYER_HASH_LITERAL[name]
    fVar25 = c_rem(hash_combined, 13) * 64.0
    fVar26 = c_rem(hash_combined, 17) * 64.0
    freq = layer_field(dump, base, 0x7C)
    inv_freq = 1.0 / freq
    qx = (fVar25 + x) * inv_freq
    qy = (fVar25 + y) * inv_freq
    qz = (fVar26 + z) * inv_freq

    octaves = struct.unpack_from("<i", dump, base + 0x14 - DUMP_START)[0]
    p3 = layer_field(dump, base, 0x18)
    p4 = layer_field(dump, base, 0x30)
    p5 = layer_field(dump, base, 0x04)
    p6 = layer_field(dump, base, 0x00)
    p7 = layer_field(dump, base, 0x2C)
    p8 = layer_field(dump, base, 0x38)
    p9 = layer_field(dump, base, 0x10)
    p10 = layer_field(dump, base, 0x0C)
    p11 = layer_field(dump, base, 0x20)
    p12 = layer_field(dump, base, 0x1C)
    p13 = layer_field(dump, base, 0x28)
    p14 = layer_field(dump, base, 0x24)
    p15 = layer_field(dump, base, 0x3C)
    p16 = layer_field(dump, base, 0x34)

    raw = fbm_14181f840(
        (qx, qy, qz),
        octaves,
        p3,
        p4,
        p5,
        p6,
        p7,
        p8,
        p9,
        p10,
        p11,
        p12,
        p13,
        p14,
        p15,
        p16,
    )

    # FUN_14297c330 remap.
    fVar2 = min(1.0, max(0.0, raw))
    radius_field = layer_field(dump, base, 0x60)
    remap_radius = max(0.5, radius_field)
    remap_radius = math.sqrt(remap_radius) if remap_radius >= 0 else -math.sqrt(-remap_radius)
    ridge_gain = 1.0
    ridge_scale = layer_field(dump, base, 0x64)
    ridge_exponent = layer_field(dump, base, 0x5C)
    if ridge_scale > 1.0 and 0.0 < radius_field < 1.0:
        ridge_radius = math.sqrt(radius_field)
        jitter = ridge_noise_142b287c0(
            x,
            y,
            z,
            ridge_scale * freq,
            3,
            hash_combined,
        )
        ridge_gain = ridge_curve((jitter - (1.0 - ridge_radius)) / ridge_radius, ridge_exponent)
    fVar3 = ridge_gain
    remapped = (fVar2 - (1.0 - remap_radius)) * (1.0 / remap_radius) * fVar3

    terrace_count = layer_field(dump, base, 0x58)
    if terrace_count != 0.0:
        terrace_jitter = 0.0
        terrace_scale = layer_field(dump, base, 0x50)
        if terrace_scale != 0.0:
            terrace_jitter = ridge_noise_142b287c0(x, y, z, terrace_scale, 1, hash_combined + 1)
        scaled = terrace_count * remapped
        band = math.floor(scaled)
        frac = scaled - band
        terrace_curve = ridge_curve(frac, struct.unpack_from("<i", dump, base + 0x54 - DUMP_START)[0])
        terraced = (terrace_curve + band) / terrace_count
        remapped = (remapped - terraced) * terrace_jitter + terraced

    quant_scale = layer_field(dump, base, 0x40)
    v = remapped * quant_scale * 1024.0 + 0.5
    vi = math.floor(v)
    quantized = (vi - (1 if v < vi else 0)) * 0.0009765625
    return {
        "enabled": True,
        "raw": raw,
        "clamped": fVar2,
        "remapped": remapped,
        "quantized": quantized,
        "hash": hash_combined,
        "offset13": fVar25,
        "offset17": fVar26,
    }


def evaluate_layer(dump, name, x, y, z, iVar4):
    return evaluate_layer_details(dump, name, x, y, z, iVar4)["quantized"]


def terrain_elevation(dump, x, y, z):
    """Port of FUN_14115b1a0 itself (already fully read, high confidence)."""
    seed64 = struct.unpack_from("<Q", dump, 0xAB0 - DUMP_START)[0]
    iVar4 = jenkins_iVar4(seed64)

    local30 = evaluate_layer(dump, "e5c", x, y, z, iVar4)
    local34 = evaluate_layer(dump, "dd8", x, y, z, iVar4)
    local34 = max(0.0, local34)
    if dump[0xEDC - DUMP_START]:
        e9c = struct.unpack_from("<f", dump, 0xE9C - DUMP_START)[0]
        local34 = (local30 / e9c) * local34 + local30

    base_height = struct.unpack_from("<f", dump, 0x1140 - DUMP_START)[0]
    fVar5 = fVar6 = base_height

    def blend(layer_name, sign_off, current):
        val = evaluate_layer(dump, layer_name, x, y, z, iVar4)
        sign = dump[sign_off - DUMP_START]
        if sign == 0:
            return max(current, val)
        r = current - val
        return current if current <= r else r

    if dump[0xB40 - DUMP_START]:
        fVar5 = blend("ac0", 0xB41, fVar6)
    fVar6 = fVar5
    if dump[0xBC4 - DUMP_START]:
        fVar6 = blend("b44", 0xBC5, fVar5)
    fVar5 = fVar6
    if dump[0xC48 - DUMP_START]:
        fVar5 = blend("bc8", 0xC49, fVar6)
    fVar6 = fVar5
    if dump[0xCCC - DUMP_START]:
        fVar6 = blend("c4c", 0xCCD, fVar5)

    return fVar6 + local34


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--debug-layers",
        action="store_true",
        help="Print raw/remapped/quantized values for each active layer.",
    )
    args = parser.parse_args()

    caps = FIXTURE["captures"]
    diffs = []
    base_height_hits = 0
    for c in caps:
        dump = bytes.fromhex(c["ctx_dump_hex"])
        x, y, z = c["pos"]
        predicted = terrain_elevation(dump, x, y, z)
        diff = predicted - c["height"]
        diffs.append(diff)
        base_height = struct.unpack_from("<f", dump, 0x1140 - DUMP_START)[0]
        if abs(predicted - base_height) < 1e-5:
            base_height_hits += 1
        print(f"ctx={c['ctx']:#x} real={c['height']:8.2f} pred={predicted:8.2f} diff={diff:8.2f}")
        if args.debug_layers:
            seed64 = struct.unpack_from("<Q", dump, 0xAB0 - DUMP_START)[0]
            iVar4 = jenkins_iVar4(seed64)
            for name in ("dd8", "ac0", "b44", "bc8", "c4c"):
                detail = evaluate_layer_details(dump, name, x, y, z, iVar4)
                if detail["enabled"]:
                    print(
                        f"  {name}: raw={detail['raw']: .6f} "
                        f"clamp={detail['clamped']: .6f} "
                        f"remap={detail['remapped']: .6f} "
                        f"q={detail['quantized']: .2f}"
                    )
    n = len(diffs)
    print(f"\n{n} samples, mean diff {sum(diffs)/n:.2f}, "
          f"exact-base-height count {base_height_hits}")


if __name__ == "__main__":
    main()

"""Galaxy-map region generator (FUN_141391480, build 26540391): system count per region.

A system index is valid for a portal iff it is below this count (FUN_14081ebd0);
purple systems (1000..1064) are separate. The count is

    0                                    inside the galactic core gap (|region| < 8)
    max(P, 122) + G                      otherwise

P = stars along the region's transit paths (FUN_1413945b0 segments), walked with
    steps of 5..10 units; topped up to 1 black hole + 1 Atlas + 120 guide stars.
G = cells of a 19x19x19 grid whose fbm noise beats 0.68 (x1.2 when the RNG
    percentage roll after the path stage is below 15).
"""
import math
import struct

import numpy as np

import galaxy_noise as gn
from prng import fmix64_stafford02

F = np.float32
K = 0x5A76F899
M32 = 0xFFFFFFFF
N32 = 2.3283064370807974e-10

# Generation constants (blended GcGalaxyGenerationSetupData and region attributes,
# read from the running game; identical for every region).
CORE_GAP = 8.0                 # DAT_14533d814
GUIDE, BLACKHOLE, ATLAS = 120, 1, 1
STEP_MIN, STEP_MAX = F(5.0), F(10.0)   # TransitPopulationDistanceRange
PATH_GATE = F(0.0)             # [rbp+0x590]; the path stage runs when < 0.7 (see SETUP)
NOISE_SCALE = F(0.15)          # [rbp+0x59c]
LACUNARITY, GAIN, OCTAVES = F(1.25), F(0.9), 4
THRESHOLD = F(0.68)            # [rbp+0x5d4]
THRESHOLD_BOOST = F(1.2)       # 0x144bf7530
BOOST_PCT = 15                 # (int)[rbp+0x5cc]
CELL = F(5.263158)
GRID = 19
G_OFF = F(-47.368420)          # 0x146fb27f0 (x, y, z)
SCALE50 = F(50.0)


def _f(x):
    return struct.unpack("<f", struct.pack("<f", float(x)))[0]


def _u(lo):
    """32-bit draw -> float32 via double, as cvtsi2sd/mulsd/cvtpd2ps."""
    return F(lo * N32)


class _Rng:
    def __init__(self, s0, s1):
        self.s0, self.s1 = s0 & M32, s1 & M32

    @classmethod
    def scrambled(cls, v):
        lo, hi = v & M32, (v >> 32) & M32
        return cls(lo + (lo == 0), (((lo >> 16) | (lo << 16)) & M32) ^ hi ^ lo)

    def shuffle(self):
        w = self.s0 * K + self.s1
        self.s0, self.s1 = w & M32, (w >> 32) & M32
        return self.s0


def region_address(x, y, z, galaxy=0):
    return (x & 0xFFF) | (z & 0xFFF) << 12 | (y & 0xFF) << 24 | (galaxy & 0xFF) << 32


def inside_core(x, y, z):
    d = math.sqrt(float(x * x + y * y + z * z))
    return float(int(d) & M32) < CORE_GAP


def _face_hash(primary, other):
    """32-bit Hsieh-style hash of a face (FUN_1413945b0)."""
    v = (primary - 0x80000000) & M32
    if primary >= 0:
        r8 = v | 0xFFFFFFFF00000000           # sign-extended negative int32
    else:
        r8 = v & 0x7FFFFFFF
    h = ((r8 & 0xFFFF) + (other & M32)) & M32
    t = ((r8 & M32) >> 5) & 0x7FFF800
    h = (t ^ (h << 16) ^ h) & M32
    hi = (r8 >> 32) & M32
    h2 = (h + (hi & 0xFFFF) + (h >> 11)) & M32
    t2 = (hi >> 5) & 0x7FFF800
    h = (t2 ^ ((h2 << 16) & M32) ^ h2) & M32
    h = (h + (h >> 11)) & M32
    h ^= (h << 3) & M32
    h = (h + (h >> 5)) & M32
    h ^= (h << 4) & M32
    h = (h + (h >> 17)) & M32
    h ^= (h << 25) & M32
    h = (h + (h >> 6)) & M32
    return h


def path_segments(x, y, z, galaxy=0):
    """FUN_1413945b0: transit path segments of a region, scaled to -50..50."""
    pts, face_idx = [], [0] * 6
    adj = {}                                   # adj[(point, face)] -> int (-2 none, -1 self)
    faces = ((z - 1, x ^ y), (z, x ^ y), (y - 1, x ^ z), (y, x ^ z), (x - 1, z ^ y), (x, z ^ y))
    for f, (prim, other) in enumerate(faces):
        h = _face_hash(prim, other)
        s0 = h + (h == 0)
        s1 = (((h >> 16) | (h << 16)) & M32) ^ h
        w = s0 * K + s1
        u1 = _u(w & M32)
        u2 = _u(((w & M32) * K + (w >> 32)) & M32)
        n = len(pts)
        face_idx[f] = n
        for j in range(6):
            adj[(n, j)] = -2
        adj[(n, f)] = -1
        p = [(u1, u2, F(-1), F(1)), (u1, u2, F(1), F(1)), (u1, F(-1), u2, F(1)),
             (u1, F(1), u2, F(1)), (F(-1), u1, u2, F(1)), (F(1), u1, u2, F(1))][f]
        pts.append(np.array(p, dtype=F))
    for i in range(1, 6):
        a = face_idx[i - 1]
        for j in range(i, 6):
            b = face_idx[j]
            d = pts[a] - pts[b]
            sq = d * d
            dist = F(math.sqrt(F(sq[2] + F(sq[1] + sq[0]))))
            if not (F(1.0) < dist):
                adj[(a, j)] = b
                adj[(b, i - 1)] = a
    # centre point from the region RNG
    key = (((galaxy & 0xFF) << 20 | (y & 0xFF) << 12 | (z & 0xFFF)) << 12) | (x & 0xFFF)
    h = fmix64_stafford02(key)
    r = _Rng.scrambled(h)
    lo1 = r.shuffle(); lo2 = r.shuffle(); lo3 = r.shuffle()
    c = len(pts)
    for j in range(6):
        adj[(c, j)] = -2
    pts.append(np.array([_u(lo1) - F(0.5), _u(lo2) - F(0.5), _u(lo3) - F(0.5), F(1.0)], dtype=F))
    for i in range(1, 6):
        a = face_idx[i - 1]
        for j in range(i, 6):
            b = face_idx[j]
            if adj[(a, j)] == -2:
                adj[(a, j)] = c
                adj[(c, i - 1)] = a
            else:
                adj[(c, j)] = a
            if adj[(b, i - 1)] == -2:
                adj[(b, i - 1)] = c
                adj[(c, j)] = b
            else:
                adj[(c, i - 1)] = b
    segs, seen = [], set()
    for a in range(6):
        for f in range(6):
            b = adj[(a, f)]
            if b == -1:
                continue
            if ((b << 16) | a) in seen or ((a << 16) | b) in seen:
                continue
            pb = pts[b] if 0 <= b < len(pts) else None
            if pb is None:
                raise ValueError(f"segment to invalid point {b}")
            segs.append((pts[a] * SCALE50, pb * SCALE50))
            seen.add((b << 16) | a)
            seen.add((a << 16) | b)
    return segs


def _len3(v):
    sq = v * v
    return F(sq[2] + F(sq[1] + sq[0]))


def path_stage(rng, segs, target):
    """Walk the segments; returns stars placed (P plus top-up)."""
    def star():
        for _ in range(5):                    # FUN_141393ca0
            rng.shuffle()
    n = 0
    for p0, p1 in segs:
        L2 = _len3(p1 - p0)
        L = F(0.0) if L2 == 0 else F(math.sqrt(L2))
        t0 = F(F(1.0) / F(L / STEP_MIN))
        rng_span = F(F(1.0) / F(L / STEP_MAX))
        if not (F(1.0) >= t0):
            continue
        span = F(rng_span - t0)
        t = t0
        while True:
            star()
            n += 1
            u = _u(rng.shuffle())
            t = F(t + F(F(u * span) + t0))
            if not (F(1.0) >= t):
                break
    while n < target:
        rng.shuffle()                        # segment pick
        rng.shuffle()                        # position
        star()
        n += 1
    return n


def grid_count(x, y, z, threshold):
    xr, yr, zr = F(F(x) * F(0.1)), F(F(y) * F(0.1)), F(F(z) * F(0.1))
    idx = np.arange(GRID, dtype=F) * CELL
    I, J, Kk = np.meshgrid(idx, idx, idx, indexing="ij")
    cx = (I + F(0.0)) + G_OFF
    cy = (J + F(0.0)) + G_OFF
    cz = (Kk + F(0.0)) + G_OFF
    X = (cx + xr) * NOISE_SCALE
    Y = (yr + cy) * NOISE_SCALE
    Z = (zr + cz) * NOISE_SCALE
    v = gn.fbm3(X, Y, Z, OCTAVES, LACUNARITY, GAIN)
    return int(np.count_nonzero(v > threshold))


def region_system_count(x, y, z, galaxy=0, detail=False):
    if inside_core(x, y, z):
        return (0, {}) if detail else 0
    rng = _Rng.scrambled(region_address(x, y, z, galaxy))
    rng.shuffle()
    target = GUIDE + BLACKHOLE + ATLAS
    p = path_stage(rng, path_segments(x, y, z, galaxy), target) if PATH_GATE < F(0.7) else 0
    pct = (rng.shuffle() * 100) >> 32
    thr = F(THRESHOLD * THRESHOLD_BOOST) if pct < BOOST_PCT else THRESHOLD
    g = grid_count(x, y, z, thr)
    if detail:
        return p + g, {"path": p, "grid": g, "pct": pct, "threshold": float(thr)}
    return p + g

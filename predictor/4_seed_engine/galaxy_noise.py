"""Galaxy-map noise from NMS.exe build 26540391, vectorised in float32 (numpy).

simplex3(x, y, z)  FUN_142deb290  3D simplex noise with analytic derivatives
fbm3(x, y, z, ...) FUN_142dea720  derivative-damped fractal sum over octaves

The order of every float32 operation follows the SSE code (lanes = the four
simplex corners; horizontal sums are (c0 + c1) + (c2 + c3)). numpy float32
arithmetic is IEEE single precision without FMA, like the game's SSE code.
"""
import numpy as np

F = np.float32
# Ken Perlin's permutation (DAT_1450f7730, 512 ints = the 256 table twice)
_P256 = [151, 160, 137, 91, 90, 15, 131, 13, 201, 95, 96, 53, 194, 233, 7, 225, 140, 36, 103, 30, 69, 142,
         8, 99, 37, 240, 21, 10, 23, 190, 6, 148, 247, 120, 234, 75, 0, 26, 197, 62, 94, 252, 219, 203, 117,
         35, 11, 32, 57, 177, 33, 88, 237, 149, 56, 87, 174, 20, 125, 136, 171, 168, 68, 175, 74, 165, 71,
         134, 139, 48, 27, 166, 77, 146, 158, 231, 83, 111, 229, 122, 60, 211, 133, 230, 220, 105, 92, 41,
         55, 46, 245, 40, 244, 102, 143, 54, 65, 25, 63, 161, 1, 216, 80, 73, 209, 76, 132, 187, 208, 89,
         18, 169, 200, 196, 135, 130, 116, 188, 159, 86, 164, 100, 109, 198, 173, 186, 3, 64, 52, 217, 226,
         250, 124, 123, 5, 202, 38, 147, 118, 126, 255, 82, 85, 212, 207, 206, 59, 227, 47, 16, 58, 17, 182,
         189, 28, 42, 223, 183, 170, 213, 119, 248, 152, 2, 44, 154, 163, 70, 221, 153, 101, 155, 167, 43,
         172, 9, 129, 22, 39, 253, 19, 98, 108, 110, 79, 113, 224, 232, 178, 185, 112, 104, 218, 246, 97,
         228, 251, 34, 242, 193, 238, 210, 144, 12, 191, 179, 162, 241, 81, 51, 145, 235, 249, 14, 239, 107,
         49, 192, 214, 31, 181, 199, 106, 157, 184, 84, 204, 176, 115, 121, 50, 45, 127, 4, 150, 254, 138,
         236, 205, 93, 222, 114, 67, 29, 24, 72, 243, 141, 128, 195, 78, 66, 215, 61, 156, 180]
PERM = np.array(_P256 * 2 + [_P256[0]], dtype=np.int64)  # +1 guard for the +1 corner
# gradient table at 0x145a02b70 (runtime-filled; read from a live snapshot)
GRAD = np.array([(1, 0, 1), (0, 1, 1), (-1, 0, 1), (0, -1, 1), (1, 0, -1), (0, 1, -1), (-1, 0, -1),
                 (0, -1, -1), (1, -1, 0), (1, 1, 0), (-1, 1, 0), (-1, -1, 0), (1, 0, 1), (-1, 0, 1),
                 (0, 1, -1), (0, -1, -1)], dtype=F)

_F3, _G3, _H, _T = F(0.33333334), F(0.16666667), F(0.5), F(0.6)


def _floor(v):
    t = v.astype(np.int32).astype(F)   # cvttps2dq / cvtdq2ps
    return t - np.where(v < t, F(1), F(0))


def simplex3(x, y, z):
    """(value, dx, dy, dz) as float32 arrays."""
    x, y, z = (np.asarray(a, dtype=F) for a in (x, y, z))
    s = (x + y) + z
    i = _floor(x + s * _F3)
    j = _floor(y + s * _F3)
    k = _floor(z + s * _F3)
    t = ((i + j) + k) * _G3
    x0 = x - (i - t)
    y0 = y - (j - t)
    z0 = z - (k - t)
    a = x0 < z0
    b = z0 <= x0
    c = z0 <= y0
    d = y0 <= x0
    e = y0 < z0
    i1 = (b | c) & d
    j1 = ~e & ~d
    k1 = ((~b & ~c) ^ e) & d ^ e
    i2 = (~a & ~e) | d
    j2 = ~(~c & d)
    u = a | e
    k2 = ((~c ^ u) & d) ^ u
    cx = [x0, (x0 - i1.astype(F)) + _G3, (x0 - i2.astype(F)) + _F3, (x0 - F(1)) + _H]
    cy = [y0, (y0 - j1.astype(F)) + _G3, (y0 - j2.astype(F)) + _F3, (y0 - F(1)) + _H]
    cz = [z0, (z0 - k1.astype(F)) + _G3, (z0 - k2.astype(F)) + _F3, (z0 - F(1)) + _H]
    ii = i.astype(np.int64) & 0xFF
    jj = j.astype(np.int64) & 0xFF
    kk = k.astype(np.int64) & 0xFF
    P = PERM
    g = [P[P[P[kk] + jj] + ii] & 15,
         P[ii + i1 + P[jj + j1 + P[kk + k1]]] & 15,
         P[ii + i2 + P[jj + j2 + P[kk + k2]]] & 15,
         P[1 + ii + P[1 + jj + P[1 + kk]]] & 15]
    n, ax, ay, az, bx, by, bz = [], [], [], [], [], [], []
    for c_ in range(4):
        X, Y, Z = cx[c_], cy[c_], cz[c_]
        tt = np.maximum(((_T - X * X) - Y * Y) - Z * Z, F(0))
        t2 = tt * tt
        t4 = t2 * t2
        gx, gy, gz = GRAD[g[c_], 0], GRAD[g[c_], 1], GRAD[g[c_], 2]
        dot = (gx * X + gy * Y) + gz * Z
        n.append(dot * t4)
        t3d = dot * (t2 * tt)
        ax.append(t3d * X); ay.append(t3d * Y); az.append(t3d * Z)
        bx.append(gx * t4); by.append(gy * t4); bz.append(gz * t4)
    hs = lambda v: (v[0] + v[1]) + (v[2] + v[3])
    m8, k28 = F(-8.0), F(28.0)
    value = hs(n) * k28
    dx = (hs(ax) * m8 + hs(bx)) * k28
    dy = (hs(ay) * m8 + hs(by)) * k28
    dz = (hs(az) * m8 + hs(bz)) * k28
    return value, dx, dy, dz


def fbm3(x, y, z, octaves, lacunarity, gain):
    """FUN_142dea720: 0.5 + sum(amp * n / (1 + |sum of derivatives|^2))."""
    x, y, z = (np.asarray(a, dtype=F) for a in (x, y, z))
    out = np.full(x.shape, F(0.5), dtype=F)
    sx = np.zeros_like(x); sy = np.zeros_like(x); sz = np.zeros_like(x)
    freq, amp = F(1.0), F(1.0)
    lac, gn = F(lacunarity), F(gain)
    for _ in range(int(octaves)):
        v, dx, dy, dz = simplex3(freq * x, freq * y, freq * z)
        a = v * amp
        sx = dx + sx; sy = dy + sy; sz = dz + sz
        freq = freq * lac
        amp = amp * gn
        den = (sz * sz + (sy * sy + sx * sx)) + F(1.0)
        out = out + a / den
    return out

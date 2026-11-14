"""Vectorised building-site scan: every Voronoi site of a planet in ~0.1 s.

A numpy re-statement of three scalar ports in crash_sites.py, used when a whole
planet has to be rolled (about 440k sites on a large planet):

  enumerate_building_sector_ids      lattice cell -> jittered cube point -> 64-bit site id
  sector_selector_rng_seed           site id -> selector RNG seed
  select_primary_building_for_sector two shuffles -> table slot + probability roll

Nothing new is modelled here. `validate_crash_sites.validate_vector_scan`
checks it against the scalar code site by site, and the scalar code stays the
reference for anything read from a decompile.
"""
from __future__ import annotations

import numpy as np

import crash_sites as cs

_M32 = np.uint64(0xFFFFFFFF)
_K1 = np.uint64(0x64DD81482CBD31D7)
_K2 = np.uint64(0xE36AA5C613612997)
_MIX = np.uint64(cs.BUILD_MIX_K)
_S33, _S47 = np.uint64(33), np.uint64(cs.BUILD_MIX_SHIFT)
_RNG_K = np.uint64(0x5A76F899)
_JITTER = np.float32(cs.TERRAIN_JITTER)

_U = np.array(cs.FACE_U, dtype=np.int64)
_V = np.array(cs.FACE_V, dtype=np.int64)
_N = np.array(cs.FACE_NORMAL, dtype=np.int64)
# Sublattice a +edge cell falls into: the face whose normal equals the walk axis.
_SUB_U = [cs._terrain_classify_sublattice(u) for u in cs.FACE_U]
_SUB_V = [cs._terrain_classify_sublattice(v) for v in cs.FACE_V]


def _u32(a):
    return a.astype(np.uint64) & _M32


def _jitter_word(value_i64):
    """_terrain_jitter_word on small integers (exact in f32)."""
    bits = value_i64.astype(np.float32).view(np.uint32).astype(np.uint64)
    w = ((((bits ^ np.uint64(cs.TERRAIN_HASH_XOR)) >> np.uint64(16)) ^ bits) * np.uint64(9)) & _M32
    return (((w >> np.uint64(4)) ^ w) * np.uint64(0x1B873593)) & _M32


def _jitter_float(word):
    bits = (((word >> np.uint64(15)) ^ word) & np.uint64(0x7FFFFF)) | np.uint64(0x3F800000)
    return bits.astype(np.uint32).view(np.float32) - np.float32(1.0)


def _hash_component(v_f32):
    bits = v_f32.view(np.uint32).astype(np.uint64)
    low = (v_f32 * np.float32(-2.0)).view(np.uint32).astype(np.uint64)
    h = ((bits >> np.uint64(1)) ^ ((bits << np.uint64(32)) | low)) * _K1
    h = ((h >> _S33) ^ h) * _K2
    return h


def lattice(voronoi_divisions: float):
    """All distinct lattice cells: (face, i, j, cell[n,3] int64, sub_index).

    Same order and de-duplication as crash_sites.enumerate_building_sector_ids.
    """
    g = int(cs._building_grid_scale(voronoi_divisions))
    r = np.arange(-g, g + 1, dtype=np.int64)
    ii, jj = (a.ravel() for a in np.meshgrid(r, r, indexing="ij"))
    faces, I, J, cells, subs = [], [], [], [], []
    for f in range(6):
        cells.append(ii[:, None] * _U[f] + jj[:, None] * _V[f] + g * _N[f])
        subs.append(np.where(ii == g, _SUB_U[f], np.where(jj == g, _SUB_V[f], f)))
        faces.append(np.full(ii.shape, f, dtype=np.int64))
        I.append(ii)
        J.append(jj)
    face, I, J = np.concatenate(faces), np.concatenate(I), np.concatenate(J)
    cell, sub = np.concatenate(cells), np.concatenate(subs)
    span = np.int64(2 * g + 3)
    key = (((cell[:, 0] + g) * span + (cell[:, 1] + g)) * span + (cell[:, 2] + g)) * 6 + sub
    _, first = np.unique(key, return_index=True)
    first.sort()
    return face[first], I[first], J[first], cell[first], sub[first]


def site_ids(cell, sub, voronoi_sector_seed: int):
    """(cube[n,3] float32, site id uint64) for lattice cells."""
    x, y, z = cell[:, 0], cell[:, 1], cell[:, 2]
    words = (_jitter_word(y * 57 + x + z * 113),
             _jitter_word(y * 113 + x * 57 + z),
             _jitter_word(x * 113 + y + z * 57))
    spread = (_U + _V)[sub].astype(np.float32)          # per site, per axis: -1, 0 or 1
    cube = np.empty(cell.shape, dtype=np.float32)
    for axis in range(3):
        jitter = _jitter_float(words[axis]) * _JITTER
        cube[:, axis] = spread[:, axis] * jitter + cell[:, axis].astype(np.float32)
    xh = _hash_component(np.ascontiguousarray(cube[:, 0]))
    xh = (xh >> _S33) ^ xh
    yh = _hash_component(np.ascontiguousarray(cube[:, 1]))
    zh = _hash_component(np.ascontiguousarray(cube[:, 2]))

    def fold(v, mixed):
        h = (v ^ mixed) * _MIX
        h = ((h >> _S47) ^ h ^ mixed) * _MIX
        return ((h >> _S47) ^ h) * _MIX

    mixed = fold((yh >> _S33) ^ yh, xh)
    mixed = fold((zh >> _S33) ^ zh, mixed)
    return cube, fold(np.uint64(int(voronoi_sector_seed) & 0xFFFFFFFF), mixed)


def surface_positions(cube, sub, planet_radius: float, voronoi_divisions: float):
    """Site positions on the sphere, float32 [n,3] (crash_sites._terrain_cube_to_surface)."""
    g = np.float32(cs._building_grid_scale(voronoi_divisions))
    n = np.array(cs.FACE_NORMAL, dtype=np.float32)[sub]
    d3 = cube / g
    d = (d3[:, 1] * n[:, 1] + d3[:, 0] * n[:, 0]) + d3[:, 2] * n[:, 2]
    d3 = d3 / np.where(d != 0, d, np.float32(1.0))[:, None]
    sq = d3 * d3
    axis = np.abs(n).argmax(axis=1)                       # the face normal's axis
    # the two tangent squares, added in native order: x-face z+y, y-face z+x, z-face y+x
    first = np.where(axis == 2, sq[:, 1], sq[:, 2])
    second = np.where(axis == 0, sq[:, 1], sq[:, 0])
    d3 = d3 / np.sqrt((first + second) + np.float32(1.0))[:, None]
    d3 = d3 * d[:, None]
    length = np.sqrt((d3[:, 1] * d3[:, 1] + d3[:, 0] * d3[:, 0]) + d3[:, 2] * d3[:, 2])
    return (d3 / length[:, None]) * np.float32(planet_radius)


def lat_long(surface):
    """(latitude, longitude) in degrees, the in-game convention."""
    p = surface.astype(np.float64)
    r = np.sqrt((p * p).sum(axis=1))
    return (np.degrees(np.arcsin(np.clip(p[:, 1] / r, -1.0, 1.0))),
            np.degrees(np.arctan2(p[:, 0], p[:, 2])))


def slot_rolls(ids):
    """(table slot 0..999, probability roll) per site id (FUN_1414d5d10's two draws)."""
    low, high = ids & _M32, ids >> np.uint64(32)
    rot = ((low >> np.uint64(16)) | (low << np.uint64(16))) & _M32
    seed = (low + (low == 0)) * _RNG_K + (rot ^ high ^ low)
    s0, s1 = seed & _M32, seed >> np.uint64(32)
    w = s0 * _RNG_K + s1
    a, s1 = w & _M32, w >> np.uint64(32)
    b = (a * _RNG_K + s1) & _M32
    unit = lambda v: (v.astype(np.float64) * cs.SLOT_ROLL_NORMALIZER).astype(np.float32)
    slot = (unit(a).astype(np.float64) * cs.SLOT_ROLL_SCALE).astype(np.float32).astype(np.int64)
    return slot, unit(b).astype(np.float64)


def table_arrays(table):
    """Placement table -> (building index, probability, enabled) arrays."""
    return (np.array([c.building_index for c in table], dtype=np.int64),
            np.array([c.probability for c in table], dtype=np.float64),
            np.array([c.enabled for c in table], dtype=bool))


def scan(voronoi_sector_seed: int, voronoi_divisions: float, table, planet_radius: float | None = None):
    """Roll every site. Returns a dict of arrays, one row per accepted site:
    face, i, j, id (uint64), slot, building_class (slot // 10), plus `total`;
    with `planet_radius` also position (float32 [n,3]), lat and long.

    Positions come straight from the site's own feature point. The three
    representations of the two cube-corner cells (+g,-g,+g) and (-g,+g,-g) lie
    within a few metres of each other, so those can show as near-duplicates.
    """
    face, i, j, cell, sub = lattice(voronoi_divisions)
    cube, ids = site_ids(cell, sub, voronoi_sector_seed)
    slot, roll = slot_rolls(ids)
    index, probability, enabled = table_arrays(table)
    ok = enabled[slot] & (probability[slot] > roll) & (index[slot] != -1)
    out = {"total": int(ids.size), "face": face[ok], "i": i[ok], "j": j[ok], "id": ids[ok],
           "slot": slot[ok], "building_class": slot[ok] // cs.PLACEMENT_TABLE_SLOTS}
    if planet_radius is not None:
        out["position"] = surface_positions(cube[ok], sub[ok], planet_radius, voronoi_divisions)
        out["lat"], out["long"] = lat_long(out["position"])
    return out


def first_draw(seeds):
    """First shuffle word of cTkPersonalRNG.reseed_scrambled(seed), per seed."""
    low, high = seeds & _M32, seeds >> np.uint64(32)
    rot = ((low >> np.uint64(16)) | (low << np.uint64(16))) & _M32
    return ((low + (low == 0)) * _RNG_K + (rot ^ high ^ low)) & _M32


def weighted_types(seeds, weights):
    """ships.weighted_ship_class on scrambled(seed), per seed (FUN_1415d9c40's walk)."""
    w = np.array(weights, dtype=np.float32)
    total = np.float32(0.0)
    for v in w:
        total = np.float32(total + v)
    threshold = (first_draw(seeds).astype(np.float64) / 4294967296.0).astype(np.float32) * total
    out = np.full(seeds.shape, len(w) - 1, dtype=np.int64)
    done = np.zeros(seeds.shape, dtype=bool)
    for k, v in enumerate(w):
        hit = ~done & (threshold <= v)
        out[hit] = k
        done |= hit
        threshold = threshold - v
    return out


def second_draw(seeds):
    """Second shuffle word of cTkPersonalRNG.reseed_scrambled(seed), per seed."""
    low, high = seeds & _M32, seeds >> np.uint64(32)
    rot = ((low >> np.uint64(16)) | (low << np.uint64(16))) & _M32
    w = (low + (low == 0)) * _RNG_K + (rot ^ high ^ low)
    s0, s1 = w & _M32, w >> np.uint64(32)
    return (s0 * _RNG_K + s1) & _M32


def pool_picks(seeds, types, pool_types):
    """Index into the system pool of the crashed ship at each site.

    After the type roll, the next draw of scrambled(site id) picks one of the
    pool's ships of that type: k = (s0 * n) >> 32. -1 when the pool has none.

    That draw is the same one the slot roll used to make the site a
    DistressSignal (slots 200..209), so it is always about 0.200..0.210 here:
    k = 1 when the type has 7 pool ships, 0 when it has 3. In effect every
    crashed ship of a type in a system is the same design. 2/2 in game (each
    a 1-in-7 chance): a visited Shuttle's live resource seed and a claimed
    Fighter's name.
    """
    pool_types = np.asarray(pool_types)
    draw = second_draw(seeds)
    out = np.full(seeds.shape, -1, dtype=np.int64)
    for t in np.unique(types):
        members = np.nonzero(pool_types == t)[0]
        if not members.size:
            continue
        sel = types == t
        k = ((draw[sel] * np.uint64(members.size)) >> np.uint64(32)).astype(np.int64)
        out[sel] = members[k]
    return out

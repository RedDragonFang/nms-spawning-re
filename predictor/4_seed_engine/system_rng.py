"""System generator, address -> civilian ship pool, fully offline (build 26540391).

cGcSolarSystemGenerator (FUN_141680920) seeds its object RNG (+0x510) with
reseed_scrambled(packed UA) twice:

1. At the start (generator line 208). FUN_141683ec0 draws the body layout
   from it straight away (draw 0 = start azimuth):
     per base non-moon body: azimuth step, elevation, radial growth (3 draws);
     per base parent with moons: Fibonacci rotation (1 draw); then 1 draw;
     additional bodies use a copy of the state (same 3 draws each), then
     their moons' rotations. Positions are floor()ed f32 world coordinates.
   (Verified: all 10 bodies of two live systems, <=1.4 units; the game uses its own
   sin/cos FUN_1402014e0/15c0, so floor() can differ by 1.)

2. In FUN_141683e60 (generator line 403). From there to the civilian pool:
     C_PREFIX (38) shuffles  FUN_141686400, FUN_141687120, NEAR_STATION locators
     per base body p (moons included, additional bodies excluded),
     FUN_141688bb0 ATTRACT_%i loop:
       1 draw: k = GenInt[30, 65]
       per attempt 4 draws: z, angle, distance, type roll (<5 % -> type 3);
       accepted (no overlap with any body sphere, radius*1.5, +500) -> 1 more
       (mirror roll, <20 %).
     TAIL (3) shuffles       generator lines 424-441
     pool: per ship type (race weight row), count = max(1, trunc(20*w/sum+0.5)),
     one GenSeed each; types 0 and 5 skipped.
   (Verified: 348 attractor positions <=1.1, both pool starts, the 21-entry
    pools of both systems, and solar+0x2490.)

The sentinel seed solar+0x2490 is the GenSeed 84 shuffles after the pool start.
Runtime globals were read from live .data / heap (build 26540391); see GLOBALS.
"""

import math

import ships
from prng import cTkPersonalRNG
import galaxy

f32 = ships._f32
_uf = ships._unit_float

# Live .data values (snapshot 2026-11-12, build 26540391).
GLOBALS = {
    "solar_size_y": 524288.0,          # DAT_1452f18a4
    "elevation_min": -30.0,            # DAT_1452f19a8
    "elevation_max": 30.0,             # DAT_1452f19ac
    "max_radius": 1000000.0,           # DAT_1452f1a60 (DAT_1452f1a6c set)
    "radius_scale": 32.0,
    "massive_radius_table": True,      # FUN_1416a2b40 sizes 128/96/64/16
    "attract_min": 30,                 # DAT_1452f1a20
    "attract_max": 65,                 # DAT_1452f1a18
    "attract_distance": 40000.0,       # DAT_1452f1a1c
    "attract_type3_pct": 5,            # DAT_1452f1a10
    "candidate_radius": 500.0,
    "pool_size": 20,                   # DAT_1452f19e4
    "sail_override_probability": 0.1,  # DAT_1452f1a28
    "sail_override_class4_probability": 0.85,  # DAT_1452f1a2c
}
# Civilian weights by alien race (heap table *DAT_1452f1940, 12 f32 per row).
RACE_WEIGHTS = (
    (0.0, 100.0, 50.0, 50.0, 100.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0),
    (0.0, 50.0, 100.0, 50.0, 100.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0),
    (0.0, 50.0, 50.0, 100.0, 100.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0),
    (0.0, 100.0, 100.0, 100.0, 100.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0),
) + ((0.0, 100.0, 100.0, 100.0, 100.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0),) * 4
# Rows 3..7 (Robotic, Atlas, Diplomat, Exotic, Uninhabited) are identical in the live
# table (8 rows). Builders (8) is outside it; it reuses the same row (assumption).
RACE_WEIGHTS = RACE_WEIGHTS + (RACE_WEIGHTS[7],)

C_PREFIX = 38
TAIL = 3
SENTINEL_OFFSET = 84
_D2R = f32(0.01745329238474369)


def _scrambled(ua):
    r = cTkPersonalRNG()
    r.reseed_scrambled(ua)
    return r


def body_layout(packed_ua, g=GLOBALS, return_rng=False):
    """Bodies with type, parent, radius and world position (FUN_141683ec0)."""
    lay = galaxy.planet_layout_from_address(packed_ua)
    base = galaxy.system_key_attributes(packed_ua)["base_count"]
    types = [int(b["type"]) for b in lay]
    parents = [int(b["parent"]) for b in lay]
    radii = [ships.body_radius(t, g["radius_scale"], g["massive_radius_table"]) for t in types]
    nonmoon = [i for i, t in enumerate(types) if t != 3]
    n_base = len([i for i in nonmoon if i < base])
    r = _scrambled(packed_ua)
    st = {"az": f32(_uf(r) * 360.0 - 180.0), "R": f32(radii[0] * 2.0)}
    pos = {}

    def place(indices, rng):
        step = f32(360.0 / max(1, n_base - 1))
        for i in indices:
            st["az"] = f32(st["az"] + _uf(rng) * step + step * 0.5)
            R = st["R"]
            ratio = max(-1.0, min(1.0, max(0.0, f32(g["solar_size_y"] * 0.5 - radii[i] * 2.0)) / R))
            lim = f32(math.degrees(math.asin(ratio)))
            hi = min(lim, g["elevation_max"])
            lo = max(-lim, g["elevation_min"])
            e = f32(f32(-(_uf(rng) * f32(hi - lo) + lo)) * _D2R)
            a = f32(st["az"] * _D2R)
            ce = f32(math.cos(e))
            pos[i] = (math.floor(f32(f32(math.sin(a) * ce) * R)),
                      math.floor(f32(math.sin(e) * R)),
                      math.floor(f32(f32(math.cos(a) * ce) * R)))
            if n_base > 0:  # no draw and no step out when there are no base bodies (purple)
                sp = f32(radii[i] * 3.0)
                st["R"] = f32(R + ((g["max_radius"] - R) / n_base - sp) * _uf(rng) + sp * 2.0)

    children = {}
    for i, t in enumerate(types):
        if t == 3:
            children.setdefault(parents[i], []).append(i)
    place([i for i in nonmoon if i < base], r)
    vec = {}
    for p, ch in children.items():
        if p < base:
            vec[p] = list(reversed(ships._fibonacci_sphere(len(ch), int(_uf(r) * len(ch)))))
    r._shuffle()
    r2 = ships._clone_rng(r)
    place([i for i in nonmoon if i >= base], r2)
    for p, ch in children.items():
        if p >= base:
            vec[p] = list(reversed(ships._fibonacci_sphere(len(ch), int(_uf(r2) * len(ch)))))
    for p, ch in children.items():
        for c, v in zip(ch, vec[p]):
            dd = f32(radii[p] * 1.5 + radii[c] * 2.0)
            pos[c] = tuple(math.floor(f32(pos[p][k] + v[k] * dd)) for k in range(3))
    bodies = [{"index": i, "type": types[i], "parent": parents[i], "radius": radii[i],
               "position": pos[i], "base": i < base} for i in range(len(types))]
    # `r` is the generator RNG after the layout; FUN_141682bf0 (biomes) continues from it.
    return (bodies, r) if return_rng else bodies


def attractors(packed_ua, bodies=None, g=GLOBALS):
    """FUN_141688bb0 ATTRACT_%i loop. Returns (rng after loop, per-body list)."""
    bodies = body_layout(packed_ua, g) if bodies is None else bodies
    spheres = [(b["position"], f32(b["radius"] * 1.5)) for b in bodies]
    r = _scrambled(packed_ua)
    for _ in range(C_PREFIX):
        r._shuffle()
    out = []
    for b in [b for b in bodies if b["base"]]:
        k = r.gen_int32_range(g["attract_min"], g["attract_max"])
        acc = []
        mn = f32(b["radius"] * 1.5)
        for _ in range(k):
            z = f32(1.0 - 2.0 * _uf(r))
            rad = f32(math.sqrt(max(0.0, 1.0 - z * z)))
            ang = f32(_uf(r) * math.tau)
            dist = f32(_uf(r) * f32(g["attract_distance"]) + mn)
            r._shuffle()
            type3 = ((r.s0 * 100) >> 32) < g["attract_type3_pct"]
            d = (f32(math.cos(ang) * rad), z, f32(math.sin(ang) * rad))
            c = tuple(f32(b["position"][i] + d[i] * dist) for i in range(3))
            hit = any(sum((c[i] - s[i]) ** 2 for i in range(3)) <= (g["candidate_radius"] + sr) ** 2
                      for s, sr in spheres)
            if not hit:
                acc.append({"position": c, "type": 3 if type3 else 1})
                r._shuffle()
        out.append({"body": b["index"], "rolled": k, "accepted": acc})
    return r, out


def pool_start(packed_ua, g=GLOBALS):
    _, att = attractors(packed_ua, None, g)
    return C_PREFIX + sum(1 + 4 * a["rolled"] + len(a["accepted"]) for a in att) + TAIL


def gen_seed_after(packed_ua, shuffles):
    r = _scrambled(packed_ua)
    for _ in range(shuffles):
        r._shuffle()
    return r.gen_uint64()


def civilian_pool(packed_ua, g=GLOBALS):
    """The per-system civilian ship pool: list of {seed, ship_class}."""
    race = galaxy.system_key_attributes(packed_ua)["alien_race"]
    r, _ = attractors(packed_ua, None, g)
    for _ in range(TAIL):
        r._shuffle()
    pool = ships.generate_civilian_ship_pool(
        r, RACE_WEIGHTS[race], g["pool_size"], packed_ua,
        override_enabled=False,
        normal_override_probability=g["sail_override_probability"],
        class4_override_probability=g["sail_override_probability"],
    )
    return pool["entries"]


def sentinel_seed(packed_ua, g=GLOBALS):
    """solar+0x2490: seed of the per-system CRASHSITE_SENTINEL ship."""
    return gen_seed_after(packed_ua, pool_start(packed_ua, g) + SENTINEL_OFFSET)


# --- Ship quality class (FUN_1404da470) -------------------------------------
# GcInventoryTable.ClassProbabilityData (inventorytable.mbin data+0x1a54),
# rows by wealth (Poor, Average, Wealthy, Pirate), columns C, B, A, S.
CLASS_PROBABILITIES = (
    (60.0, 30.0, 10.0, 0.0),
    (49.0, 35.0, 15.0, 1.0),
    (30.0, 40.0, 28.0, 2.0),
    (5.0, 5.0, 5.0, 5.0),
)
CLASS_NAMES = "CBAS"


def inventory_class(seed, wealth):
    """C/B/A/S from a ship seed and the system wealth class (0..3)."""
    r = _scrambled(seed)
    r._shuffle()
    u = r.s0 * 2.3283064370807974e-10
    acc = f32(0.0)
    for i, p in enumerate(CLASS_PROBABILITIES[wealth]):
        acc = f32(acc + f32(p * f32(0.01)))
        if u <= acc:
            return CLASS_NAMES[i]
    return None  # the game leaves the class unchanged (default C)


def crashed_ship(mseed, packed_ua, g=GLOBALS):
    """The ship at a DistressSignal site (mSeed = site id). Scalar reference.

    Read from the game code (build 26540391):
    cGcRegionDecoratorBuildings::SpawnProceduralShipwreck (FUN_1412bb9a0) asks
    the AI-ship manager for a ship with FUN_14175bf10(mgr, 1, 0, 0xb, matrix,
    &mSeed); with no ship recorded for the building:
      type  = race-weighted roll on draw 1 of scrambled(mSeed);
      Sail  = a Shuttle becomes a Sail when the pool's class-8 hash test on
              (mSeed ^ system address) passes (p = 0.1; flag solar+0x2e17 clear);
      pool  = draw 2 picks members[(s0 * n) >> 32] of the pool ships of that
              type, or entry (s0 * 21) >> 32 of the whole pool when none.
    The spawned AI ship's three inventories are then rebuilt by FUN_1412cf900
    with seed = building +0xa0 (the mSeed): FUN_14174e7e0 -> FUN_1404d78c0
    (class argument 4) -> class roll FUN_1404da470 on the mSeed and the system
    wealth; pool type Royal/Alien forces S.

    Draw 1 feeds both the type and the class roll, so class follows type
    (S only on the type at the top of the race row). Draw 2 is the same draw
    the slot roll used (~0.205 at every crash site), so each type has one
    design per system. Live: the crash-visit capture holds the B-class Shuttle
    as pool entry 14 ("Raging Sword KV8") with its inventory seed = the mSeed.
    """
    attrs = galaxy.system_key_attributes(packed_ua)
    sys_ua = packed_ua & ~(0xF << 52)
    r = _scrambled(mseed)
    t = ships.weighted_ship_class(r, RACE_WEIGHTS[attrs["alien_race"]])
    if t == 4 and ships.special_class_override(mseed, sys_ua, t, False,
                                               g["sail_override_probability"],
                                               g["sail_override_class4_probability"]):
        t = ships.SPECIAL_OVERRIDE_CLASS
    pool = civilian_pool(sys_ua)
    members = [i for i, e in enumerate(pool) if e["ship_class"] == t]
    r._shuffle()
    idx = members[(r.s0 * len(members)) >> 32] if members else (r.s0 * len(pool)) >> 32
    ship_type = pool[idx]["ship_class"]
    cls = "S" if ship_type in (6, 7) else inventory_class(mseed, attrs["wealth_class"])
    return {"type": ship_type, "type_name": ships.SHIP_TYPE_HUMAN_NAMES[ship_type],
            "rolled_type": t, "class": cls, "pool_index": idx, "ship_seed": pool[idx]["seed"]}

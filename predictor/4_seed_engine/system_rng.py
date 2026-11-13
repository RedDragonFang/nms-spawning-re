"""System-generator RNG draw ledger (build 26540391).

cGcSolarSystemGenerator (FUN_141680920) re-seeds its object RNG (+0x510)
with reseed_scrambled(packed UA) in FUN_141683e60 (generator line 403).
From that re-seed to the civilian ship pool the shuffles are:

  C_PREFIX (38)                     FUN_141686400 + FUN_141687120 + the
                                    NEAR_STATION part of FUN_141688bb0
  per planet p (solar+0x2544, moons excluded), FUN_141688bb0 ATTRACT_%i loop:
    1                               k_p = GenInt[30, 65] (DAT_1452f1a20/1a18)
    4 per attractor                 direction (2), radius, type roll
    +1 per accepted attractor       mirror roll; rejected (overlap test
                                    against generator+0x6b8) skip it
  TAIL (3)                          generator lines 424-441
then 2 shuffles per pool entry; solar+0x2490 (CRASHSITE_SENTINEL seed) is
GenSeed at pool_start + SENTINEL_OFFSET.

Fitted on two live systems (C and tail unique over C<400, tail<12).
The accepted counts are an input: the overlap test is not ported yet.
"""

from prng import cTkPersonalRNG

C_PREFIX = 38
TAIL = 3
ATTRACT_MIN, ATTRACT_MAX = 30, 65
SENTINEL_OFFSET = 84  # observed in both systems; not yet derived from code


def attractor_ledger(packed_ua, accepted_per_planet):
    """Return (pool_start, ks): shuffle count at the first pool entry and the
    rolled attractor count per planet. accepted_per_planet[p] <= ks[p]."""
    r = cTkPersonalRNG()
    r.reseed_scrambled(packed_ua)
    for _ in range(C_PREFIX):
        r._shuffle()
    n = C_PREFIX
    ks = []
    for a in accepted_per_planet:
        k = r.gen_int32_range(ATTRACT_MIN, ATTRACT_MAX)
        if a > k:
            raise ValueError(f"accepted {a} > rolled {k}")
        ks.append(k)
        for _ in range(4 * k + a):
            r._shuffle()
        n += 1 + 4 * k + a
    return n + TAIL, ks


def gen_seed_after(packed_ua, shuffles):
    r = cTkPersonalRNG()
    r.reseed_scrambled(packed_ua)
    for _ in range(shuffles):
        r._shuffle()
    return r.gen_uint64()


def sentinel_seed(packed_ua, accepted_per_planet):
    """solar+0x2490: the per-system CRASHSITE_SENTINEL ship seed."""
    start, _ = attractor_ledger(packed_ua, accepted_per_planet)
    return gen_seed_after(packed_ua, start + SENTINEL_OFFSET)


def pool_entry_seeds(packed_ua, accepted_per_planet, count):
    """GenSeeds of the first `count` civilian pool entries (2 shuffles each)."""
    start, _ = attractor_ledger(packed_ua, accepted_per_planet)
    return [gen_seed_after(packed_ua, start + 2 * i) for i in range(count)]

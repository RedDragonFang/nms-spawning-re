#!/usr/bin/env python3
"""
NMS PRNG reconstruction — faithful port of the engine's own RNG.

Unlike the brief's placeholder splitmix64, this implements the ACTUAL classes
recovered from NMS.exe RTTI symbols + the ReNMS/VITALISED "skyscraper" headers
(see docs/ghidra_findings.md):

  - TkMurmur3::FMix64StaffordMix02  (exact constants — HIGH confidence)
  - cTkPersonalRNG                  (structure HIGH; ShuffleState arithmetic
                                     pending bit-exact Ghidra confirmation)
  - cTkSeed                         ({uint64 value, bool valid})

The seed cascade is: a parent cTkPersonalRNG.GenSeed() produces each child
cTkSeed; every generator (system -> planet -> ship -> inventory/tech) reseeds a
fresh cTkPersonalRNG from its cTkSeed and draws in a fixed order.

CONFIDENCE MARKERS are inline. Anything marked [GHIDRA-TBD] must be reconciled
with data/ghidra_exports/pseudocode once the headless run completes.
"""

MASK64 = (1 << 64) - 1
MASK32 = (1 << 32) - 1

# cTkPersonalRNG context multiplier — CONFIRMED in NMS.exe (Phase 4 Ghidra).
# NOTE: the real hex is 0x5A76F899 (= 1517746329). Earlier docs/ReNMS labelled it
# 0x5A75FB99, which is a *different* number (1517681561) and appears 0 times in the
# binary — a transposed-digit error. The decimal here was always correct.
# Seen in FUN_140dd6e50 / FUN_140e11250 / FUN_140e11330 etc. (376 functions).
KI_RAND_CONTEXT = 0x5A76F899          # 1517746329

# Finaliser constants — CONFIRMED in NMS.exe (c1 as-is; c2 appears as the signed
# literal -0x1C955A39EC9ED669 == 0xE36AA5C613612997).
FMIX02_C1 = 0x64DD81482CBD31D7
FMIX02_C2 = 0xE36AA5C613612997


def u64(x):
    return x & MASK64


def u32(x):
    return x & MASK32


def fmix64_stafford02(v):
    """NMS 64-bit finaliser — bit-exact per Ghidra (Phase 4).

    CORRECTION: the post-multiply shifts are **33**, not 31. The clean
    decompilation (FUN_140dd6e50) is, in order:
        h = (v ^ v>>33) * C1
        h = (h ^ h>>33) * C2
        h =  h ^ h>>33
    i.e. all three shifts are 33 (0x21 in the pseudocode). The earlier 33/31/31
    "Stafford Mix02" reading was from the ReNMS header, not the binary.
    """
    v &= MASK64
    v ^= v >> 33
    v = u64(v * FMIX02_C1)
    v ^= v >> 33
    v = u64(v * FMIX02_C2)
    v ^= v >> 33
    return v


# Modular inverses of the (odd) multipliers mod 2^64 — for unfmix.
_FMIX02_C1_INV = pow(FMIX02_C1, -1, 1 << 64)
_FMIX02_C2_INV = pow(FMIX02_C2, -1, 1 << 64)


def unfmix64_stafford02(v):
    """Inverse of fmix64_stafford02 (the finaliser is a bijection on 64 bits).

    Each step is invertible: `x ^ (x>>33)` is an involution (shift >= 32), and the
    multiplies are by odd constants. Used to recover a packed UniverseAddress from
    a live manager+0x68 core seed (== FMix02(packed UA)); see
    first_wave.universe_address_from_core_seed.
    """
    v &= MASK64
    v ^= v >> 33
    v = u64(v * _FMIX02_C2_INV)
    v ^= v >> 33
    v = u64(v * _FMIX02_C1_INV)
    v ^= v >> 33
    return v


class cTkSeed:
    __slots__ = ("value", "valid")

    def __init__(self, value=0, valid=True):
        self.value = u64(value)
        self.valid = valid

    def __repr__(self):
        return "cTkSeed(0x%016x)" % self.value


class cTkPersonalRNG:
    """
    Port of cTkPersonalRNG. State is two uint32 (mState0/low @+0xe30,
    mState1/high @+0xe34). The advance + GenSeed are bit-exact from NMS.exe
    (FUN_14137e690 = cGcPlayerExperienceDirector::PrepareEncounter); see _step.
    """

    __slots__ = ("s0", "s1")

    def __init__(self, seed=None):
        if seed is None:
            self.s0 = 0
            self.s1 = 0
        else:
            self.reseed(seed)

    def reseed(self, seed):
        if isinstance(seed, cTkSeed):
            if not seed.valid:
                # engine uses an invalid sentinel; we just zero it
                self.s0 = self.s1 = 0
                return
            val = seed.value
        else:
            val = u64(seed)
        self.s0 = u32(val)            # low 32  (GetLowValOf64)
        self.s1 = u32(val >> 32)      # high 32 (GetHighValOf64)

    def reseed_scrambled(self, seed):
        """SetSeed variant used by cGcPlanet::Generate (5.97 FUN_14154f870).

        s0 = lo + (lo == 0); s1 = rotl16(lo) ^ hi ^ lo  (32-bit words).
        Distinct from `reseed`'s plain lo/hi split.
        """
        val = seed.value if isinstance(seed, cTkSeed) else u64(seed)
        lo = u32(val)
        hi = u32(val >> 32)
        self.s0 = u32(lo + (lo == 0))
        self.s1 = u32((((lo >> 16) | (lo << 16)) & MASK32) ^ hi ^ lo)

    # --- core advance (CONFIRMED bit-exact, Phase 5) ---
    # Transcribed from FUN_14137e690 = cGcPlayerExperienceDirector::PrepareEncounter
    # (lines 88-98), where the cTkPersonalRNG state is two uint32 at obj+0xe30/+0xe34.
    # One step:
    #     w  = s0*K + s1                  (64-bit)
    #     lo = w & 0xffffffff
    #     w2 = (w>>32) + lo*K             (64-bit)
    #     s0, s1 = w2 & 0xffffffff, w2>>32    (new state)
    #     fin = (s0 >> 1) ^ ((s0 << 32) | lo)   (64-bit finaliser input)
    # NOTE the GenSeed finaliser feeds `fin` straight into *C1 (NO leading ^>>33),
    # then ^>>33 *C2, ^>>33 — distinct from the standalone fmix64_stafford02.
    def _shuffle(self):
        """Base advance — ONE multiply: w = s0*K + s1, split into new state.
        Returns the new low word (s0). This is the granularity of a GenInt draw."""
        w = u64(self.s0 * KI_RAND_CONTEXT + self.s1)
        self.s0 = w & MASK32
        self.s1 = (w >> 32) & MASK32
        return self.s0

    def _step(self):
        """GenSeed advance — TWO shuffles + finaliser input (bit-exact)."""
        lo = self._shuffle()            # state -> (lo, w>>32)
        self._shuffle()                 # -> split(w2);  w2 = lo*K + (w>>32)
        return u64((self.s0 >> 1) ^ (((self.s0 << 32) | lo)))

    def shuffle_state(self):
        # kept for callers that only want one base advance
        self._shuffle()

    @staticmethod
    def _final(fin):
        h = u64(fin * FMIX02_C1)
        h = u64((h ^ (h >> 33)) * FMIX02_C2)
        return (h ^ (h >> 33)) & MASK64

    # --- draws ---
    def gen_uint64(self):
        return self._final(self._step())

    def gen_seed(self):
        """Child-seed primitive — the cascade step (cTkSeed{value, valid=1})."""
        return cTkSeed(self._final(self._step()))

    # Range reduction is integer multiply-high (Lemire): `(state32 * span) >> 32`
    # (e.g. `*100000>>32`, `*3>>32` in the binary). The 32-bit source for int/float
    # draws (vs the 64-bit fin used by GenSeed) is still being pinned [TBD]; using
    # the new low state word s0 as the documented best estimate.
    def gen_float(self, lo=0.0, hi=1.0):
        self._shuffle()
        return (self.s0 / 4294967296.0) * (hi - lo) + lo

    def gen_int32_range(self, lo, hi):
        """Inclusive [lo, hi] via (state32 * span) >> 32 after one shuffle."""
        self._shuffle()
        span = hi - lo + 1
        return lo + ((self.s0 * span) >> 32)

    def gen_percentage(self, pct):
        return self.gen_int32_range(0, 99) < pct


if __name__ == "__main__":
    # smoke test — determinism + cascade
    r = cTkPersonalRNG(cTkSeed(0x0123456789ABCDEF))
    print("fmix02(1) =", hex(fmix64_stafford02(1)))
    print("uint64    =", hex(r.gen_uint64()))
    child = cTkPersonalRNG(cTkSeed(0x0123456789ABCDEF)).gen_seed()
    print("child seed=", child)
    print("int[0,99] =", cTkPersonalRNG(cTkSeed(42)).gen_int32_range(0, 99))

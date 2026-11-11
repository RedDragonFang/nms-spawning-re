---
type: Algorithm
title: cTkPersonalRNG and FMix64StaffordMix02
description: The engine's seeded RNG (two uint32 words, multiplier 0x5A76F899) and the 64-bit finalizer used to derive every child seed.
resource: ../../recovered/nms-spawn-predictor/4_seed_engine/prng.py
tags: [rng, seeds, core, recovered-5.97]
status: draft
generated:
  by: claude-code/claude-opus-5-5
  at: 2026-11-10T22:50:00-07:00
sources:
  - id: prng
    resource: ../../recovered/nms-spawn-predictor/4_seed_engine/prng.py
    title: Recovered 5.97 port (complete)
  - id: mem-save
    resource: ~/.claude/projects/-var-home-admin-Documents-No-Man-s-Sky/memory/save-decode-and-validation.md
    title: Notes on validating the RNG against 112/112 planet seeds
---

Everything procedural is seeded through this RNG. A parent generator's `GenSeed()` produces each child `cTkSeed{u64 value, bool valid}`, and the child reseeds a fresh RNG and draws in a fixed order [^prng].

# Algorithm (5.97, bit-exact per recovered port)

Constants: `K = 0x5A76F899`, `C1 = 0x64DD81482CBD31D7`, `C2 = 0xE36AA5C613612997`. Some community headers wrongly give `K` as `0x5A75FB99`.

```text
reseed(seed):  s0 = low32(seed), s1 = high32(seed)
shuffle():     w = s0*K + s1 (u64);  s0 = low32(w); s1 = high32(w);  return s0
gen_seed():    lo = shuffle(); shuffle()
               fin = (s0 >> 1) ^ ((s0 << 32) | lo)
               h = fin*C1; h = (h ^ h>>33)*C2; return h ^ h>>33
gen_int(lo,hi): shuffle(); return lo + ((s0 * (hi-lo+1)) >> 32)
gen_float():   shuffle(); return s0 / 2^32
```

The standalone `FMix64StaffordMix02(v)` is `v^=v>>33; v*=C1; v^=v>>33; v*=C2; v^=v>>33`: three shifts of 33, not Stafford's published 31s. It is a bijection; the inverse is in `prng.py` and recovers packed universe addresses from live core seeds.

Some call sites use a *scrambled init* instead of a plain lo/hi split: `s0 = lo + (lo == 0)`, `s1 = rotl16(lo) ^ hi ^ lo` (`prng.cTkPersonalRNG.reseed_scrambled`). `cGcPlanet::Generate` uses it for the planet seed and for each of its 26 sub-seeds. The same pattern (`ror edx,0x10; xor; sete; add`) appears in the current binary's `FUN_1416c5a40`, and the k=0 live Voronoi seeds reproduce through it (2026-11-11). Mixing the two up caused a real bug in ship-model selection (see [crashed-ships](/tracks/crashed-ships.md)). Some placement rolls use f32 math, for example `gen_float() * 999.0` with a `2^-32 + 2^-64` normalizer, not double.

# Evidence (5.97)

- Ported from 5.97 `FUN_14137e690`; `K` appears in 376 functions.
- Reproduced 112/112 planet seeds from save-file addresses [^mem-save].

# Re-verify in current binary

Search for the scalar `0x5A76F899` and the 64-bit `0x64DD81482CBD31D7`. Confirm the shift amounts and the `gen_seed` finalizer input against the decompile.

[^prng]: Recovered port with inline confidence notes.
[^mem-save]: Validation summary from the 5.97 project.

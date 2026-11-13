---
type: RE Finding
title: Number of star systems in every region (galaxy-map generator), ported
description: The galaxy-map region generator FUN_141391480 is ported to Python (galaxy_map.py, galaxy_noise.py). It gives the number of systems in any region, which decides which portal addresses exist (valid system index 1..count). It matches the game exactly on every region tested, including the save's discovered regions, checked against an emulator that runs the game's own code on a live snapshot.
resource: ../../predictor/4_seed_engine/galaxy_map.py
tags: [galaxy, portal, regions, noise, emulation, current-binary]
status: stable
generated:
  by: claude-code/claude-opus-5-5
  at: 2026-11-13T00:40:00-07:00
verified:
  - by: claude-code/claude-opus-5-5
    at: 2026-11-13T00:35:00-07:00
    method: galaxy_noise.simplex3 vs the game's FUN_142deb290 run in tools/emu_nms.py (Unicorn, snapshot snap-20261112-211028-space-home) on 3000 random points, value and 3 derivatives bit-exact; fbm3 vs FUN_142dea720 500/500 bit-exact
  - by: claude-code/claude-opus-5-5
    at: 2026-11-13T00:40:00-07:00
    method: galaxy_map.region_system_count vs the emulated FUN_141391480 on the 200 galaxy-0 regions found in the save, 200/200 exact (counts 217..590); gate validate_galaxy_region_counts
  - by: claude-code/claude-opus-5-5
    at: 2026-11-13T00:30:00-07:00
    method: all 24 regions with structured addresses in the save have every discovered system index <= count (smallest margin 9); a real save location with index 558 sits in a region whose count is 558, which shows valid indices are 1..count
sources:
  - id: portal
    resource: /var/home/admin/nms-re-work/decomp-26540391/0x14081ebd0.c
    title: FUN_14081ebd0 portal address validation (local)
  - id: region
    resource: /var/home/admin/nms-re-work/decomp-26540391/0x141391480.c
    title: FUN_141391480 region star generator (local; assembly used for float order)
  - id: paths
    resource: /var/home/admin/nms-re-work/decomp-26540391/
    title: FUN_1413945b0 transit paths (assembly only; Ghidra fails on its jump table)
  - id: emu
    resource: ../../tools/emu_nms.py
    title: Unicorn harness running NMS.exe functions on a live snapshot
---

# Result

`galaxy_map.region_system_count(x, y, z, galaxy)` gives the number of star systems in a region. A portal address is valid iff 1 <= system index <= count (purple systems 1000..1064 are separate). Counts are mostly 490..590, with sparse regions of about 210..270 (the "spiral" regions the wiki mentions). Regions within 8 of the centre have 0.

# How the game computes it (FUN_141391480)

All on one `cTkPersonalRNG` seeded `scrambled(region address)`:

1. **Core gap.** If int(|region|) < 8 → 0 (`InsideGoalGap`).
2. **One shuffle.**
3. **Path stage.** It runs while setup value `[rbp+0x590]` < 0.7, which holds in this build.
   - Segments come from `FUN_1413945b0`. One point per cube face is hashed from the face's shared coordinates (32-bit Hsieh-style hash), so neighbouring regions agree on it.
   - Faces within 1.0 of each other are linked. A centre point is drawn from `scrambled(fmix64(region key))`, and unlinked faces join it. Everything is scaled by 50.
   - Each segment is walked with t0 = 5/len, t += u·(10/len − t0) + t0, until t > 1. Each star costs 5 shuffles (`FUN_141393ca0`) plus 1 step shuffle.
   - Then the stage tops up to black hole 1 + Atlas 1 + guide 120 = 122. Each top-up star costs 2 shuffles plus 5.
4. **Percentage roll.** `(next shuffle · 100) >> 32`.
5. **Grid.** A 19×19×19 grid. Cell (i, j, k) is evaluated at `0.15 · (5.263158·i − 47.36842 + X/10, …)` with `fbm3(…, 4 octaves, lacunarity 1.25, gain 0.9)`.
   - The cell becomes a star when fbm > 0.68, or > 0.816 when the percentage roll is below 15.
   - fbm3 is the derivative-damped sum of 3D simplex noise: Perlin permutation, 16 gradients, ×28.
6. **count = path stage + grid stars.** It's written before the 65 purple systems are added.

System indices in addresses are 1-based: internal star k is index k + 1. That puts the guide stars at 1..120, the black hole at 121 (0x079) and the Atlas at 122 (0x07A), matching community knowledge.

# Method

The inputs are runtime state (setup-data blend, gradient table, global offsets). So the reference is `tools/emu_nms.py`, which runs the game's own code in Unicorn:
- code comes from `NMS.exe`;
- rw pages come lazily from a decompressed live snapshot (`rw.raw`);
- import slots are patched to Python stubs for the CRT maths, memory functions and `GetTickCount64`;
- the game allocator `FUN_142c92ff0` is replaced by a bump allocator.

A region takes about 2.7 s emulated and a few ms in the port. Float order was taken from the SSE assembly: lanes are the simplex corners, horizontal sums are (c0 + c1) + (c2 + c3), and |v|² is z² + (y² + x²).

# Negative results

- Ghidra mis-decompiles `FUN_141391480`'s 2D/3D noise call (it drops z) and can't decompile `FUN_1413945b0` (bad jump table).
- `FUN_1411fc860`/`FUN_14190fac2` are galaxy-map display readers.
- `FUN_142dcd070`/`FUN_142dcc4f0`/`FUN_142da49a0` are resource or debug-UI code.
- `FUN_141355660` is per-system generation, not region generation.
- An earlier note said guide stars 0–119, black hole 120, Atlas 121. That was the internal 0-based numbering.

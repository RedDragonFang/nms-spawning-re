---
type: RE Finding
title: System generator from the address alone, up to the civilian ship pool
description: Body positions, attractor locators (with overlap rejection), the pool start, all 21 civilian pool seeds and ship types, and the Sentinel crash-site seed are computed from the packed universe address and match live memory in two systems. The ship-pool seed problem is closed.
resource: ../../predictor/4_seed_engine/system_rng.py
tags: [ships, system-generator, rng, ship-pool, sentinel, planets, current-binary, live-capture]
status: stable
generated:
  by: claude-code/claude-opus-5-5
  at: 2026-11-12T23:30:00-07:00
verified:
  - by: claude-code/claude-opus-5-5
    at: 2026-11-12T23:25:00-07:00
    method: validate_ship_appearance.validate_system_rng_attractor_ledger — systems 0xa300fc164930 and 0xd300fc164930 computed from the UA only; 10 body positions (<=1.4 units), 348 accepted attractor positions (<=1.1) and type flags, pool starts 996/898, 42/42 pool seeds and ship types, solar+0x2490 bit-exact. Live values from snap-20261112-211028-space-home, -211142-sysB-space, -211401-sysB-moon.
sources:
  - id: gen
    resource: /var/home/admin/nms-re-work/decomp-26540391/0x141680920.c
    title: FUN_141680920 system generator (local decompile, not committed)
  - id: bodies
    resource: /var/home/admin/nms-re-work/decomp-26540391/0x141683ec0.c
    title: FUN_141683ec0 body layout, plus its assembly at 0x1416843c0..0x141684660
  - id: attract
    resource: /var/home/admin/nms-re-work/decomp-26540391/0x141688bb0.c
    title: FUN_141688bb0 NEAR_STATION and ATTRACT_%i locators (local)
  - id: snaps
    resource: /var/home/admin/nms-re-work/live-26540391/
    title: Live snapshots 2026-11-12 (space-home, sysB-space, sysB-moon)
---

# Pipeline

The system generator `FUN_141680920` seeds its RNG (`+0x510`) with `reseed_scrambled(packed UA)` twice.

**First seeding → body layout** (`FUN_141683ec0`). It draws from the first state, starting at draw 0:

1. Start azimuth: u·360 − 180.
2. Per base non-moon body:
   - azimuth += u·step + step/2, with step = 360/(n_base − 1);
   - elevation = −(u·(hi − lo) + lo), where hi/lo = asin((524288/2 − 2r)/R) in degrees, clamped to ±30;
   - position = floor(sin(az)·cos(el)·R, sin(el)·R, cos(az)·cos(el)·R);
   - R += ((1e6 − R)/n_base − 3r)·u + 6r.
3. Per base parent with moons: one Fibonacci-sphere rotation draw. Then one more draw.
4. Additional bodies (index ≥ base_count): placed with a **copy** of the state in the same way, then their moons' rotations.
5. Moon positions: parent + v·(1.5·r_parent + 2·r_moon).

Radii use the "massive" size table: 128/96/64/16 for types 0–3, × 32 × 32. This answers the open question about flag byte `0x1452f0a2c`: in this build it selects the massive table.

The y = sin(el) axis convention differs from the recovered `ships.generate_body_collision_spheres`, which had y = cos(el). Its draw order and the separate count for the additional body were also missing.

**Second seeding** (`FUN_141683e60`, generator line 403) → pool:

| Step | Shuffles |
|---|---|
| Fixed prefix: `FUN_141686400`, `FUN_141687120`, the NEAR_STATION locators | 38 |
| Per **base** body (moons included, additional bodies excluded): k = GenInt[30, 65] | 1 |
| Per attempt: z, angle, distance, type roll (<5 % → type 3) | 4 |
| Per **accepted** attempt (no overlap: distance > 500 + 1.5·r_body to every body): mirror roll (<20 %) | +1 |
| Generator lines 424–441 | 3 |
| Pool: per ship type in the race row, count = max(1, trunc(20·w/Σw + 0.5)); types 0 and 5 skipped | 2 per entry |
| Sentinel seed `solar+0x2490` | GenSeed at pool start + 84 |

Race weight rows (heap table `*DAT_1452f1940`, 12 floats per row), types Dropship / Fighter / Scientific / Shuttle / Royal:

| Race | Weights |
|---|---|
| 0 (Gek) | 100 / 50 / 50 / 100 / 1 |
| 1 (Vy'keen) | 50 / 100 / 50 / 100 / 1 |
| 2 (Korvax) | 50 / 50 / 100 / 100 / 1 |
| 3 | 100 / 100 / 100 / 100 / 1 |

Pool size `DAT_1452f19e4` = 20, which gives 21 entries including **1 Royal (Exotic) in every system**. The Sail override (class 8) applies only to Shuttles when the system flag `+0x2e17` is clear, with probability `DAT_1452f1a28` = 0.1.

Constants were read from live `.data`: `DAT_1452f18a4` = 524288, `DAT_1452f19a8/ac` = ±30, `DAT_1452f1a60` = 1e6, `DAT_1452f1a10..20` = 5 / 20 / 65 / 40000 / 30.

# Live check

| | Home 163 `0xa300fc164930` | 211 `0xd300fc164930` |
|---|---|---|
| Bodies (live `solar+0x20c0`) | 5/5 exact | 5/5, two off by 1 unit |
| Accepted attractors (from `solar+0x2470`) | 38, 60, 36, 49 (k 38, 61, 37, 56) | 41, 49, 28, 47 (k 41, 50, 32, 49) |
| Pool start / sentinel draw | 996 / 1080 | 898 / 982 |
| Pool (live array, seed `+0x20`, type `+0x38`) | 21/21 | 21/21 |

The 1-unit body differences come from floor() after the game's own sin/cos (`FUN_1402014e0`/`FUN_1402015c0`). Reordering the float32 multiplies doesn't remove them, and they don't change any draw.

# Negative results

- Assuming no rejections, or 3 shuffles per attempt, gives no fit.
- The generator object is transient: its RNG state isn't in the snapshots.
- `FUN_14168a930` and `FUN_141686d70` don't draw.
- Counting the additional body in the azimuth step (n = all non-moons) breaks every position.
- `solar+0x2544` reads 5 after generation, but the attractor loop ran over the 4 base bodies.

# Still open

- Draw 522 and draws 0–42 are found in memory in both systems, but their consumer isn't identified. They aren't needed.
- Which existing systems a region holds (galaxy-map noise, `GcGalaxyGenerationSetupData`) isn't ported. The pool exists for any address.
- `ships.py` still has its own recovered pool RNG helpers. `system_rng.civilian_pool` is the verified path.

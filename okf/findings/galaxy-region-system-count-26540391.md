---
type: RE Finding
title: Which system indices exist in a region (portal validity) — located, not ported
description: The portal's address check FUN_14081ebd0 rejects a system index unless it is below the region's generated star count, which comes from the galaxy-map generator FUN_141391480 (Threefry-seeded noise over a 19x19 cell grid, about 1400 lines plus a noise library). Region attributes FUN_141354330 fix the special indices — guide stars 0..119, black hole 120, Atlas 121, purple systems 1000..1064.
resource: ../../predictor/4_seed_engine/galaxy.py
tags: [galaxy, portal, regions, current-binary]
status: draft
generated:
  by: claude-code/claude-opus-5-5
  at: 2026-11-13T02:10:00-07:00
sources:
  - id: portal
    resource: /var/home/admin/nms-re-work/decomp-26540391/0x14081ebd0.c
    title: FUN_14081ebd0 portal address validation (local)
  - id: region
    resource: /var/home/admin/nms-re-work/decomp-26540391/0x141391480.c
    title: FUN_141391480 region star generator (local)
  - id: voxattr
    resource: /var/home/admin/nms-re-work/decomp-26540391/0x141354330.c
    title: FUN_141354330 GcGalaxyVoxelAttributesData builder (local)
---

# Portal validity (`FUN_14081ebd0(address, out, deterministic, ignore_purple)`)

Called by the portal UI after the 12th glyph. `UI_PORTAL_ERROR` is shown when it returns false.

1. **Region range.** x and z must be in ±0x7ff and y in ±0x7f, otherwise they're clamped. If the region is inside the galactic-core gap (`InsideGoalGap`), the address is moved to a random ±`DAT_14533d814` corner. With `deterministic` set, that move uses an RNG seeded `scrambled(address)`.
2. **System count.** `FUN_141391480(region address)` → `out[0]`.
   - The index is valid if it is below `out[0]`.
   - It is also valid if it is in `[PurpleSystemsStart, +PurpleSystemsCount)` = [1000, 1065) and purple systems are unlocked (several global flags).
   - Otherwise it is replaced by `(scrambled-RNG draw · count) >> 32` (or a random draw) and the check fails.
3. **Planet index.** Valid in 1..(planets + prime planets) of that system (`FUN_141355660` = the per-system generator `galaxy.py` covers). Otherwise it wraps: `(p − 1) mod n + 1`.

# Region attributes (`FUN_141354330`)

| Field | Value |
|---|---|
| TransitPopulationDistanceRange | (5, 10) |
| AtlasStationCount | 1, at index 121 |
| BlackholeCount | 1, at index 120 |
| GuideStarMinimumCount | 120 (reduced towards the core: 120 − 120·(d − gap)/1440) |
| PurpleSystemsStart / Count | 1000 / 65 |
| RegionColourValue | `FUN_142dec930(position)` |

Within 1440 of the core gap the guide-star count shrinks. Inside the gap, black hole, Atlas and guide stars are all off.

# Region star count (`FUN_141391480`)

- **Seed.** Threefry-4x64 keyed by the region address (constant `0x1BD11BDAA9FC1A22`), plus a `cTkPersonalRNG` with `scrambled(address)`.
- **Inputs.** Region position ×0.1. Generation settings copied from `DAT_14532c2e0` (`GcGalaxyGenerationSetupData`, `gcgalaxyglobals.global.mbin` DefaultGeneration at globals+0x1230).
- **Loop.** Over cells (5.263158 = 100/19 spacing), evaluating noise (`FUN_142dea720`, `FUN_142dea8a0`, `FUN_142deaea0`, `FUN_142deb810`) and pushing accepted stars with `FUN_14137bf30(out+10, star)`.
- **Result.** `out[0] = out[3]`, the accepted star count.

# Porting assessment

The port is about 1400 lines plus the noise library, and float32 noise has to be bit-exact near the threshold. We have no exact region counts to check against: the save only gives lower bounds (max discovered index per region, e.g. 211 in −1744,−4,356; 514 in 1278,3,−1200). A live read of `out[0]` (break on `FUN_141391480`, or the galaxy map's voxel cache) for a few regions would give the ground truth. Deferred.

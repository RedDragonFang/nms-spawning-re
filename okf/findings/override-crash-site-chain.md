---
type: RE Finding
title: Override crash sites come from the game-start chain of planet-seed sphere samples
description: The one non-rolled crashed ship per planet is the first point of the Shelter/DistressSignal/GameStartSpawn override chain, built from uniform sphere samples of a cTkPersonalRNG seeded from the planet seed. All 7 override crashes of the 5.97 fixture and the live build-26540391 chain are reproduced as samples; only terrain acceptance is still missing.
resource: ../../predictor/4_seed_engine/crash_sites.py
tags: [crash-sites, override, game-start-chain, current-binary, live-capture]
status: stable
generated:
  by: claude-code/claude-opus-5-5
  at: 2026-11-12T00:00:00-07:00
verified:
  - by: claude-code/claude-opus-5-5
    at: 2026-11-12T00:00:00-07:00
    method: decompile of build 26540391 FUN_14163a320 / FUN_1416395c0 / FUN_1412b6f40; validate_crash_sites.validate_override_chain_samples (live planet sample 2/26/39; 5.97 fixture 7/7 override crash mSeeds at sample indices 0, 101, 505, 707, 909, 1518, 1569)
sources:
  - id: decomp
    resource: /var/home/admin/nms-re-work/decomp-26540391/
    title: Batch decompiles of build 26540391 (local, not committed)
  - id: fx597
    resource: ../../predictor/data/crash_sites/fixtures/placed_crashed_ships_runtime.json
  - id: live
    resource: ../../predictor/data/crash_sites/fixtures/live_site_ids_26540391.json
---

# Functions (build 26540391)

| Role | Address | 5.97 / 26386568 |
|---|---|---|
| Sector loop (places override if sector ID matches, else slot roll) | `FUN_1412b6f40` | 5.97 `FUN_141183140` |
| Placement selector / slot roll | `FUN_141635be0` (999.0f at `0x144bf7b90`) | 26386568 `FUN_141635570` |
| Planet table builder (spawn array, 0xE0 records at planet+0x3398) | `FUN_14163b8e0` | 26386568 `FUN_14163b270`, 5.97 `FUN_1414db6d0` |
| **Override generator** | `FUN_14163a320` | — |
| Its caller (seeds the RNG) | `FUN_1416395c0` | — |
| Find-mode sector snap + acceptance | `FUN_141635770` → `FUN_1412b6f40(..., param_11=1)` | — |
| Voronoi sector transform | `FUN_1419c2810` (face tables `0x14518a1e0/230/280`) | 26386568 `FUN_1419c2cb0` |
| Batch transform (terrain sample sweep, not overrides) | `FUN_142dece50` ← `FUN_14128e8f0` (noise jitter ×0.05/×5.0) | — |

The code in the placement region moved +0x670 from 26386568 (for example `imul 0x2710` `0x14163b69b` → `0x14163bd0b`).

# Planet object (build 26540391)

`param_9` of the sector loop is planet+0x3398 (spawn-data block). The override list is at **+0x33b8 (pointer) / +0x33c0 (count)**, with 0x30-byte entries `{sector_id @+0x10, valid @+0x18, building_index @+0x20}`; that is 5.97 +0x32d8/+0x32e0 shifted by +0xE0, layout unchanged. Live snapshot checks: **+0x33d0 = radius 64512.0**, +0x33d4 spacing 250, +0x33d8 divisions 272, +0x33e0 sector seed 0x351, and **+0x3b60 = planet seed** with the valid flag at +0x3b68 = 1.

# Algorithm

1. `FUN_1416395c0` builds a `cTkPersonalRNG` from the seed at planet+0x3b60 with the scrambled split (`s0 = lo + (lo==0)`, `s1 = rot16(lo) ^ hi ^ lo`; `prng.reseed_scrambled`).
2. `FUN_14163a320` first gives each override entry its building index (classes in order, NumOverridesToGenerate each; water worlds use the waterworld count).
3. Chain classes, by mask `0x10100004`: Shelter (2), DistressSignal (20), GameStartSpawn (28). On non-water planets the chain has 1 + 1 + 4 = 6 points: a queue of 5, then a final point.
4. Each sample uses two RNG draws: `u = 1 − 2·r1`, `θ = 2π·r2` (f32 2π = 6.2831855 at `0x144bf78b8`), and direction `(cos θ·s, u, sin θ·s)` with `s = √(1−u²)`. `FUN_1402015c0` is sin and `FUN_1402014e0` is cos (game polynomials). The direction is scaled by the radius at planet+0x33d0, then snapped to its Voronoi building sector by `FUN_141635770`, which also applies acceptance.
5. The first queue point is any accepted sample. Each later candidate is `normalize((t + far)·dir + (prev − planet_centre))`, accepted if `max(0, near − t) ≤ |new − prev| ≤ t + far` and not a duplicate sector, with `t = (attempt·0.002)²` over a global attempt counter. Middle links use (near, far) = (500, 600); the last link uses (800, 1000). These are runtime globals at `0x14535ce90..9c`, read from the live snapshot `.data`.
6. **The retry counter is not reset per link**: after 101 attempts without completing the chain, it restarts and the queue is cleared. So chain starts fall at sample `101·n + (rejections)`.
7. When the per-entry positions are assigned, DistressSignal takes the queue **front** (the first chain point), GameStartSpawn pops from the back (×4), and Shelter takes the final point. Other override classes get independent samples (up to 5000 tries each).

# Evidence

- **Live, build 26540391, planet `0x7c127f455ba312e8`:**
  - Sample 2 = `0xfc8dc93a835c6eb1` (3.2041, 57.6913), in memory and roll-rejected. Samples 0 and 1 were evidently rejected by acceptance.
  - Samples 26 and 39 = two more roll-rejected in-memory sites (other override classes).
  - With live memory as the acceptance oracle, the chain reproduces 4 cluster sites in order: `fc8d → 5f09 → d965 → b159`.
- **5.97 fixture (6 planets): all 7 roll-rejected crashes are samples.** The DistressSignal overrides are at 0, 101, 505, 707, 909 and 1518 (each 101·n + ≤3); the underwater DistressSignal on k=1 is at 1569, after that planet's chain. With a 1-in-26k to 1-in-400k chance per sample, these are not coincidences.

**Prediction for planet 1 (this save): the override (starter) crashed ship is at about (3.20, 57.69)**, site `0xfc8dc93a835c6eb1`. That's from the memory evidence plus chain order; in-game confirmation is pending.

# Acceptance (FUN_141635770 → FUN_141636570)

`FUN_141635770(point, planet, planet+0x60)` snaps the point (sector loop in find mode) and gets the terrain height from `FUN_14128ebf0` (terrain object at **planet+0x2090**) plus a [0,1] terrain value from `FUN_141290520`. It then calls `FUN_141636570(value, height, water = planet+0x31d8, spawn data, row)`, which is the **same gate as the 5.97 port `terrain_acceptance_gate_1414d6680`** (constants 5 / 35 / 60 unchanged). If that passes, the stored position is the sector point raised by the height along the normal.

**Terrain height works on build 26540391.** `terrain_elevation.py` on the live terrain context (planet+0x2090, slice [0xA80, 0x1200); seed field +0xAB0 = planet seed, base height 20.0) gives 314.3 m at the scanner and 174.3 m at the settlement, against 313.7 and 173.5 m from the live building transforms. Planet 1's water level is 120 m.

**Override acceptance reproduced:**
- Samples 0 (89.9 m) and 1 (55.0 m) are below water + 5 and rejected.
- Sample 2 (325.4 m) is the first land sample, which is the live chain start.
- In-memory override sample 39 is underwater (39.7 m), consistent with a WaterPlacement-3 class.

`crash_sites.override_crash_site(..., height_at, water_level)` returns the first land sample. Gate: `validate_live_terrain_context` (fixture `terrain_ctx_planet1_26540391.json`).

Negative (chain tail): with terrain acceptance, links 0–1 match live memory but links 2 and 4 do not. The model picks `0xbdb0ec59458d5215` (41° slope) and `0xb5964d9f9b00454a`; live memory has `0xb159b662e3e3a775` and `0x1c5cca8425a6ae99`. MinHeight/MaxHeight are ±9999 for all three chain classes. Rejecting slopes above 30/35/40° (5 m finite-difference gradient) does not fix it; it diverges at link 2 instead. Next: port `FUN_141290520` (202 lines) for the real [0,1] value, and check the flattening and elevated-position details of the band test.

# Not yet modelled

- Address-only terrain context: the height needs the planet's terrain object, which so far comes from a live capture. Deriving it from the address (the terrain-parameter seed tree) is a separate task; without it, offline output is a ranked candidate list (`crash_sites.override_crash_candidates`).
- The [0,1] terrain value from `FUN_141290520`, and the block-restart detection, which needs the full chain.
- Terrain height in the band distances (the positions compared are surface positions with elevation).
- The exact game sin/cos polynomials (math.sin/cos are used).

# Negative results

- The two other 999.0f users near the transform wrappers (`FUN_142de7a00`, `FUN_142de7ae0`) are colour-curve lookups (1000-entry table at `0x1435e5ff0`), not placement.
- `FUN_14128e8f0`, the batch-transform caller, is the terrain-noise jitter sweep, not the override generator.
- The band constants are zero in the file; they are runtime-initialized and only read by `FUN_14163a320`.

---
type: RE Finding
title: Sentinel Interceptors — where they come from, their seed, and their colours
description: Interceptors (ship class Robot = 9) never enter the civilian pool. Crashed ones come from SentinelDistressSignal sites on corrupted-Sentinel planets, and the AI ship manager preloads one CRASHSITE_SENTINEL ship per system, seeded by solar+0x2490. That field is a GenSeed of the system RNG, which is reseed_scrambled(packed UA) (live-verified). Colours come from robots/sentinelproc.texture.mbin with a palette set from the ship's own seed.
resource: ../../predictor/4_seed_engine/ship_colours.py
tags: [ships, sentinel, interceptor, crash-sites, ship-appearance, current-binary, live-capture]
status: draft
generated:
  by: claude-code/claude-opus-5-5
  at: 2026-11-12T04:00:00-07:00
verified:
  - by: claude-code/claude-opus-5-5
    at: 2026-11-12T03:40:00-07:00
    method: validate_system_rng_sentinel_seed — reseed_scrambled(0xa300fc164930) GenSeed after 1080 shuffles equals live solar+0x2490 (0x52216d540e5bc2b5); no other seeding reaches it within 200000 shuffles
sources:
  - id: fixture
    resource: ../../predictor/data/ship_descriptors/live_system_rng_26540391.json
  - id: decomp
    resource: /var/home/admin/nms-re-work/decomp-26540391/
    title: FUN_141754800 (cGcAISpaceshipManager::Prepare), FUN_14175af10 (CacheShips), FUN_14175b760, FUN_141680920 lines 577-870 (local)
  - id: wiki
    resource: https://nomanssky.fandom.com/wiki/Sentinel_Interceptor
    title: Community wiki (spawn and acquisition)
  - id: parts-guide
    resource: https://hackmd.io/@Nefilm/nms-interceptor-parts-guide
    title: Community Interceptor parts and colour guide
---

# Where Interceptors come from

- **Ship class.** GcSpaceshipClasses (reflection enum at 0x144f384d8): Freighter 0, Dropship 1, Fighter 2, Scientific 3, Shuttle 4, PlayerFreighter 5, Royal 6, Alien 7, Sail 8, **Robot 9 (Sentinel Interceptor)**, Corvette 10, SwarmDrone 11.
- **Not in the civilian pool.** Robot has weight 0 for every race in `gcsolargenerationglobals` (`spaceship_weighting_rows`).
- **Crash sites.** Building class 52 `SentinelDistressSignal` (density 0/1/1/1/0/1/0/0, `NumOverridesToGenerate` 0, `RequiresCorruptSentinels`) spawns `DISTRESSSIGNAL/SENTINELCRASHSCENE.SCENE.MBIN`. So crashed Interceptors appear only at rolled sites on corrupted-Sentinel planets; there is no guaranteed override site, unlike the normal DistressSignal (overrides 1). The scene's `DATA.ENTITY.MBIN` has empty component lists, so the ship is placed by code, not by the scene. This matches the community view that crashed Interceptors are tied to dissonant systems [^wiki].
- **Per-system preload.** `cGcAISpaceshipManager::Prepare` (`FUN_141754800`):
  - sets `manager+0x68 = FMix02(solar+0x2480)`;
  - calls `CacheShips(manager, solar+0x24a0, solar+0x2490)`. CacheShips ends with `FUN_14175b760`, which looks up `CRASHSITE_SENTINEL` (in `metadata/simulation/space/aispaceshipmanager.mbin` → `SENTINELSHIP_PROC.SCENE.MBIN`), runs the part walk with seed `solar+0x2490`, and starts its texture task with no palette set and no name filter.
- **Hypothesis (unverified):** every crashed Interceptor in a system uses this preloaded ship, so they share one appearance. Community reports say a site's class is fixed; class is a separate roll and not modelled.
- **Hostile/police ships.** After the civilian pool, the system generator adds fixed AI entries (`FUN_141682720(list, 3, 0, 9, 0xb, …)` adds a class-9 entry). The texture list's `POLICE` overlay is reserved for a "POLICE" name filter.

# Seed: system RNG (live-verified)

The system generator `FUN_141680920` seeds its object RNG (`+0x510/+0x514`) with `reseed_scrambled(*param_2)`, where `*param_2` is the **packed universe address** (stored at `solar+0x2480`). After the civilian pool it draws exactly 16 GenSeeds (3 single + loop of 8 + loop of 5), then one more GenSeed → `solar+0x2490` (line 870).

For system `0xa300fc164930` that final GenSeed is the one after **1080 shuffles**, equal to the live value `0x52216d540e5bc2b5`. Plain(UA), scrambled/plain(`galaxy.system_seed`) and `galaxy.system_rng` don't reach it within 200,000 shuffles.

Consequences:
- The civilian pool here occupies shuffles 1006–1046 (21 entries × 2 shuffles; pool size 20 gives 21 for every race). Live memory holds draw 1038 (pool entry 16) in three places. Other draws seen live: 0, 522 (×24), 996, 1000, 1090.
- `ships.py` seeds the pool with a plain reseed of `galaxy.system_seed`, which contradicts this.
- The 1080 count is system-specific: it depends on everything drawn before the pool (planets, per-planet helpers). An offline formula needs that prefix counted.

# Colours

`textures/common/robots/sentinelproc.texture.mbin`:
- **FIXED:** `1` or `2` (untinted).
- **OVERLAY:** `POLICE` (MatchName) or, with an empty filter, `1` / `2` / `3` (untinted) and `4` (Paint Alternative1).
- **BASE:** `1` (Paint Primary).

Paint (palette 10) has NumColours = All, so the body colour is one of 64. This matches the community scheme list (Orange/White, Black/Custom, Custom/White, Custom/Custom; custom colour from a 64-colour palette) [^parts-guide]. Overlay 4 is the Custom/Custom scheme; which of 1–3 is which scheme isn't known yet.

All of a Sentinel ship's materials resolve to this single list, so the unverified material order in `ship_colours.py` does not affect Sentinel predictions. Robot is outside classes 2–6, so its palette set comes from its own seed (texture task state 0).

# Predictions to check in game

| Ship | Seed | FIXED | OVERLAY | Body colour (Paint Primary) | Overlay colour |
|---|---|---|---|---|---|
| Owned #4 (current) | `0x9C8DF93388C4D180` | 2 | 2 (untinted) | (0.97, 0.82, 0.42) golden yellow | — |
| Owned #0 | `0xBBF6B007C6D76BB4` | 1 | 4 (Paint Alt1) | (0.78, 0.29, 0.26) red | (0.40, 0.68, 0.77) light blue |
| Crash-site Interceptor, system `0xa300fc164930` (if the preload hypothesis holds) | `0x52216d540e5bc2b5` | 1 | 1 (untinted) | (0.98, 0.78, 0.37) golden yellow | — |

[^wiki]: Sentinel Interceptor, No Man's Sky Wiki.
[^parts-guide]: Interceptor parts guide (HackMD).

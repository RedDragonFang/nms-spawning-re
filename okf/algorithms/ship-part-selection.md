---
type: Algorithm
title: Ship descriptor part selection
description: Seeded recursive walk over a ship's procedural descriptor tree that picks parts by rarity-weighted rolls.
resource: ../../recovered/nms-spawn-predictor/4_seed_engine/descriptors.py
tags: [ships, descriptors, track-a, recovered-5.97]
status: draft
generated:
  by: claude-code/claude-opus-5-5
  at: 2026-11-10T22:50:00-07:00
sources:
  - id: mem-a
    resource: ~/.claude/projects/-var-home-admin-Documents-No-Man-s-Sky/memory/track-a-ship-descriptors.md
    title: Track A notes, 2026-06-25/26
  - id: code
    resource: ../../recovered/nms-spawn-predictor/4_seed_engine/descriptors.py
    title: Recovered parser and walk (complete)
---

> **Corrected 2026-11-12.** The 5.97 notes below were derived from plant descriptors read at the wrong pak offset. The real ship trees list `_ENGINE_`, `_WINGS_`, `_COCKPIT_` and so on directly, with no separate scene layer. The walk also follows ReferencePaths into part descriptors, and has `_PLAYER_`, group-skip and LOD-normalisation rules. Current port and live check: [ship-pool-and-part-walk-26540391](/findings/ship-pool-and-part-walk-26540391.md).

# Walk [^mem-a]

For each option group:
1. Classify every option by name: `xRARE` = rare, `xNEVER` = never, `xWEIRD` = weird, otherwise normal.
2. Weights: NORMAL and WEIRD = 20, RARE = 1, NEVER = 0. The MBIN `Chance` float is **unused**.
3. `roll = (rng_u32 * total) >> 32`, then walk the cumulative weights. Forced-match and exclude lists override the roll.
4. Recurse into the chosen option's `Children` and then its `ReferencePaths`, each with a fresh Mix02-derived sub-seed.

The walk seed is the ship's 64-bit appearance seed, unchanged (the seeds on nmseeds.club are walk seeds) [^mem-a].

# Data

The descriptor roots are `*_proc.descriptor.mbin` in `NMSARC.Precache.pak`, stored as baked bodies (lists are `i64 offset + i32 count + 0xAAAAAA01`). Tokens `_TRUNK_/_BRANCH_/_LEAF_/_ACC_` form the skeleton. Visible modules (`_COCKPIT_`, `_WINGS_`, `_CONTAINER_`…) live in `*.SCENE.MBIN` node descriptors, a layer above, which was **not yet parsed**. Living, solar and sentinel ships are parameter-driven and have empty trees.

# 5.97 anchors

`FUN_142b1dbb0` (rarity classifier), `FUN_142b20c10` (per-group pick), `FUN_142b1d130` (recursive walk), `FUN_142b1d570` (entry), `cGcAISpaceshipManager::CacheHangar` (5.97 `FUN_1415d8b20`, seed is its third argument).

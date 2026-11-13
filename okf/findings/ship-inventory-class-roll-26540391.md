---
type: RE Finding
title: Ship quality class (C/B/A/S) roll and crashed-ship type
description: FUN_1404da470 rolls C/B/A/S from a seed with the GcInventoryTable.ClassProbabilityData row for the current system's wealth. Royal and Alien ships are forced to S. Applied to a crash site's mSeed, it and the race-weighted type roll match every crashed ship seen in game so far, 3/3 types (Fighter, Explorer, Shuttle) and 2/2 classes (C, B). The type path is traced (5.97 PollToUpgradeLandmarks → SHIP_ROOT → weighted type roll); the class caller for crash sites isn't confirmed.
resource: ../../predictor/4_seed_engine/system_rng.py
tags: [ships, inventory-class, crashed-ships, current-binary]
status: draft
generated:
  by: claude-code/claude-opus-5-5
  at: 2026-11-12T23:40:00-07:00
sources:
  - id: roll
    resource: /var/home/admin/nms-re-work/decomp-26540391/0x1404da470.c
    title: FUN_1404da470 class roll (local)
  - id: aiprep
    resource: /var/home/admin/nms-re-work/decomp-26540391/0x141746acb.c
    title: cGcAISpaceshipComponent::Prepare (FUN_141746040, local)
  - id: table
    resource: metadata/reality/tables/inventorytable.mbin
    title: GcInventoryTable (Precache), ClassProbabilityData @ data+0x1a54
---

# The roll

`FUN_1404da470(inventory, cTkSeed*)`:
1. Seeds an RNG with `reseed_scrambled(seed)` and does one shuffle; u = new s0 / 2³².
2. Walks the 4 weights of `GcInventoryTable.ClassProbabilityData[wealth]` (×0.01, cumulative, `u <= sum`). Wealth comes from `solar+0x2524`.
3. The result is the class: 0 = C, 1 = B, 2 = A, 3 = S.

Table layout (from reflection; file data at 0x20):
- `ClassProbabilityData` is an array of 4 × 0x10 at offset 0x1a54, indexed by wealth (Poor, Average, Wealthy, Pirate).
- Each entry is `ClassProbabilities` f32[4] (C, B, A, S).

| Wealth | C | B | A | S |
|---|---|---|---|---|
| Poor | 60 | 30 | 10 | 0 |
| Average | 49 | 35 | 15 | 1 |
| Wealthy | 30 | 40 | 28 | 2 |
| Pirate | 5 | 5 | 5 | 5 |

Callers:
- **`cGcAISpaceshipComponent::Prepare`** (`FUN_141746040`). Ship types 6 (Royal) and 7 (Alien) are forced to class 3 (S). Otherwise it rolls with a seed built from the sign-extended int at `*(component+8)+8` (or `FUN_1409c1500` when `+0x38 == 4`). How that int relates to the pool seed isn't known.
- **`FUN_1404d7700`** (inventory set-up: class argument 4 = roll). Its callers include save/loadout set-up `FUN_14057e070`. No crash-site caller has been found yet.

# Crashed ship checks (fixture crashed_ship_observations.json)

Site `0xbc8fad15e8e3d333` (= mSeed) on home planet 1 (Average wealth, Vy'keen):
- class roll: u = 0.7017 → **B**;
- `ships.weighted_ship_class(mSeed, Vy'keen row)` → **Shuttle**, with either RNG init.

In game it was a B-class Shuttle.

From the 5.97 logs:
- `0x656ea697efa2697e` (system `0x2400fc164930`, Vy'keen, Average): Fighter "Areya HO7" → the rule gives Fighter (C; class not recorded).
- `0x49d8774ad0a1153d`: the site 15.1 m from the player's (25.46, 130.11) on planet index 4 of `0x2700fc164930` (Korvax, Poor), where they saw a green C-class Explorer "Ageol QG3" → the rule gives Explorer, C. The next site is 266 m away.

The class rule is still thin (2 classes); more sightings with the class noted would firm it up.

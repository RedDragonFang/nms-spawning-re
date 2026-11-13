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

# Review 2026-11-13: the class rule ties class to type (probably wrong)

Both rolls read the same number. The type roll uses the first shuffle word of `scrambled(mSeed)` (`u·Σweights`), and `FUN_1404da470` on the same seed uses the same word (`u` against the cumulative class row). So under the current rule the class is a function of the type:

| System (race, wealth) | Hauler | Fighter | Explorer | Shuttle | Exotic |
|---|---|---|---|---|---|
| Vy'keen, Average | C | C (2% B) | B | B, A, a few S | S |

Home system, 5,021 rolled sites on 5 planets: every Hauler is C, every Explorer B, no A or S Fighter, and S only on Shuttles and Exotics. That contradicts what players report (crashed S-class Fighters and Haulers are traded as coordinates), so the class seed is very likely **not** the mSeed.

What the two "class matches" are worth: given the type, the rule gives the Explorer a C with 81% and the Shuttle a B with 53%; an independent class roll gives 60% and 35%. The likelihood ratio is about 2:1, which is no evidence.

Code facts (build 26540391):
- `FUN_1404d7700(inventory, kind, seed*, …, class_arg, …)` calls the roll when `class_arg == 4` and then **zeroes the class unless `kind` is 3, 4 or 7**.
- It is reached from `FUN_1404d7630(inventory, kind, sizeclass, seed*)` and `FUN_1404d78c0`.
- `FUN_1408f84e0(shipdata, seed*)` generates the ship's name from the seed and then calls `FUN_1404d7630(shipdata+0x980, 3, *(shipdata+8), seed)`. It has 17 callers (decompiled to `decomp-26540391/`, not yet read): `0x140526d8a 0x1408fabf0 0x1408fad30 0x1408fadb0 0x1408fb05e 0x140f45f20 0x140f522f0 0x140f528f7 0x140f5d46d 0x140f5d75d 0x140f5d936 0x140f5da89 0x140f5db90 0x1410110e0 0x141015f58 0x14101ee37 0x14102f770`. The crashed-ship path is one of them; the seed it passes is the missing fact.

Negative results (snapshot `snap-20261112-210736-crash-visit`, decompressed to `rw.raw`):
- The site id `0xbc8fad15e8e3d333` appears 4 times: three building-site records (stride 0x248) and one `{id, 4, 1, ptr}` record at `0xb70c86d0`. None is a ship or inventory object.
- No 8-byte hit for any of 49 derived values: GenSeed 0..11 of `scrambled(mSeed)` and of the plain reseed, GenSeed and raw state after 1..6 shuffles of each, and `fmix64(mSeed)`.

In-game test that settles it: any crashed Hauler above C class, or any crashed A/S Fighter in a non-pirate system, falsifies the rule. The web app labels the class "unconfirmed".


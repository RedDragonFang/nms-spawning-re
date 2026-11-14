---
type: RE Finding
title: Ship quality class (C/B/A/S) roll and crashed-ship type
description: FUN_1404da470 rolls C/B/A/S from a seed with the GcInventoryTable.ClassProbabilityData row for the current system's wealth. Crashed ships are fully traced in build 26540391 (SpawnProceduralShipwreck → FUN_14175bf10 → FUN_1412cf900); type and class from draw 1 of scrambled(site id), Shuttle→Sail override, pool entry from draw 2 (whole-pool fallback). Live capture confirms the class B and the site id as inventory seed.
resource: ../../predictor/4_seed_engine/system_rng.py
tags: [ships, inventory-class, crashed-ships, current-binary]
status: draft
verified:
  - by: claude-code/claude-opus-5-5
    at: 2026-11-14T00:00:00-07:00
    method: decompile of FUN_1412bb9a0 (SpawnProceduralShipwreck), FUN_14175bf10, FUN_1412cf900, FUN_14174e7e0, FUN_1404d78c0; live snap-20261112-210736-crash-visit (interaction ship data class 1, AI-ship inventories seeded with the site id); emulated FUN_1404da470 and FUN_1404d7630 agree with the port; gate validate_crashed_ship_design
  - by: human:RedDragonFang
    at: 2026-11-14T11:28:00-07:00
    method: in-game blind check of a pre-registered prediction (final_checks_20261114.json); crashed Exotic named "Ultimate Chofun VI" (emulated name of home pool entry 20) found at analysis-visor -44.02, +165.15 on planet 10A3FC164930, predicted site 0x456e4148fed299c9 at -44.03, 165.17 (~20 m); Royal-style silhouette; class not yet recorded
  - by: human:RedDragonFang
    at: 2026-11-14T18:48:00-07:00
    method: in-game blind check of a pre-registered prediction; site 0x6e4b49863b0a6135 predicted Shuttle class A "Raging Sword KV8" at -42.80, 150.64; found at visor -42.81, +150.62, claim screen "Raging Sword KV8" class A, same gold design as the class-B Shuttle at 0xbc8fad15e8e3d333; first independent check of class from the site id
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

# Review 2026-11-13: class and type come from the same draw

Both rolls read the same number. The type roll uses the first shuffle word of `scrambled(mSeed)` (`u·Σweights`), and `FUN_1404da470` on the same seed uses the same word (`u` against the cumulative class row). So under the rule the class is a function of the type:

| System (race, wealth) | Hauler | Fighter | Explorer | Shuttle | Exotic |
|---|---|---|---|---|---|
| Vy'keen, Average | C | C (2% B) | B | B, A, a few S | S |

Home system, 5,021 rolled sites on 5 planets: every Hauler is C, every Explorer B, no A or S Fighter, and S only on Shuttles and Exotics. In a pirate system (row 5/5/5/5, S for 0.15 < u ≤ 0.20, C above 0.20) the S band falls on Haulers and Fighters instead.

That is a strong, checkable prediction. Players do trade coordinates of crashed S-class Fighters and Haulers, which argues against it for ordinary systems; the code path below argues for it.

## Code path (build 26540391)

- `FUN_1404d7700(inventory, kind, seed*, …, class_arg, …)` calls the roll when `class_arg == 4`, then zeroes the class unless `kind` is 3, 4 or 7.
- `FUN_1404d7630(inventory, kind, sizeclass, seed*, a5, a6, a7, a8)` passes its 8th argument as `class_arg` (assembly at `0x1404d7693`: `[rsp+0xa8]` → `[rsp+0x40]`).
- `FUN_1408f84e0(shipdata, seed*, …)` is the ship-data generator: it names the ship from the seed (`FUN_140eaf8b0`) and calls `FUN_1404d7630(shipdata+0x980, 3, *(shipdata+8), seed, …, 4)` (assembly at `0x1408f86df`: `mov ebx,4; mov [rsp+0x38],ebx`). So every ship generated this way rolls its class from the seed that names it.
- The interaction object (type at `+0x3460`, seed at `+0x58`, ship data at `+0x10c0`) sets that seed in `FUN_141015eb0`:
  - if its building (`+0x3458`) has class byte `+0x78→+0xd3 == 0x34` (52, SentinelDistressSignal): seed = building `+0xa0` (the mSeed);
  - otherwise: seed = the scene node's seed (`FUN_14187a6c0(node)+0x10`);
  - an invalid seed falls back to `+0x48`.
  `FUN_14102f770` (interaction type 0x55) and `FUN_141015f58` then call `FUN_1408f84e0(obj+0x10c0, &seed, …)`.

Still assumed, not shown: that the node in question is the crashed ship's model node and that its seed equals the building mSeed. The crashed-ships track records "the ship-model seed is the raw mSeed" from 5.97 (7/7 types in a fresh system), which supports it. The code that rolls the type for a crash site has not been located.

`FUN_1408f84e0` has 17 callers, decompiled to `decomp-26540391/`: `0x140526d8a 0x1408fabf0 0x1408fad30 0x1408fadb0 0x1408fb05e 0x140f45f20 0x140f522f0 0x140f528f7 0x140f5d46d 0x140f5d75d 0x140f5d936 0x140f5da89 0x140f5db90 0x1410110e0 0x141015f58 0x14101ee37 0x14102f770`.

What the two "class matches" are worth on their own: given the type, the rule gives the Explorer a C with 81% and the Shuttle a B with 53%; an independent class roll gives 60% and 35%. The likelihood ratio is about 2:1.

## Negative results (snapshot `snap-20261112-210736-crash-visit`, decompressed to `rw.raw`)

- The site id `0xbc8fad15e8e3d333` appears 4 times: three building-site records and one `{id, 4, 1, ptr}` record at `0xb70c86d0`. None is a ship or inventory object.
- No 8-byte hit for any of 49 derived values: GenSeed 0..11 of `scrambled(mSeed)` and of the plain reseed, GenSeed and raw state after 1..6 shuffles of each, and `fmix64(mSeed)`. So no evidence for a derived ship seed; consistent with the node seed being the mSeed itself.

## The claimed ship's seed is not the site mSeed (2026-11-13)

The game's ship-name generator `FUN_140eadaf0(namegen, seed, out, out2, type)` (called by the ship-data generator `FUN_1408f9650` with the ship's own seed) now runs in `tools/emu_nms.py` (`ship-name` command). Owned ships in the crash-visit save:

| Save seed | Scene | Name (type 0) | Seen at crash site |
|---|---|---|---|
| `0xF69A262062476CDC` | FIGHTER_PROC | "Areya HO7" | Fighter at `0x656ea697efa2697e` (5.97) |
| `0x1821B5E45320E751` | SCIENTIFIC_PROC | "Ageol QG3" | C-class Explorer at `0x49d8774ad0a1153d` (5.97) |

So both claimed crashed ships kept a seed different from their site's mSeed, and the names prove the identification. Neither seed is reachable from the mSeed: no hit in 200,000 draws (GenSeed and raw state) from plain or scrambled init of the mSeed or of `fmix64(mSeed)`. The names generated from the mSeeds themselves are not the in-game names either.

Consequences:
- **Class:** `FUN_1404da470` on the true seeds gives C for both, which matches the one class seen (Explorer C). It's still one data point, but the mSeed class rule now has no support beyond chance.
- **Type:** the type roll on the true seeds gives Fighter for both, so type does not come from the persistent seed with this roll. The mSeed type rule (3/3) stands, which suggests the site picks the type from the mSeed and then the ship gets a separate seed.
- **Next:** find where the crash site creates the ship's seed. Lead: the interaction object's seed at `+0x58` comes from the scene node seed (`FUN_141015eb0`); find who sets the crashed ship node's seed. With that seed, the name and class can be predicted and checked by name alone, since every claimed or visited crashed ship shows its name.
- The owned Shuttle `0xD7EBD15E85835144` rolls C; it isn't known to be the B-class Shuttle seen at `0xbc8fad15e8e3d333`.

Emulator additions for this: TLS block for guarded statics (`gs:[0x58]`), `__stdio_common_vsprintf`/`vsnprintf_s`, and CRT string stubs.

## The crashed ship is a pool ship (2026-11-13, later)

In the crash-visit snapshot, the scene node table (`*(0x146efe830)`: `+0x90` entry pointers, `+0xe8` handle→index; node data `**(entry+0x28)`, cTkSeed at `+0x10`, valid byte `+0x18`) holds 49,581 nodes but only 76 distinct seeds: the seed belongs to the loaded procedural resource. The only ship resource (`_SHUTTLE_SINGLE`) has seed `0x7CC040C5AFCB298E`, which is **pool entry 14 of the home system** (a Shuttle). The claimed Fighter "Areya HO7" `0xF69A262062476CDC` is **pool entry 4 of `0x2400fc164930`** (a Fighter). So crashed ships are the system's pool ships.

Rule that fits both: type from the first draw of `scrambled(mSeed)` (as before), then pool entry = `members[(s0·n)>>32]` from the second draw, where `members` are the pool indices of that type. Both give position 1 of 7.

Caveat: that second draw is the one the slot roll used to make the site a DistressSignal (slot 200..209), so it is always about 0.200..0.210 at crash sites. In effect the rule says **every crashed ship of a given type in a system is the same design**: position 1 when the type has 7 pool ships, 0 when it has 3. The two matches each had a 1-in-7 chance, so the evidence is about 1 in 49 against coincidence, but it tests only this "one design per type" form. Gate `validate_crashed_ship_design`; app and `system_rng.crashed_ship` give the pool index.

Not explained:
- "Ageol QG3" `0x1821B5E45320E751` is in no pool of systems 1..599 of its region. The sighting was matched to site `0x49d8774ad0a1153d` offline (15 m) in a 5.97 log, so the site or system may be wrong, or the ship came from elsewhere.
- **Class:** the roll on the pool seed gives A for the Shuttle seen as B. The roll on the mSeed gives B and C (2/2) but is tied to the type. Neither works; class remains open. Next: read the crashed ship's inventory class in a snapshot (ship data `+0x980`, class `+0x100`) next to a crash site with a known class.

Test in game: two crashed Fighters (or Haulers, Shuttles…) in one ordinary system that look different disprove the one-design-per-type rule.

## In-game test

In a non-pirate system: a crashed Hauler above C class, or a crashed A/S Fighter, falsifies the rule. Three or four more crashed ships with class noted (any type) would settle it either way.

## Solved 2026-11-14: the full crashed-ship rule from the game code

`cGcRegionDecoratorBuildings::SpawnProceduralShipwreck(cTkSeed site, matrix, cGcBuilding*, handle)` = `FUN_1412bb9a0`:
1. Unless the building already has a recorded ship (`FUN_14175c5a0` branch, e.g. via a 0x350-record list at `*(G+0x4deab0)+200`) or is a SentinelDistressSignal (class '4' = 52, uses `G+0x6cdfc8`), it calls `FUN_14175bf10(mgr=G+0x6cdf10, 1, 0, 0xb, matrix, &site_seed, …)`.
2. `FUN_14175bf10` with (1, 0): scrambled(site seed); **type** = race-weighted roll on draw 1 (`solar+0x2534` race row of `DAT_1452f1940`). If the type is 4 (Shuttle), or `solar+0x2e17` is set, the class-8 hash test on `FUN_14167ca00() ^ site seed` (`FUN_14167ca00` = packed system address, planet 0; probability `DAT_1452f1a28` = 0.1, `…2c` = 0.85 for Shuttles when the flag is set) turns it into **Sail** (8). **Pool entry** = `members[(n·draw2)>>32]` of that type, or `(21·draw2)>>32` of the whole pool when the pool has none.
3. `FUN_1412cf900(spawn handle, building record)` walks the spawned nodes and calls `FUN_14174e7e0(aiShip, &seed)` with seed = building `+0xa0` (the site id), rebuilding the AI ship's three inventories (`+0x7d20/+0x7f68/+0x81b0`) via `FUN_1404d78c0(..., class argument 4)` → **class roll `FUN_1404da470` on the site id**; pool types 6/7 → class 3 (S).
4. The interaction object copies the AI ship (`FUN_1408f7bd0`, ship data at `+0x10c0`, name from the pool seed with type 2).

Earlier class roll that is overwritten: `cGcAISpaceshipComponent::Prepare` (vtable `0x144bc5750`) rolls from the sign-extended handle int at `*(comp+8)+8`. That is why flying pool ships' classes are not predictable from the address (runtime handles).

Live (crash-visit snapshot): interaction `0xb68add20` (+0x3458 → building with +0xa0 = `0xbc8fad15e8e3d333`), ship data `0xb68aede0`: seed `0x7CC040C5AFCB298E`, name "Raging Sword KV8" (matches the emulated name generator), class 1 in all three inventories. The single AI-ship component `0xa3621010`: class 1, inventory seed field `+0xe0` = the site id. Emulated `FUN_1404da470`/`FUN_1404d7630`: pool seed → A (2), site id → B (1).

Consequences:
- Class and type share draw 1, as the 2026-11-13 review said, but it's the game's behaviour, not a port error.
- **S-class Fighters do occur**: a Sail-rolled Shuttle in a pool without Sails falls back to whole-pool entry ≈ 21·0.205 → entry 4 (a Fighter in Vy'keen pools) and keeps the Shuttle's class. Home system: Fighter pool #5 has S and A crashes on every large planet.
- The emulated-name proof of "Areya HO7" and the live seed stay consistent (pool entry by draw 2).

Negatives: the other writers of `+0xa80`/`+0x1b40` (`FUN_1408f6810`, `FUN_14096…`) are the player/offer ship builders (`G+0x89aa20`), not crash sites. `FUN_141023e70` uses the site id only for UI names (`FUN_140ea8b40`, `FUN_140ec2dd0`).

# In-game check: crashed Exotic (2026-11-14)

Pre-registered before the check ([log](/log.md), `nms-re-work/live-26540391/predictions/final_checks_20261114.json`): site `0x456e4148fed299c9` on home planet 1 (`10A3FC164930`) rolls DistressSignal, passes the land check (136.7 m), and draw 1 gives Exotic, pool entry 20, class S. The emulated name of pool entry 20 (`0x04F1FDCED5E3AB0E`) is "Ultimate Chofun VI".

Found in game: a crashed Exotic named **"Ultimate Chofun VI"** at visor −44.02, +165.15 (predicted −44.03, 165.17, about 20 m), with a Royal-style silhouette in the analysis visor. Name, type, position and pool entry match. This is the first predicted crashed Exotic, and the second ship identified by its emulated pool name ("Raging Sword KV8" was the first). Class still to be read in game.

# In-game check: second Shuttle, class from the site (2026-11-14)

Site `0x6e4b49863b0a6135` (home planet 1), pre-registered as Shuttle, pool entry 14, class **A**, name "Raging Sword KV8". In game at visor −42.81, +150.62 (about 20 m off): the claim screen shows "Raging Sword KV8", class A, the same gold Shuttle design as the class-B ship at `0xbc8fad15e8e3d333`. Same pool ship and name, but a different class, as the port says: class comes from draw 1 of `scrambled(site id)`, not from the pool seed. This is the first check of the class rule on a site it wasn't derived from.

Unexplained: the analysis visor labels the same wreck "Reborn-B78/WT9-A34" (Authenticated Starship, "Salvaged // A:40+28"), a name unlike the claim-screen name. It is probably a separate scan-label generator; its seed has not been looked for.


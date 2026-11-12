---
type: RE Finding
title: Ship pool unchanged on build 26540391; part walk re-ported and confirmed against live ships
description: The civilian ship-pool data and algorithm are unchanged in build 26540391 (RNG prefix not yet live-checked). The descriptor part walk was re-ported from the decompile (ReferencePaths, _PLAYER_ seeding, group-skip and LOD rules) and reproduces 6-part live windows of three owned ships exactly.
resource: ../../predictor/4_seed_engine/descriptors.py
tags: [ships, ship-pool, ship-appearance, descriptors, current-binary, live-capture]
status: stable
generated:
  by: claude-code/claude-opus-5-5
  at: 2026-11-12T03:00:00-07:00
verified:
  - by: claude-code/claude-opus-5-5
    at: 2026-11-12T02:40:00-07:00
    method: decompile of FUN_141680920 (pool, inlined), FUN_142ddd8f0 / FUN_142de15e0 / FUN_142dde500 / FUN_142dddec0 (walk); byte comparison of gcsolargenerationglobals.global.mbin and aispaceshipmanager.mbin against the 5.97 fixtures; validate_ship_appearance.validate_live_part_windows (3 ships, 6/6 in order)
sources:
  - id: windows
    resource: ../../predictor/data/ship_descriptors/live_part_windows_26540391.json
  - id: decomp
    resource: /var/home/admin/nms-re-work/decomp-26540391/
    title: Batch decompiles (local)
---

# Ship pool (system seed → civilian pool)

- **Data unchanged.** In the correctly read `gcsolargenerationglobals.global.mbin` (1268 B), all 8 race `SpaceshipWeightings` rows, the spawn-frequency multipliers and every scalar in `nms_5_97_solar.json` occur as exact bytes. `aispaceshipmanager.mbin` lists the same 30 model resources in the same order as `nms_5_97_ship_models.json`. The 5.97 note that the globals file held "asteroid data" without these values was the pak-reader bug ([hgpak-offset-base-bug](/findings/hgpak-offset-base-bug.md)).
- **Algorithm unchanged.** 5.97 `FUN_1415137f0`, `FUN_14151c030` and the GenSeed are now **inlined in the system generator `FUN_141680920`** (lines 446–557 of the decompile):
  - weighting row = `DAT_1452f1940 + race*0x30`; pool size = `DAT_1452f19e4`;
  - skip classes 0 and 5; count `max(1, trunc(size*w/Σw + 0.5))`; one Mix02 GenSeed per entry;
  - class 6 bypasses the override; class 4 uses `DAT_1452f1a2c` when `*param_4+0x2e17` is set, others `DAT_1452f1a28`;
  - class-8 override hash `0x9DDFEA08EB382D69` ×3.
  The entries are 0x40-byte records {seed @+0x20, flag @+0x28, 0x0000000b00000001 @+0x30, class @+0x38}.
- **RNG prefix:** the object RNG at generator+0x510/0x514 is reseeded from the system seed (scrambled) at line 208. Exactly **3 single draws precede the pool** (lines 424/430/438), matching `SHIP_POOL_FIXED_SUFFIX_DRAWS`. The 38-draw fixed prefix and the per-planet locator draws live in helpers (`FUN_141683ec0`, `FUN_141682bf0`, `FUN_141686ed0`, `FUN_141686400`, `FUN_141687120`, `FUN_141688bb0`) and were **not recounted**.
- **Not live-checked.** The 21 predicted pool seeds for system `0xa300fc164930` are in none of the three surface snapshots, and no pool record arrays are resident on a planet surface (the pool is a temporary handed to the AI-ship manager). Needed: a snapshot **in space or at the station** of a known system.

# Part walk (ship seed → visible parts)

The seed is the ship's 64-bit `Resource.Seed` (as in the save). Port: `descriptors.select(parse_root_file(tree), seed, DescriptorLibrary())`.

| Piece | Build 26540391 | Notes |
|---|---|---|
| Rarity classifier | `FUN_142dde500` | name @+0x44: `xRARE`→1, `xNEVER`→2, `xWEIRD`→3, else 0 (that check order) |
| Group pick | `FUN_142de15e0` | weights 20/1/0/20; skip group if any option already selected; exclude substrings; forced substring (1 match = no draw, >1 = one uniform draw); else one draw, `(s0*total)>>32`; tag filter `FUN_142de38b0` (suffix list, empty = allow all) |
| Walk | `FUN_142ddd8f0` | scrambled RNG per descriptor; chosen id LOD-normalised (`…LODn` stripped, upper-cased) and de-duplicated; each Children element: skip if all-NEVER (`FUN_142ddc0c0`), else GenSeed sub-seed, but a `_PLAYER_` group passes its own seed; each ReferencePath: load `X.DESCRIPTOR.MBIN` for `X.SCENE.MBIN` (`FUN_142dde6f0`), draw a GenSeed unless it loads and is all-NEVER, then walk it with no forced/exclude |
| Entry | `FUN_142dddec0(out, path, tags, seed, forced, filterKey)` | filterKey selects from an optional `<path>FILTER.MBIN` (`FUN_142ddefd0`) |

Parser fixes: the root is the MBIN list at 0x20 (`parse_root`); ReferencePaths are baked strings `{i64 rel, i32 len}`; Children are kept per element (`child_lists`). The 226 spacecraft descriptors are extracted to `data/ship_descriptors/descriptors/` (local, gitignored); 14 of the 40 refs hit for the owned ships have descriptors.

**Live check (scanner snapshot):** for owned ships #0 (Sentinel `0xBBF6B007C6D76BB4`), #4 (Sentinel `0x9C8DF93388C4D180`, current ship) and #8 (Scientific `0x1821B5E45320E751`), memory holds 6 consecutive 32-byte part ids next to the ship's texture paths. Each is **exactly entries 11–16 of the predicted list, in order**, including ReferencePath-derived ids such as `_GRILL_SNOUT22`. The other six ships were not loaded. The old walk (no ReferencePaths) could not produce these.

**Note (2026-11-12, later):** the 6-part windows are uninitialised stack bytes that `FUN_14063ed30` copies into texture-cache records, not a part list ([ship-colour-palettes-26540391](/findings/ship-colour-palettes-26540391.md)). They are still left-over walk output, so the check stands, but no full list exists in these records.

# Open

- Recount or live-check the pool RNG prefix (snapshot in space). **Lead:** `FUN_141680920` reseeds its RNG with `reseed_scrambled(*param_2)`, and the live `solar+0x2480` field it stores from `*param_2` is the packed universe address. `ships.py` seeds the pool with a plain reseed of `galaxy.system_seed`. Test both against a space capture.
- Full-list check: entries 0–10 and 17+ are not directly confirmed; the live windows can't provide them (stack residue). Needs a capture of the walk's output vector or the scene nodes.
- Tag filter (`FUN_142de38b0`) and forced/filterKey arguments at the ship call sites (assumed empty).
- Pairing a pool seed (system → ship) with a live ship's `Resource.Seed`.

---
type: RE Finding
title: Ship procedural-texture option choice ported (unverified); seed is the part-walk seed
description: The merge of texture-list layers into option groups and the three-phase seeded option chooser are ported from build 26540391, with MBIN layouts read from the game's reflection tables. The seed is the part-walk seed. Not live-verified, because the order of texture lists in the model's cache (which fixes the RNG order) is still unknown.
resource: ../../predictor/4_seed_engine/procedural_textures.py
tags: [ships, ship-appearance, procedural-textures, colours, current-binary]
status: draft
generated:
  by: claude-code/claude-opus-5-5
  at: 2026-11-12T01:30:00-07:00
sources:
  - id: decomp
    resource: /var/home/admin/nms-re-work/decomp-26540391/
    title: Batch decompiles of FUN_14063cbb0, FUN_14063d920, FUN_14063db80, FUN_14063f2f0, FUN_140646880, FUN_140645d90, FUN_1406457c0, FUN_142ddd370 (local)
  - id: reflection
    resource: NMS.exe .data 0x144ebb6d0-0x144ebbdc0 and 0x144ec1050-0x144ec1610
    title: Reflection field tables (name, type, size, offset per field)
---

# Data layout (from the game's reflection tables)

Each field record is 0x58 bytes: name pointer, hash/type, size, offset.

| Struct | Fields (offset) |
|---|---|
| TkProceduralTextureList | `Layers[8]` × 0x48 @0, `AlwaysEnableUnnamedTextureLayers` @0x240 |
| TkProceduralTextureLayer | `Group` s16 @0, `LinkedLayer` s16 @0x10, `Name` s16 @0x20, `Textures` list @0x30, `Probability` f32 @0x40, `SelectToMatchBase` u8 @0x44 |
| TkProceduralTexture (0x60) | `AverageColour` @0, `Name` s32 @0x10, `TextureName` @0x30, `Palette` {ColourAlt @+0, Index @+4, Palette @+8} @0x40, `Probability` @0x4c, `TextureGameplayUse` @0x50 (IgnoreName / MatchName / DoNotMatchName), `Multiply` @0x54, `OverrideAverageColour` @0x55 |
| TkProceduralTextureChosenOption (0x60) | `Colour` @0, `OptionName` s32 @0x10, `Group` @0x30, `Layer` @0x40, `Palette` @0x50, `OverrideColour` @0x5c |

ColourAlt enum: Primary, Alternative1..4, Unique, MatchGround, None (0..7). All 96 `textures/common/spacecraft/**.texture.mbin` (460 textures) parse to valid values. Example, `fighters/shared/primary`: BASE = COATING 0.15 / PANELS 0.4 / PAINTED 0.4 / STEALTH / METALBOLT / SEVENTEEN (all palette 10, Primary); OVERLAYS has probability 0.

# Pipeline (texture task `FUN_140646880`, state 5)

1. **Inputs.**
   - Seed = task+0x138, the resource descriptor's seed, which the part-walk wrapper `FUN_142ddd370` writes. So it is **the same seed as the part walk**.
   - Palette set = task+0x178: the system set for classes 2..6. Otherwise state 0 builds one from the task seed with `FUN_14063a460`.
   - Name filter = task+0x1a8, the pool entry's first 32 bytes.
   - Custom/ground colour = task+0x180.
2. **Merge (`FUN_14063d920` → `FUN_14063db80`).** For every texture list in the cache, layers 0..7 in order:
   - Groups are keyed by (layer Name, layer Group). A repeat layer adds to count and probability and ORs SelectToMatchBase.
   - Options are keyed by (texture Name, ColourAlt, Palette). A repeat adds to count and weight.
   - A new option is added only if `TextureGameplayUse` passes: IgnoreName always, MatchName if the name equals the filter, DoNotMatchName only if the filter is empty.
   - A new group is kept only if it has at least one option.
3. **Choose (`FUN_14063f2f0`).** RNG = `reseed_scrambled(seed)`.
   - **Phase 1**, per group: probability /= count. If p > 0, draw once. If `u < p` and the group is not SelectToMatchBase, average the weights, draw again, and take the first option whose float32 running sum exceeds `u·total`. One record per group either way; the default is empty with palette 4.
   - **Phase 2**, per texture list: its first `BASE`/unnamed layer gets a record (first texture passing the filter, no RNG) unless a record already matches name, alt and palette.
   - **Phase 3**, per group: draw once more. If it passes and the group is SelectToMatchBase, copy the option name of the BASE record with the same Group, taking alt/palette from the group's option of that name.
   - **Colour:** MatchGround or forced → custom; None → 0; alt < 4 → `paletteSet[pal].colour[alt]`; Alternative4/Unique → `colour[3]`.

# Material chain (offline, 2026-11-12)

`FUN_14063d400(cache, resource)` (task state 4) builds the cache:
1. It asks the generated model resource for its material handles (virtual call at vtable+0xd8).
2. Per material, in that order, it appends a 0x228 `cGcProceduralMaterialMapping`: sampler 0 = the material's `gDiffuseMap`, sampler 1 = `gDiffuse2Map`.
3. Each sampler's list is `<path with up to 4 extensions stripped>.TEXTURE.MBIN` (`FUN_14063eaf0`), when it exists.

The chooser runs once per sampler with the same seed. New code: `scene_mbin.py` (TkSceneNodeData/TkMaterialData readers, layouts from reflection: node `Attributes` @0, `Children` @0x10, `Name` @0x30, `Type` @0x40; material `Samplers` (0x50) @0x50, sampler `Map` @0x20, `Name` @0x30), `game_files.py` (on-demand pak reads cached in ignored `data/game_files/`) and `ship_colours.py` (seed → parts → materials → lists → options).

**Hypothesis (unverified)** for the vtable+0xd8 material list: depth-first over `<model>_proc.scene.mbin`. REFERENCE nodes load their SCENEGRAPH; nodes named `_…` are kept only if the part walk selected them (case-insensitive); each MESH `MATERIAL` is taken once, in first-seen order. Under this hypothesis:
- owned scientific ship #8 → 53 materials, 23 diffuse lists, 12 chosen options (pinned in `validate_ship_colour_pipeline`);
- the Sentinel ships use `textures/common/robots/sentinelproc.texture.mbin` (layers FIXED/OVERLAY/BASE).

Player-owned ships are assumed to take task state 0's path (palette set from the ship's own seed), since their colours don't change between systems.

# Not yet known

- **Material order.** The vtable+0xd8 implementation was not found: the resource classes have no RTTI names, and a slot-27 vtable scan was too noisy. Also open: whether materials repeat in the list (`FUN_14063ed30` checks for an existing record with the same material key).
- **Next capture:** read the resource manager `*(0x146efe870)` (+0x5c count, +0x60 array) → the ship model resource → its material list. That checks the order without the transient texture task.
- **Live check.** Chosen-option vectors don't persist after generation. A scan of the scanner snapshot found one plausible record (a Sentinel ship: BASE → COATING, Alternative1, palette 20) amid freed data. Procedural ships save empty `ProceduralTexture.Samplers`.

# Negative

- The scanner snapshots can't show the resource manager: `snapshot.py` skips mappings over 1 GiB, and the 1.7 GiB main heap `0x02d10000-0x6bc00000` that holds it (`*(0x146efe870)` = `0x21930000`) was never saved. Future captures must chunk large mappings instead of skipping them.

- The 0x228-stride records with ship texture paths in the snapshots are freed 0x230 request blocks from `FUN_14063ed30` (list pointer 0, unrelated neighbours), not the cache table.

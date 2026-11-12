---
type: RE Finding
title: System colour-palette set ported and bit-exact against live memory; AI-ship texture path mapped
description: The 66-palette colour set each solar system generates (and AI ships of classes 2-6 pass to their procedural textures) is ported from build 26540391 and matches live memory 66/66, bit-exact. Its seed is the packed universe address, not the hashed system seed. The per-ship texture-layer chooser is located but not yet ported.
resource: ../../predictor/4_seed_engine/palettes.py
tags: [ships, ship-appearance, palettes, colours, procedural-textures, current-binary, live-capture]
status: stable
generated:
  by: claude-code/claude-opus-5-5
  at: 2026-11-11T23:30:00-07:00
verified:
  - by: claude-code/claude-opus-5-5
    at: 2026-11-11T23:20:00-07:00
    method: decompile of FUN_14063a460, FUN_14063ab90, FUN_14021fe40, FUN_141680920 (lines 405-417), FUN_14175af10; validate_ship_appearance.validate_live_palette_set (66/66 palettes, indices and RGBA floats bit-exact vs scanner snapshot)
sources:
  - id: fixture
    resource: ../../predictor/data/palettes/live_palette_set_26540391.json
  - id: decomp
    resource: /var/home/admin/nms-re-work/decomp-26540391/
    title: Batch decompiles (local)
---

# Palette set (seed → 66 × 5 colours)

| Piece | Build 26540391 | Notes |
|---|---|---|
| Palette-set generator | `FUN_14063a460(table, biome, sub, &seed, 0x42, out)` | out = 66 records × 0x70: 5 RGBA float colours, then 5 i32 indices |
| One palette | `FUN_14063ab90(table, biome, sub, palette, 5, colours, idx, rng)` | per colour: two RNG shuffles; the top 3 bits of each new low word are (row a, column b) |
| Colour lookup | `FUN_14021fe40(table, biome, sub, palette, idx)` | `table + (palette*0x41 + idx)*0x10`; falls back to slot (0x10, 0) when the slot or palette is empty |
| Palette manager | `[*(0x146f6c288)+0x72b610]+0x523090` | slot (biome 0x10 = All, sub 0) is `metadata/simulation/solarsystem/colours/basecolourpalettes.mbin` (0x20 header + 66 × 0x410: 64 RGBA + i32 NumColours) |

**Pick by NumColours** (1/4/8/16/All = enum 1..5; 0 falls through to the 64-colour rule):
- 1 → 0;
- 2 → `((a>>2)*8 + (b>>2))*4`, giving {0, 4, 32, 36};
- 3 → `b`;
- 4 → `((b>>1) + (a>>1)*8)*2`;
- else → `b + a*8`.

A colour within squared RGB distance 2.3283064e-10 of one already chosen moves to `idx+1 mod 64`, at most 64 times. The stored index is the pre-mask value.

**Draw order:**
1. Palettes 0..0x33 from `reseed_scrambled(seed)`; the state is saved just before palette 10.
2. Child seed A = `gen_seed()`; palettes 0x20, 0x23, 0x22, 0x25, 0x21 and 0x24 each restart from `scrambled(A)`.
3. Child seed B = `gen_seed()`; palettes 0 and 0x33 each restart from `scrambled(B)`.
4. Palettes 0x34..0x41 use `scrambled(gen_seed())`, drawn from the state left after 0x33. Palette 0x38 instead continues the state saved before palette 10, so it repeats palette 10 when NumColours match.

**Seed: the packed universe address.** The system generator `FUN_141680920` stores its `cTkSeed` argument at `solar+0x2480` (line 281) and writes the set to `solar+0` (line 417). Live, `solar+0x2480` = `{0xa300fc164930, valid 1}`, the system's packed UA. `galaxy.system_seed(UA)` = `0x4d42092e07c29231` is a different field (`solar+0x2678`). Seeding with it gave 0/66; seeding with the UA gives **66/66, indices and every RGBA float bit-exact**.

# AI ships: where the palettes go

`FUN_14175af10` is `cGcAISpaceshipManager::CacheShips(cTkDynamicArray<cGcAISpaceshipPreloadCacheData,17> const&, u64)` (named by its lambda's RTTI). It:
1. Builds the palette set from `solar+0x2480` once (same call as above).
2. For each 0x40-byte pool entry (seed +0x20, flag +0x28, class +0x3c): if the flag is set, it walks parts with the entry seed (`FUN_142ddd370` → `FUN_142dddec0`). Otherwise it hashes a seed from `manager+0x68`, `0x9ae16a3b2f90404f`, type, class and a per-model counter (`FUN_142dea6f0`/`FUN_142dec190`/`FUN_142de8bb0`, not ported).
3. Starts a procedural-texture task `FUN_140645d90(ProcTexManager = 0x146f6c288+0x930d90, …, descriptorPath, &parts, 0, palettes, …)`. It passes the system palette set **only for class values 2..6**, and NULL otherwise.

The texture-layer chooser is `FUN_14063f2f0`. It reads 0x40-byte groups: probability f32 at +0x14 divided by the i32 at +0x10, a skip flag at +0x38, and options at +8 with stride 0x38 (weight +0x30, palette enum +0x20, colour-alt +0x28). For each group it draws `u < probability` and then a weighted pick `u*total`. The colour comes from the custom colour (palette 6 or forced), none (7), `palettes[(alt*7+pal)]` (pal < 4), or `paletteSet[alt*0x70 + 0x30]`. **Not yet ported**: the group/option layout has to be matched to `TkProceduralTextureList` (`textures/common/spacecraft/**.texture.mbin`, 96 files in Precache), and the task's seed has to be traced.

# Negative / corrections

- **The live 6-part windows are stack leftovers, not a part list.** `FUN_14063ed30` copies a full uninitialised 256-byte stack buffer into each 0x228-stride texture-cache record (path field). Part ids 11–16 are residue from the walk's stack frame, so a full-list check can't come from these records. Searched for 32-byte-stride runs of predicted ids in all three snapshots: the longest run is 6, at identical addresses in every snapshot.
- `hgpak.py` raises "Unknown frame descriptor" on most Tex*/Mesh* paks (not needed here; Precache holds all texture lists and palettes).

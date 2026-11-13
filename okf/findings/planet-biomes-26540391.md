---
type: RE Finding
title: Planet biome, subtype and start-planet class from the address
description: The system generator's FUN_141682bf0 picks every body's biome, biome subtype and class on the same RNG straight after the body layout. Ported with the game's biome tables; 16/16 planets match (two live systems on build 26540391 plus the 5.97 capture). The 5.97 "planet_type" and "relic_gate" fields are the biome and subtype.
resource: ../../predictor/4_seed_engine/planets.py
tags: [planets, biomes, system-generator, rng, current-binary, live-capture]
status: stable
generated:
  by: claude-code/claude-opus-5-5
  at: 2026-11-13T01:10:00-07:00
verified:
  - by: claude-code/claude-opus-5-5
    at: 2026-11-13T01:05:00-07:00
    method: validate_ship_appearance.validate_planet_biomes — biome/subtype/class of 10 bodies in systems 0xa300fc164930 and 0xd300fc164930 (live solar+0x21b0..+0x21b8 and cGcPlanetGenerationInputData at planet block +0x3b30) and biome/subtype of 6 planets of 0x2700fc164930 (5.97 planet_attrs_groundtruth.json), all exact
sources:
  - id: chooser
    resource: /var/home/admin/nms-re-work/decomp-26540391/0x141682bf0.c
    title: FUN_141682bf0 biome/subtype chooser and FUN_141683d10 subtype pick (local)
  - id: tables
    resource: metadata/simulation/solarsystem/biomes/
    title: biomelistperstartype.mbin, biomefilenames.mbin, biomefilenamesarchive.mbin (Precache)
---

# Where the attributes live (build 26540391)

- **`cGcPlanet`.** Blocks start at `0xb27f8e50 + k·0xD9170` in this run's heap. Offsets have shifted by +0xD0 against 5.97:
  - biome `+0x3308` (5.97 "planet_type" `+0x3238`);
  - subtype `+0x330c` ("relic_gate");
  - water level `+0x31c8` (0 or 120);
  - per-race Sentinel flags `+0x351c + race·0x18`;
  - scrap flag `+0x3b1e`;
  - `cGcPlanetGenerationInputData` at `+0x3b30`: Seed `+0x20`, Biome `+0x30`, BiomeSubType `+0x34`, Class `+0x38`, PlanetIndex `+0x3c`, PlanetSize `+0x40`, Star `+0x48`, HasRings `+0x4d`, Prime `+0x52`.
- **Solar body records** at `solar+0x21a0 + 0x58·i`: seed, biome `+0x10`, subtype `+0x14`, class `+0x18`, index `+0x1c`, size `+0x20`, star `+0x28`.
- **Biome tables** at `solar+0x522bb0` (biomefilenames), `+0x522bb8` (biomefilenamesarchive) and `+0x522bc0` (biomelistperstartype). The parsed MBINs match the live objects.

# Algorithm

The full algorithm is in the `planets.py` docstring. In short:
1. The RNG continues from the layout's main state, after 1 + 3·non-moons + moon rotations + 1 draws (12 in both systems).
2. Per base body: one biome draw, then one subtype draw.
   - The start planet (index = `insertion_limit − 1`) is class Initial and draws from `ValidStartPlanetBiome` (Toxic, Scorched, Radioactive, Frozen).
   - Other bodies use the star colour's 17 `BiomeProbability` weights. Yellow: Lush 2, Toxic/Scorched/Radioactive/Frozen/Barren 1, Dead 2.
3. A body is re-rolled when it repeats the previous biome.
4. Dead → Weird with chance 0.5 on a separate `scrambled(UA)` RNG.
5. Additional (Prime) bodies use a local RNG branch: one shuffle, then skip (s0 mod 11) + 3, then `PrimeBiomeProbability`.

Tables are read from the game files by `biome_tables.py`. Builds 5.97 and 26540391 give identical results.

# Not ported

- **Water level** (0 vs 120). It differs between planets with the same biome and subtype, so it's a per-planet roll, probably `GcTerrainControls.WaterActiveFrequency` (biome file `Terrain +0x70`) against the planet RNG, with `SeaLevelStandard` = 120. No direct writer of `+0x31c8` exists (it's a block copy).
- **Sentinel and scrap flags.**

For DistressSignal crash sites these matter only for the underwater check (water) and the Waterworld table (biome, now known).

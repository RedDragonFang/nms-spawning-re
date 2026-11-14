---
type: RE Finding
title: Where the planet terrain context (planet+0x2090) is built, build 26540391
description: FUN_1416bde60 fills the noise layers of the planet's terrain context (the slice terrain_elevation.py reads) from a row of the voxel-generator settings table chosen by planet+0x332c, rolling each layer with FUN_1416c9180 / FUN_1416ca980. Leads for deriving terrain (and so water/slope acceptance and the override crash site) from the address; not ported yet.
resource: ../../predictor/4_seed_engine/terrain_elevation.py
tags: [terrain, crash-sites, override, current-binary, leads]
status: draft
generated:
  by: claude-code/claude-opus-5-5
  at: 2026-11-14T02:00:00-07:00
sources:
  - id: decomp
    resource: /var/home/admin/nms-re-work/decomp-26540391/0x1416bde60.c
    title: FUN_1416bde60 planet terrain build (local)
  - id: live
    resource: /var/home/admin/nms-re-work/live-26540391/snap-20261112-210736-crash-visit
---

# The builder

`FUN_1416bde60(job)`: planet = `*(job+0x818)`, generation inputs at planet+0x60, generator object `lVar31 = *(G+0x72b610) + 0x522b40`.

- Settings row: `*(solar+0x523050) + planet[+0x332c] * 0x22a0` (array loaded from `METADATA/SIMULATION/SOLARSYSTEM/VOXELGENERATORSETTINGS.MBIN`, path built in `FUN_1416df250`, load `FUN_1416e34b0`).
- Noise layers (job flag bits 1, 2, …): `FUN_1416c9180(gen, tmp, row+0x1c10+0x84·k, row+0xac0+0x84·k, planet+0x32a0)` → copied to planet `+0x2b50 + 0x84·k` (= terrain context `+0xac0`…`+0xe5c`, exactly `terrain_elevation.LAYER_OFFSETS`).
- Grid layers: `FUN_1416ca980(gen, tmp, row+0x2030+0x40·k, row+0xee0+0x40·k, …)` → context `+0xee0…`.
- `FUN_1416c9b00` fills a further block (`local_res8 = planet+0x2090`, `FUN_14020db70`).
- Job byte `+0x40` set: a fresh seed from the job RNG (2 draws + Mix) is written to planet `+0x3280`; in the snapshot `+0x3280` = the planet seed.

# Live values (planet 1 of 0xa300fc164930, crash-visit snapshot, planet object 0xb27f8e40)

`+0x332c` = 8 (terrain settings index), `+0x3280` = planet seed, `+0x32a0…` = per-planet scale floats (0.75, 0.75, 1, 1, 1, …, 0.25, 0.25, 0.25, 0.5), `+0x3318` = 0x1b.

# To do (next session)

1. Find who sets planet `+0x332c` (no direct store in 0x1416…; it arrives by block copy with the generation inputs) — likely a per-biome/subtype field (`TerrainSettings` index) or a roll on the planet seed.
2. Parse VOXELGENERATORSETTINGS.MBIN rows (0x22a0 bytes) with the reflection tables (as for the ship tables).
3. Port `FUN_1416c9180` / `FUN_1416ca980` / `FUN_1416c9b00`; check against the live context of planet 1 (fixture `terrain_ctx_planet1_26540391.json`), then use `terrain_elevation` + the acceptance gate for water/slope and the override crash site.
4. Alternative oracle: emulate `FUN_1416c9180` on the snapshot with the live row to confirm the port before working upstream.

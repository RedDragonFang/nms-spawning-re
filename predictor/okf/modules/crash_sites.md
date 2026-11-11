---
type: Engine Module
title: crash_sites
description: NMS 5.97 crashed-ship / planet-building seed cascade. The core of Track B, including the validated terrain-sector Voronoi transform.
resource: 4_seed_engine/crash_sites.py
tags: [track-b, confirmed, hard-gate]
timestamp: 2026-07-03T00:00:00Z
status: mSeed pipeline CONFIRMED end-to-end; planet placement table, captured-context terrain elevation, and FUN_1414d6680 acceptance gate are now ported; override-list address-only position/sector_id derivation still open
---

Ports the recovered portions of `cGcPlanetBuildingGenerator::SetupBuildingFilenames`
(`FUN_1414dc770`) and the terrain-sector building-placement pipeline
`FUN_14115b500 -> FUN_141183140 -> FUN_1414d5d10 -> optional FUN_1414d6820`.

Key exports:

- `terrain_sector_record` / `building_placement_sector_record` — the
  validated `FUN_1418215f0` Voronoi transform. See
  [sector_transform_voronoi](../findings/sector_transform_voronoi.md).
- `enumerate_building_sector_ids`, `building_sector_cell_cube`,
  `building_sector_record_for_cell` — whole-planet offline sector
  enumeration. See
  [mseed_equals_building_sector_id](../findings/mseed_equals_building_sector_id.md).
- `terrain_hash_position` — the final sector_id hash; correct and unchanged
  since before the Voronoi fix.
- `sector_selector_rng_seed`, `select_primary_building_for_sector`,
  `region_placement_table` — sector_id -> which building gets placed (no
  RNG in the table itself). Not yet gated against `mSeed`-filtering; see
  [Open question: sector placement-table filter](../open_questions/sector_placement_table_filter.md).
- `terrain_acceptance_gate_1414d6680` — slope/water/height-band predicate
  used by the override-list terrain acceptance wrapper. See
  [terrain_acceptance_gate](../findings/terrain_acceptance_gate.md).
- `region_building_count` — per-cell building counts (bookkeeping only, no
  RNG — see [reseed_cipher_moot_for_mseed](../findings/reseed_cipher_moot_for_mseed.md)).
- `planet_voronoi_seeds`, `voronoi_point_divisions`,
  `planet_generation_subseeds` — derive the mSeed-enumeration inputs
  (`VoronoiPointSeed`/`VoronoiSectorSeed`/`VoronoiPointDivisions`) from
  `planet_seed` (+ radius), replacing live capture. See
  [voronoi_seed_derivation](../findings/voronoi_seed_derivation.md).
- `apply_grouped_building_offsets` — multi-building cluster spatial offsets.
- `world_position_to_lat_long` — exact round-trip, used to anchor
  predictions to in-game Analysis Visor readouts.

The captured-context terrain-height lookup used by the override acceptance
path now lives in [terrain_elevation](terrain_elevation.md), not this module.

# Validation

`5_validation/validate_crash_sites.py` — see
[validate_crash_sites](../validators/validate_crash_sites.md) for the full
function-by-function gate list.

# Related

* [Track B — Crashed Ships](../tracks/track_b_crashed_ships.md)
* [region_attribute_chain](region_attribute_chain.md), [game_globals](game_globals.md)
* [gdb_capture_sector_transform tool](../tools/gdb_capture_sector_transform.md)

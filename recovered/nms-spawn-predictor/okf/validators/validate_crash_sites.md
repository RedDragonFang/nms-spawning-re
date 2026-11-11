---
type: Validator
title: validate_crash_sites
description: The largest suite — crash-site seed formulas, the terrain sector transform, mSeed enumeration, and globals scalars.
resource: 5_validation/validate_crash_sites.py
tags: [track-b, gate, hard-gate]
timestamp: 2026-07-03T00:00:00Z
status: PASS, including sector-transform/mSeed parity, the 2026-07-04 terrain-elevation parity gate, and the FUN_1414d6680 acceptance-gate predicate
---

Function-by-function gates (see `resource` for line numbers):

| Function | Gates |
|---|---|
| `validate_captured_planet_attrs` | live planet-attrs capture count (6 planets) |
| `validate_planet_seed_anchor` | [planet_seed_anchor](../findings/planet_seed_anchor.md) (12/12) |
| `validate_content_seed_index0` | [content_seed_planet_constant](../findings/content_seed_planet_constant.md) (6/6) |
| `validate_content_seed_is_planet_constant` | same finding, constancy check (6/6) |
| `validate_generator_seed_anchor` | [generator_seed_anchor](../findings/generator_seed_anchor.md) (6/6) |
| `validate_building_generator_entry_state` | reseed-cipher RNG state, see [reseed_cipher_moot_for_mseed](../findings/reseed_cipher_moot_for_mseed.md) (1 live capture) |
| `validate_sector_transform_ground_truth` | [sector_transform_voronoi](../findings/sector_transform_voronoi.md) — hard **PARITY (6/6)** |
| `validate_mseed_sector_enumeration` | [mseed_equals_building_sector_id](../findings/mseed_equals_building_sector_id.md) — hard **PARITY (14/14)** |
| `validate_terrain_elevation_live_samples` | [terrain_elevation_height_port](../findings/terrain_elevation_height_port.md) — hard **PARITY (60/60)** |
| `validate_terrain_acceptance_gate` | [terrain_acceptance_gate](../findings/terrain_acceptance_gate.md) — edge cases for the pure `FUN_1414d6680` predicate |
| `validate_crashed_ship_scalars` | [crashed_ship_scalars](../findings/crashed_ship_scalars.md) (6 named) |
| `validate_known_site_roundtrip` | placed-site + native-terrain-input cases, tolerates off-planet/degenerate positions |
| `validate_voronoi_seed_derivation` | [voronoi_seed_derivation](../findings/voronoi_seed_derivation.md) — planet_seed -> +0x32FC/+0x3300/+0x32F8 (6/6) |

# Related

* [crash_sites module](../modules/crash_sites.md)
* [Track B — Crashed Ships](../tracks/track_b_crashed_ships.md)

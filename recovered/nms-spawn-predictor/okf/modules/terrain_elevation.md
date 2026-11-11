---
type: Engine Module
title: terrain_elevation
description: Single-point native terrain-height lookup used by Track B crash-site terrain acceptance.
resource: 4_seed_engine/terrain_elevation.py
tags: [track-b, terrain, confirmed, hard-gate]
timestamp: 2026-07-04T00:00:00Z
status: captures-native-context -> height port confirmed against 60 live samples; address-only context derivation and acceptance gates remain open
---

Ports the captured-context terrain-height path:

`FUN_14115b1a0 -> FUN_142982010 -> FUN_142b28870/FUN_14181f840 + FUN_14297c330`

Key exports:

- `terrain_elevation` — returns the native height for one world-space
  position and terrain context dump.
- `terrain_elevation_details` — same calculation with per-layer diagnostics.
- `fbm_14181f840`, `ridge_noise_142b287c0`, `terrain_noise3_f32` — ported
  lower-level primitives used by the layer evaluator.

# Validation

`5_validation/validate_crash_sites.py::validate_terrain_elevation_live_samples`
gates against
`data/crash_sites/fixtures/terrain_elevation_live_20260704.json`: 60/60 live
samples with max absolute error below `0.01`.

# Related

* [terrain_elevation_height_port](../findings/terrain_elevation_height_port.md)
* [Track B — Crashed Ships](../tracks/track_b_crashed_ships.md)
* [crash_sites](crash_sites.md)

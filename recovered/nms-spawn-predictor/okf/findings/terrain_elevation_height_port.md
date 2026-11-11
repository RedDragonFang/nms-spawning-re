---
type: RE Finding
title: FUN_14115b1a0 terrain elevation is ported for captured terrain contexts
description: The single-point terrain-height path through FUN_14115b1a0, FUN_142982010, FUN_142b28870, FUN_14181f840, and FUN_14297c330 now reproduces the 2026-07-04 live height fixture at rounding-level error.
resource: 4_seed_engine/terrain_elevation.py
tags: [track-b, terrain, confirmed, hard-gate]
timestamp: 2026-07-04T00:00:00Z
status: CONFIRMED, hard PARITY (60/60 live samples; mean diff -0.00027, MAE 0.00114, max abs 0.00643)
---

`terrain_elevation.terrain_elevation` promotes the previously WIP-only port
of the native height lookup used by crash-site terrain acceptance. It starts
from the native/captured terrain context bytes and a world-space position;
deriving that context from address-only planet generation remains separate
work.

Confirmed pieces:

- `FUN_14115b1a0` outer blend over the six terrain layer descriptors at
  `+0xe5c`, `+0xdd8`, `+0xac0`, `+0xb44`, `+0xbc8`, and `+0xc4c`.
- `FUN_142982010` batch-of-1 reduction into a single layer evaluation.
- Type-3 `FUN_142b28870` dispatch into scalar `FUN_14181f840`, including
  the objdump-verified tail remap/bias parameters that Ghidra's pseudocode
  initially hid by miscounting the call arguments.
- `FUN_14297c330` ridge/terrace remap, including the decisive split-radius
  detail: the main remap uses `sqrt(max(0.5, layer+0x60))`, while ridge
  jitter uses `sqrt(layer+0x60)` without the `0.5` floor.

# Validation

`validate_crash_sites.validate_terrain_elevation_live_samples` gates the
port against `data/crash_sites/fixtures/terrain_elevation_live_20260704.json`:
60/60 live samples, mean diff `-0.00027`, MAE `0.00114`, max abs `0.00643`.

# What this does NOT close

This does not derive the terrain context from the address chain, nor does it
finish the override-list accept/reject path. The next Track B terrain work is
`FUN_1414d6680` (slope/water gate), sentinel-mode `FUN_141183140`, and the
surrounding `FUN_1414da2f0` raw-position acceptance path.

# Related

* [Track B — Crashed Ships](../tracks/track_b_crashed_ships.md)
* [Open question: sector placement-table filter](../open_questions/sector_placement_table_filter.md)
* [terrain_elevation module](../modules/terrain_elevation.md)
* [gdb_capture_terrain_elevation tool](../tools/gdb_capture_terrain_elevation.md)

# Citations

[1] `data/crash_sites/fixtures/terrain_elevation_live_20260704.json`
[2] `docs/track_b_terrain_elevation_port_wip.py`

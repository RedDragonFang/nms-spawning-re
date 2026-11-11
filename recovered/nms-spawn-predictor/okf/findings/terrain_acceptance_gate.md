---
type: RE Finding
title: FUN_1414d6680 terrain acceptance gate is ported
description: The slope/water/height-band callee used by FUN_1414d58a0 is ported as a pure predicate with objdump-pinned ABI and constants.
resource: 4_seed_engine/crash_sites.py
tags: [track-b, terrain, acceptance, confirmed]
timestamp: 2026-07-04T00:00:00Z
status: CONFIRMED for the pure callee predicate (objdump-pinned ABI/constants; validator-gated edge cases); full FUN_1414d58a0 wrapper remains open
---

`crash_sites.terrain_acceptance_gate_1414d6680` ports the pure
slope/water/height-band accept predicate called by `FUN_1414d58a0` after
the captured-context terrain-height lookup and normal/slope calculation.

Objdump against the real NMS 5.97 `NMS.exe` confirms the ABI:

- `xmm0` = slope/normal-derived value from `FUN_14115c4d0`
- `xmm1` = terrain height
- `xmm2` = planet water level
- `r9` = `planet+0x3258` spawn-data holder
- stack `[rsp+0x28]` = spawn row index

The callee dereferences the spawn-data holder and reads one
`cGcBuildingSpawnData` row at stride `0xe0`, using:

- row `+0x9c` as the placement/water mode
- row `+0xb4` as maximum accepted terrain height
- row `+0xbc` as minimum accepted terrain height
- holder byte `+0x4e` as a force-water-mode-accepted override

The same disassembly plus `.rdata` dump pins the three water thresholds used by
the predicate:

- `DAT_144869c88 = 5.0`
- `DAT_144869d98 = 35.0`
- `DAT_144869dd8 = 60.0`

# Validation

`validate_crash_sites.validate_terrain_acceptance_gate` gates edge cases for:

- inclusive min/max terrain-height bands
- inclusive slope range `[0.0, 1.0]`
- shallow-water rejection for ordinary rows
- shallow-water acceptance for modes `1` and `2`
- strict deep-underwater rejection below `water_level - 60.0`
- mode-3 underwater acceptance at least `35.0` below water
- holder `+0x4e` force-accept behavior

# What this does NOT close

This finding does not port the whole acceptance wrapper. Still open:

- `FUN_1414d58a0`'s call to sentinel-mode `FUN_141183140`, which turns a
  candidate vector into the local position/sector metadata consumed by height
  and slope checks.
- `FUN_14115c4d0` slope/normal calculation, except for its already-pinned
  position as the source of `xmm0`.
- A live fixture of actual `cGcBuildingSpawnData` row `+0x9c/+0xb4/+0xbc`
  values for override rows, if a stronger native-row parity gate is wanted.
- The later raw-position to `{sector_id, valid, spawn_row}` conversion for
  override-list entries.

# Related

* [terrain_elevation_height_port](terrain_elevation_height_port.md)
* [Open question: sector placement-table filter](../open_questions/sector_placement_table_filter.md)
* [Track B — Crashed Ships](../tracks/track_b_crashed_ships.md)

# Citations

[1] `objdump -d -Mintel --start-address=0x1414d6680 --stop-address=0x1414d6760 NMS.exe`
[2] `objdump -s --start-address=0x144869c80 --stop-address=0x144869de0 NMS.exe`
[3] `5_validation/validate_crash_sites.py::validate_terrain_acceptance_gate`

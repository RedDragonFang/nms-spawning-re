---
type: Research Track
title: Crashed ships, buildings and portals
description: Offline prediction of crash-site coordinates, ship class and portal positions on a planet; the most advanced track in 5.97.
tags: [track-b, crash-sites, buildings, portal, recovered-5.97]
status: draft
generated:
  by: claude-code/claude-opus-5-5
  at: 2026-11-10T22:50:00-07:00
sources:
  - id: mem-status
    resource: ~/.claude/projects/-var-home-admin-Documents-nms-spawn-predictor/memory/project_nms_spawn_predictor_status.md
    title: Status notes 2026-06-30 to 2026-07-08
  - id: mem-b
    resource: ~/.claude/projects/-var-home-admin-Documents-No-Man-s-Sky/memory/track-b-crash-sites.md
    title: Track B notes (59 KB)
  - id: old-okf
    resource: ../../recovered/nms-spawn-predictor/okf/
    title: Recovered OKF v0.1 bundle (findings, open questions, track page)
---

# Where 5.97 work ended (2026-07-08) [^mem-status]

**Working offline** (live-verified in 5.97):
- Planet seed → Voronoi seeds → lattice enumeration → sector_id/mSeed → placement-table slot roll → building class → exact lat/long. Pre-predicted crash sites were found in-game at the predicted coordinates (visor-exact 3/3).
- Ship class at a crash site: the ship-model seed is the raw mSeed, with the scrambled RNG init. In a fresh system, all 7 real sites had the correct class (Shuttle, Fighter, Hauler).
- The slot-roll fix (f32 `×999.0`) made 18/18 labeled cells separate; one confirmation flight was still pending.
- Portal positions: building-definition cells index `GcBuildingClassification`; cell 16 = Portal, one per planet in the override list. Live hit 1/1.

**Key facts**:
- Spawn-row indices are per-planet, never stable class ids. Attribute rows via the cell ranges, not fixed numbers.
- `cGcPlanet+0x31a0` and `+0x3a80` equal `planet_seed`, bit-exact.
- `cGcBuildingSpawnData+0x68` is a per-planet constant, **not** a per-ship seed.
- The placement table is built once per launch from the static `PLANETBUILDINGTABLE.MBIN`, so it is extractable offline once the planet attributes are known.

**Open**:
- Derive `planet_type` (`cGcPlanet+0x3238`) and `relic_gate` (`+0x323c`) from the seed. The recommended next step was a live watchpoint on those writes, after two static leads were refuted.
- Override-list positions and sector_ids offline, and sentinel-mode placement.
- Ship names recur per class per planet (a small class-keyed pool), not yet modelled.
- Ruled out as the per-cell selector (don't redo): the terrain acceptance gate and override-list membership. Flora density and the curvature heuristic were also tested.

# Code state (2026-11-11)

`predictor/4_seed_engine/crash_sites.py` again has the float32 Voronoi block (transform, seeds, divisions, enumeration, locator), the f32 `×999.0` slot roll, and `live_table_cell_ranges` / `spawn_row_building_class` with `BUILDING_CLASS_NAMES` read from the current binary. `validate_crash_sites.py` runs end to end: 14/14 mSeeds, the human anchor, the July locator pins, and the k=0 live seed tuple. Gates whose live fixtures were lost print SKIP. `terrain_elevation.py` is complete.

Still lost: `tools/predict_planet_crash_sites.py` and `tools/predict_planet_portal.py`, plus fixtures such as `slot_roll_999_fix_labeled_cells_20260708.json`, so the 18/18 labeled-cell gate cannot be re-run. The 5.97 fixture planets enumerate at divisions 412 / 546 / 66; see [voronoi-path-unchanged-current-binary](/findings/voronoi-path-unchanged-current-binary.md).

# Algorithms

[voronoi-sector-hash](/algorithms/voronoi-sector-hash.md), [personal-rng](/algorithms/personal-rng.md).

[^mem-status]: Last 5.97 status.

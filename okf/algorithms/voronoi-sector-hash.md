---
type: Algorithm
title: Planet-surface Voronoi sector hash
description: Cube-face float32 Voronoi lattice whose cell ids (sector_id) seed building and crashed-ship placement on a planet.
resource: ../../predictor/4_seed_engine/crash_sites.py
tags: [crash-sites, buildings, voronoi, hash, recovered-5.97]
status: draft
generated:
  by: claude-code/claude-opus-5-5
  at: 2026-11-11T00:10:00-07:00
verified:
  - by: claude-code/claude-opus-5-5
    at: 2026-11-11T00:05:00-07:00
sources:
  - id: finding
    resource: ../../recovered/nms-spawn-predictor/okf/findings/sector_transform_voronoi.md
    title: Old finding — FUN_1418215f0 ported bit-exact on two cube faces
  - id: mem-crash
    resource: ~/.claude/projects/-var-home-admin-Documents-nms/memory/project_crash_algorithm.md
    title: Early crash-site algorithm sketch (superseded in detail by the port)
  - id: mem-status
    resource: ~/.claude/projects/-var-home-admin-Documents-nms-spawn-predictor/memory/project_nms_spawn_predictor_status.md
    title: Status notes 2026-07-02/03 (sector transform fixed; seeds derivable)
---

# What it does

A planet-surface position maps to a cube face (dominant axis), is quantized on a `1/65536` lattice, and is searched for the nearest jittered feature point among sublattice candidates, with wrap-around at cube edges. The winning cell's 64-bit id is the **sector_id**. For crashed ships, that sector_id **is** the landmark's `mSeed` (confirmed 14/14 in 5.97) [^mem-status].

# Pieces

- **Jitter hash**: a scalar hash of float bits using `*9` and `*0x1B873593`, applied to `u*113 + v + w*57` and its permutations [^mem-crash].
- **Cell hash**: per-axis float hash through the Stafford constants, then combined with CityHash-style mixing using `kMul = 0x9DDFEA08EB382D69`, finally XOR'd with `VoronoiSectorSeed` [^mem-crash]. See [old-note-constant-errors](/findings/old-note-constant-errors.md) for the correct constant values.
- **Seeds**: `VoronoiPointSeed`, `VoronoiSectorSeed` and `VoronoiPointDivisions` all derive from `planet_seed` (plus planet radius). This was 6/6 bit-exact, so no live capture is needed [^mem-status].
- The jitter must be computed in float32 for bit-exactness. An early double-precision version matched 0/4 live captures [^finding].

# Anchors

| Piece | 5.97 | Current | Same? |
|---|---|---|---|
| Sector transform | `FUN_1418215f0` | `FUN_1419c2cb0` | same |
| Seed draws (point, sector) | `FUN_1414db6d0` | `FUN_14163b270` | same |
| Divisions | `FUN_1414d9490` | `FUN_141638d00` | same |
| Sub-seeds (entry 3) | `FUN_14154f870` | `FUN_1416c5a40` | same |

The basis tables are `FACE_U`/`FACE_V`/`FACE_NORMAL` (5.97 `DAT_144dc1530/1580/15d0`, current `0x145188fa0/ff0/89040`). Details and evidence: [voronoi-path-unchanged-current-binary](/findings/voronoi-path-unchanged-current-binary.md).

# Port (2026-11-11)

`predictor/4_seed_engine/crash_sites.py`: `terrain_sector_record` (scalar f32), `planet_voronoi_seeds`, `voronoi_point_divisions` (spacing 250.0f), `enumerate_building_sector_ids` (pure Python, about 7 s per planet at divisions 412), and `locate_building_sector_by_seed`. Gates: 14/14 live mSeeds, the human anchor, the July locator pins, and the k=0 live seed tuple. All of this ground truth is from 5.97; the current-binary claim rests on the decompile match.

[^finding]: Old OKF finding.
[^mem-crash]: Early sketch; trust the recovered code over it for details.
[^mem-status]: 5.97 status notes.

---
type: RE Finding
title: FUN_1418215f0 is a float32 Voronoi nearest-feature-point search
description: The terrain/building sector transform's real geometry recovered and ported bit-exact against live captures on two cube faces.
resource: 4_seed_engine/crash_sites.py
tags: [track-b, sector-transform, confirmed, hard-gate]
timestamp: 2026-07-03T00:00:00Z
status: CONFIRMED, hard PARITY (6/6) validator gate
---

`terrain_sector_record` (port of `FUN_1418215f0`) previously implemented a
simplified single-cell 3x3 du/dv loop and reproduced 0/4 known live captures
— see the "sector transform bug LOCALIZED" note this finding supersedes.
Re-derived as a faithful float32 transliteration:

- Dominant-axis cube-face select, 1/65536 lattice quantize.
- 6-way sublattice candidate classification with cube-edge wrap-around. The
  three native basis tables `DAT_144dc1530/1580/15d0` turned out to be
  exactly the already-extracted `FACE_U`/`FACE_V`/`FACE_NORMAL` (same
  order) — a native sublattice index IS a `FACE_NORMAL` index.
- Deterministic jitter hashed from **integer-truncated lattice coordinates**
  (the old port hashed float world-scale bases — the root bug), with hash
  coefficients 113/57 in the correct (not swapped) assignment and the u32
  wrap fixed in the jitter-word multiply.
- Every arithmetic step rounded to IEEE-754 binary32 in native instruction
  order (`_f32` helper) — this is not a stylistic choice; grouping matters
  for bit-exactness.

Constants: quantize `1/65536`, classification epsilon `~1e-6`
(`0x358637bd`), initial best distance `160000.0`, jitter scale `0.01f`.

**Native degenerate case worth remembering**: `grid_scale < 1`, or a sample
farther than 160000 units from every candidate, makes the native search
select nothing (uninitialized outputs). The port raises `ValueError` for
both; this is intentional, not a bug to "fix" by returning a default.

# Validation

Bit-exact (sector_id + cube + surface + distance) against 2 clean rich live
captures on 2 cube faces, plus 4 sector_id-only captures that retroactively
match (they were never torn reads). Fuzz-verified over 4000 randomized
trials against an independent numpy transliteration.
`validate_sector_transform_ground_truth`, part of `validate_crash_sites`:
hard **PARITY (6/6)**.

# Related

* [mseed_equals_building_sector_id](mseed_equals_building_sector_id.md) — built directly on this fix, same day.
* [crash_sites module](../modules/crash_sites.md)
* [gdb_capture_sector_transform tool](../tools/gdb_capture_sector_transform.md) — now filters torn multithreaded reads via cube→sector_id hash self-consistency, a hazard discovered while gathering this finding's ground truth.

# Citations

[1] [docs/track_c_terrain_sector_pipeline_next_session.md](../../docs/track_c_terrain_sector_pipeline_next_session.md) "RESOLVED: sector transform FIXED and parity-gated"
[2] `data/crash_sites/fixtures/sector_transform_ground_truth_20260702.json`

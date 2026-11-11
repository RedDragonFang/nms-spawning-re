---
type: Track
title: Track B — Crashed Ships
description: Predict crash-site positions and the crashed ship generated at each site, from a portal address.
tags: [track-b, crash-sites, most-advanced]
timestamp: 2026-07-03T00:00:00Z
status: coordinate + mSeed prediction works offline from planet_seed (Voronoi inputs derived, no live capture); placement-table builder now ported (5/6 exact through the selector row); selector-site chooser CLOSED 2026-07-04 (it's just the override list's own cell-20 entry); override-list position/sector_id derivation now depends on porting terrain acceptance, not only planet_seed+RNG; captured-context terrain height is promoted to 4_seed_engine/terrain_elevation.py and parity-gated against the 60 live samples; FUN_1414d6680 slope/water/height-band gate is ported and validator-gated as a pure predicate; remaining Track B terrain-acceptance work is sentinel-mode FUN_141183140 and surrounding FUN_1414d58a0/FUN_1414da2f0, plus radius/biome-from-seed
---

Goal: `system address -> per-planet crash-site coordinates + crashed-ship
identity`. This is the most advanced track — as of 2026-07-03 the hard RE
problem (does the transform/seed math work at all?) is closed AND the
per-planet Voronoi inputs derive from `planet_seed` directly; what remains
is filtering to the sites that actually spawn a building, plus one small
residual (planet radius from size class).

# Status

**Confirmed end-to-end (2026-07-03):** `mSeed == building sector_id` for a
whole planet, offline, no live game needed once
`VoronoiSectorSeed`/`VoronoiPointDivisions` are known — see
[mseed_equals_building_sector_id](../findings/mseed_equals_building_sector_id.md),
built on [sector_transform_voronoi](../findings/sector_transform_voronoi.md)
(the geometry fix earlier the same day). One of the 14 confirmed sites is
independently anchored to an in-game Analysis Visor readout the user read
off their own screen (25.46, 130.11).

Also done: [planet_seed_anchor](../findings/planet_seed_anchor.md),
[generator_seed_anchor](../findings/generator_seed_anchor.md),
[content_seed_planet_constant](../findings/content_seed_planet_constant.md),
[crashed_ship_scalars](../findings/crashed_ship_scalars.md),
[distresssignal_building_def_index](../findings/distresssignal_building_def_index.md),
grouped-building spatial offsets (`apply_grouped_building_offsets`).

Also done (2026-07-03, later the same day):
[voronoi_seed_derivation](../findings/voronoi_seed_derivation.md) — the
former top item. `VoronoiPointSeed`/`VoronoiSectorSeed`/
`VoronoiPointDivisions` now derive from `planet_seed` (+ radius), 6/6
bit-exact, so mSeed enumeration needs no live capture at all.

# Remaining work, in priority order

1. **Finish the placement filter** — the mechanism is CLOSED (live, 2026-07-03,
   13/13 sites in a fresh system explained: one selector site per planet at
   table index 200 + override-list members; `slot = int(f1*999.0)` into the
   1000-entry `+0x32C8` table, override list at `+0x32D8`, density index =
   biome `+0x34a8`). The corrected table builder is now ported
   (`crash_sites.planet_placement_table`, 2026-07-04): 5/6 planets exact
   through the cell-20 selector row, 4/6 exact on total active-slot count,
   two documented residuals remain (a ptype-1 cell-attribution shuffle past
   cell ~27, a ptype-4/density-index-5 total-count drift).
   **Selector-site chooser CLOSED 2026-07-04**: exported and read
   `FUN_1414db420` in full — it's a fixed-index-order scan of the
   already-known override list (offset arithmetic proves the list it reads,
   reached via a system/planet-index path, is exactly `cGcPlanet+0x32d8`)
   for the first DISTRESSSIGNAL-type entry; since cell 20 is uniquely
   DISTRESSSIGNAL and always array-index 2 in the live-verified override
   order, this always lands on cell 20 — no live-streaming mechanism
   needed, no fresh capture needed. See
   [selector_site_is_override_list_cell20](../findings/selector_site_is_override_list_cell20.md).
   **Override-list position/sector_id derivation now believed NOT fully
   offline-portable.** Exported and read `FUN_1414da2f0` (the actual
   position generator, called from `FUN_1414d96e0`) in full, plus (this
   session) its acceptance test `FUN_1414d58a0` and the height-lookup
   function it calls, `FUN_14115b1a0`. The RNG seed is closed-form from
   `planet_seed` alone (the `+0x3a84` "unknown companion field" from the
   prior handoff turned out to just be `planet_seed >> 32`), and the
   float-write-offset puzzle is resolved. But the sampler's accept/reject
   test depends on `FUN_14115b1a0`, which is a real per-region
   elevation-blend lookup (jenkins-hashes a per-planet region seed, blends
   five-plus separate per-region-type tables) — a substantial, unported
   terrain-heightfield subsystem, not a simple noise function (the
   project's existing `terrain_noise3` port is a much smaller, unrelated 3D
   jitter used only in the sector-id hash chain). Porting this is on the
   order of "port NMS's procedural terrain generator," not "port a
   rejection sampler" — out of scope for a speculative single session.
   **Update 2026-07-04**: a cheap escape hatch (skip the elevation test,
   auto-accept the raw dart-throw candidate, snap to the nearest
   offline-enumerated cell) was tried against all 6 fixture planets' cell-20
   override sector_id, across 480+ variant hypotheses (axis
   permutation/sign/angle-source/draw-index) — it did not converge (best
   result 1/6, indistinguishable from chance). **The terrain-elevation port
   was then explicitly brought into scope by user decision** (overriding
   the earlier "don't attempt" guidance). Traced the call chain one level
   deeper: `FUN_14115b1a0` → `FUN_142982010` (per-layer batch evaluator,
   reduces to a single-point call in this project's usage) →
   `FUN_142b28870` (dispatches to one of 4 distinct noise algorithms per
   layer, selected by a type field) + `FUN_14297c330` (a ridge/terrace
   remap on top). Two of the four noise-algorithm branches and the whole
   upstream parameter-generation tree (`FUN_1418b5110`/`FUN_1418b5b90`,
   confirmed this session to be a real recursive per-field seed-tree walk,
   not a bounded formula) remain unread — further blind reading was judged
   low-value without knowing which branches actually fire for the relevant
   layers, so a live capture tool was written instead
   (`tools/gdb_capture_terrain_elevation.py` /
   [gdb_capture_terrain_elevation](../tools/gdb_capture_terrain_elevation.md)),
   modeled on the existing `gdb_capture_sector_transform` pattern.

   **Update 2026-07-04 (later the same session): capture run, algorithm
   identified, first port built but not yet passing.** 4 live samples
   captured (conveniently on the same planet as the k=3 fixture in
   `placement_table_live_20260703.json`), banked as
   `data/crash_sites/fixtures/terrain_elevation_live_20260704.json`. All 5
   active layers use noise type 3, which resolves to `FUN_14181f840`, a
   full analytic-derivative simplex-noise fBm (the public Inigo-Quilez-style
   "warped fBm erosion" technique) — a real, well-understood algorithm, not
   a mystery function. Its call site's argument wiring couldn't be trusted
   from Ghidra's pseudocode alone (16 arguments passed, only 10 declared
   params) so it was resolved via `objdump -d` against the real `NMS.exe`
   on disk — a new technique for this project, now recorded in `AGENTS.md`
   rule 7, that resolves the exact class of problem that blocked the
   dart-throw sampler's `sin`/`cos` calls earlier this same session. Built
   a full Python port (fBm + coordinate transform + outer layer-blend) and
   tested against the 4 real captures — **it does not yet reproduce the
   real heights** (off by 80-220). Leading suspects: an unported
   ridge-reshape sub-hash (stubbed as disabled, but actually active for 3
   of the 5 layers) and possibly-inverted sign/blend semantics in the outer
   max-chain. See
   [Open question: sector placement-table filter](../open_questions/sector_placement_table_filter.md)
   for the full trace, exact suspects, and recommended next debugging step.
   **Update 2026-07-04 (Codex continuation): WIP improved but still not
   passing.** `docs/track_b_terrain_elevation_port_wip.py` now fixes three
   concrete transcription/semantics bugs found via objdump/decompile
   cross-checks: gradient X/Y component order in `FUN_14181f840`, the hidden
   `roundf()` argument (`layer+0x30`, not `layer+0x0c`, with C-style
   rounding), and C signed remainder semantics for the 13/17 coordinate
   offsets. The 60-sample fixture improved from mean diff about `-101.63` to
   about `-74.65`, and `--debug-layers` now prints per-layer raw/remap values,
   but the port remains unvalidated and still underpredicts. Do not promote it
   to `4_seed_engine/`; continue objective 1 before slope/water or sentinel
   acceptance work.
   **Update 2026-07-04 (Codex continuation): objective 1 promoted and parity-gated.**
   Continued line-by-line objdump verification found and fixed the remaining
   issues: the `FUN_14181f840` tail consumes the six extra stack args for final
   remapping/bias curves; `FUN_14297c330` needs the `FUN_142b287c0`
   ridge/terrace sub-noise; and the decisive residual was a split-radius detail
   in `FUN_14297c330` (main remap uses `sqrt(max(0.5, layer+0x60))`, ridge
   jitter uses `sqrt(layer+0x60)`). The cleaned port now lives in
   `4_seed_engine/terrain_elevation.py`, with the WIP preserved as a reference,
   and matches `terrain_elevation_live_20260704.json` across all 60 live samples
   with mean diff `-0.00027`, MAE `0.00114`, max abs `0.00643`. Resume with the
   slope/water gate and sentinel-mode acceptance.
   **Update 2026-07-04 (Codex continuation): `FUN_1414d6680` pure gate ported.**
   Added `crash_sites.terrain_acceptance_gate_1414d6680` and
   `validate_crash_sites.validate_terrain_acceptance_gate`. Objdump and
   `.rdata` pin the callee ABI and constants (`water+5`, `water-35`,
   `water-60` thresholds). This closes the pure slope/water/height-band
   predicate, but not the full wrapper: sentinel-mode `FUN_141183140`,
   `FUN_14115c4d0` slope production, and the surrounding
   `FUN_1414d58a0`/`FUN_1414da2f0` candidate loop still need to be connected
   and validated against override-sector fixtures.
2. **Derive planet radius (+0x32F0) from the address chain** — the small
   residual from [voronoi_seed_derivation](../findings/voronoi_seed_derivation.md):
   radius comes from the planet size class (`+0x3aa0` -> LOD table
   `FUN_14153b950`, `r = 1024*(2^k - max(1, 2^k - n))`) and takes only a
   handful of discrete values; until derived, radius still comes from
   capture or the known size classes.
3. Connect [Track A](track_a_ship_appearance.md) visible-module parity to
   each site's ship seed (candidate-level bridge already exists,
   `ship_appearance.descriptor_selection`; gated on Track A item 1).
4. Build more fixtures from observed ambient crash sites (build number,
   system address, planet, coordinates, ship, class, inventory, predicted
   seeds).

# Related

* [crash_sites module](../modules/crash_sites.md), [region_attribute_chain module](../modules/region_attribute_chain.md), [game_globals module](../modules/game_globals.md)
* [validate_crash_sites](../validators/validate_crash_sites.md)
* [gdb_capture_sector_transform tool](../tools/gdb_capture_sector_transform.md)

# Citations

[1] [docs/finish_plan.md](../../docs/finish_plan.md) "Track B: Crashed Ships"
[2] [docs/crash_site_generation.md](../../docs/crash_site_generation.md)
[3] [docs/track_c_terrain_sector_pipeline_next_session.md](../../docs/track_c_terrain_sector_pipeline_next_session.md)

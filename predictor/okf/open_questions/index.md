# Open Question

The real remaining work, ranked by priority as of 2026-07-03. Read the
linked finding/track for full context before starting — several of these
have already-exhausted dead ends recorded so they aren't re-tried.

* [sector_placement_table_filter](sector_placement_table_filter.md) — (Track B, top priority) MECHANISM CLOSED 2026-07-03 by live capture (slot = int(f1*999.0) into the 1000-entry +0x32C8 table + the +0x32D8 override list; 13/13 live sites in a fresh system explained). The table builder, selector-site chooser, override row→cell mapping, ship-identity seed, captured-context terrain-height lookup, and pure `FUN_1414d6680` acceptance gate are now ported/gated. Remaining: finish sentinel-mode `FUN_141183140`, surrounding `FUN_1414d58a0`/`FUN_1414da2f0`, and derive override-list positions/sector_ids offline.
* [ship_appearance_seed_pairing](ship_appearance_seed_pairing.md) — (Track A) the one live capture gating Track A's minimum milestone.
* [first_wave_reload_evidence](first_wave_reload_evidence.md) — (Track C) decide whether arrival order is pure-prediction or context-sensitive.
* [voxel_generator_seed_source](voxel_generator_seed_source.md) — (Track B, low priority) largely-exhausted hunt for the terrain-streaming salt source; not needed for the building-placement path.

Answered questions (kept for the record, do not re-open without new evidence):

* [voronoi_sector_seed_derivation](voronoi_sector_seed_derivation.md) — ANSWERED 2026-07-03; see [voronoi_seed_derivation](../findings/voronoi_seed_derivation.md). A small residual (planet radius from size class) is tracked on [Track B](../tracks/track_b_crashed_ships.md).

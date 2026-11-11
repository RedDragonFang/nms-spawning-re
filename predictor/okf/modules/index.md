# Engine Module

Map of `4_seed_engine/*.py` — the deterministic Python ports that make up
the actual predictor. Each concept states what it ports, from which native
functions, and its confidence level (see each module's `status`).

* [prng](prng.md) — the recovered PRNG classes (`cTkPersonalRNG`, `FMix64StaffordMix02`). Foundational; everything else calls into this.
* [portal](portal.md) — portal-glyph <-> GalacticAddress conversion.
* [galaxy](galaxy.md) — address -> system seed -> planet seeds (the cascade root).
* [ships](ships.md) — civilian ship pool, class/model selection.
* [predictor](predictor.md) — public, confidence-labelled interface over the validated galaxy generators.
* [crash_sites](crash_sites.md) — crash-site seed formulas, sector transform, placement predicates.
* [terrain_elevation](terrain_elevation.md) — captured-context terrain-height lookup for Track B crash-site acceptance.
* [region_attribute_chain](region_attribute_chain.md) — the region/biome attribute-draw RNG chain (solved, mostly moot for `mSeed`).
* [game_globals](game_globals.md) — versioned runtime-global data (e.g. `GcAISpaceshipGlobals`).
* [ship_appearance](ship_appearance.md) — confidence-labelled ship appearance/descriptor-selection helpers.
* [descriptors](descriptors.md) — parser for baked `TkModelDescriptorList` procedural ship descriptor trees.
* [scene_descriptors](scene_descriptors.md) — scene-node descriptor candidate miner for visible ship modules.
* [ship_scene_catalog](ship_scene_catalog.md) — builds the visible ship scene-module descriptor catalog.
* [first_wave](first_wave.md) — first-wave/ambient-traffic prediction boundary.

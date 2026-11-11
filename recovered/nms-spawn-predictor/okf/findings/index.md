# RE Finding

Confirmed, validator-gated reverse-engineering facts. Each was live-verified
against the running game (not read from decompile alone) — see each
finding's `status` field and Citations. Treat these as ground truth; if new
evidence contradicts one, update it here and say what overturned it, rather
than leaving stale claims for the next session to trip over (this bundle
exists partly *because* several of these entries had to correct an earlier
wrong "CLOSED" verdict).

* [planet_seed_anchor](planet_seed_anchor.md) — `cGcPlanet+0x31a0` is bit-exact `galaxy.planet_seed()`.
* [generator_seed_anchor](generator_seed_anchor.md) — `cGcPlanet+0x3a80` (region-grid generator seed) is bit-exact `planet_seed`.
* [content_seed_planet_constant](content_seed_planet_constant.md) — `cGcBuildingSpawnData+0x68` is a per-planet constant, not a per-building appearance seed.
* [crashed_ship_scalars](crashed_ship_scalars.md) — the six `GcAISpaceshipGlobals::CrashedShip*` economy scalars, named and pinned.
* [reseed_cipher_moot_for_mseed](reseed_cipher_moot_for_mseed.md) — the region attribute-draw RNG chain is solved but irrelevant to crash-site `mSeed`.
* [sector_transform_voronoi](sector_transform_voronoi.md) — `FUN_1418215f0`'s real geometry is a float32 Voronoi search; the port now matches it bit-exactly.
* [mseed_equals_building_sector_id](mseed_equals_building_sector_id.md) — a crashed ship's `mSeed` IS the building-placement sector_id; confirmed 14/14 with one visor-anchored coordinate.
* [voronoi_seed_derivation](voronoi_seed_derivation.md) — `VoronoiPointSeed`/`VoronoiSectorSeed`/`VoronoiPointDivisions` derive from `planet_seed` (+ radius); 6/6 bit-exact, no live capture needed.
* [distresssignal_building_def_index](distresssignal_building_def_index.md) — `DISTRESSSIGNAL` is runtime building-definition cell 20.
* [civilian_ship_pool](civilian_ship_pool.md) — system civilian ship-pool generation is fully ported and validated.
* [crashed_ship_identity_seed](crashed_ship_identity_seed.md) — a crash landmark's ship-model seed is the raw mSeed; `select_civilian_model` was seeding its RNG wrong (plain lo/hi split instead of the scrambled init), now fixed and reproduces the FIGHTER gold anchor bit-exactly.
* [selector_site_is_override_list_cell20](selector_site_is_override_list_cell20.md) — the planet's single persisted "selector" crash site is just the override list's own cell-20 entry, found by a fixed-order first-match scan; not a separate live-streaming mechanism.
* [terrain_elevation_height_port](terrain_elevation_height_port.md) — `FUN_14115b1a0` captured-context terrain elevation is ported and gated against 60 live samples.
* [terrain_acceptance_gate](terrain_acceptance_gate.md) — `FUN_1414d6680` slope/water/height-band acceptance predicate is ported with objdump-pinned ABI/constants and validator-gated edge cases.

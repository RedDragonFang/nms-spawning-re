# Open questions

## Now (current binary)

* **Offline `GcBuildingDefinitionData[63]`**: needed for `planet_placement_table`, and through it the crash-site and portal predict tools. Either fix the Precache body extraction of `PLANETBUILDINGTABLE.MBIN` (the current window spills into LUSH biome data) or re-capture the rows live with `tools/dump_runtime_building_defs.py` ([voronoi-path-unchanged-current-binary](/findings/voronoi-path-unchanged-current-binary.md)).
* Rebuild `tools/predict_planet_crash_sites.py` and `tools/predict_planet_portal.py` once the rows exist (behaviour in [crashed-ships](/tracks/crashed-ships.md)).
* Confirm what the flag byte `0x1452f0a2c` is (it selects the radius table and gates the moon branch).
* Get a save with discoveries made after the 2026-11-08 update to test galaxy generation, including the planet generator (93% skeleton match) ([update-changed-generation-data](/findings/update-changed-generation-data.md)).
* **Ship texture options:** the chooser is ported ([ship-texture-option-choice-26540391](/findings/ship-texture-option-choice-26540391.md)); the offline chain (`ship_colours.py`) runs end to end, but the model resource's material order is a hypothesis. Settle it with a capture that includes the main heap (chunk mappings over 1 GiB) and read `*(0x146efe870)` → the ship model resource → its material list.
* **Pool RNG seed:** settled: the system RNG is `reseed_scrambled(packed UA)` (live-verified via solar+0x2490). `ships.py` still uses a plain reseed of `galaxy.system_seed` and must be fixed; the remaining unknown is the per-system draw count before the pool (planets and helpers) ([sentinel-interceptors-26540391](/findings/sentinel-interceptors-26540391.md)).
* **Interceptors:** check in game the colour predictions for owned Sentinel ships #0 and #4 (this maps overlays 1–3 to colour schemes), and whether all crashed Interceptors in a system share the preloaded `CRASHSITE_SENTINEL` appearance.
* Resolve the cell-31 vs `WaterAbandoned`/`WaterDistressSignal` enum discrepancy.
* Check whether a current libMBIN release matches this build ([game-data-mbin](/tracks/game-data-mbin.md)); record the game version number in [target-binary](/project/target-binary.md).

## Carried over from 5.97

* Planet attributes (`planet_type`, `relic_gate`, water) from planet seed: the keystone for fully offline crash sites ([crashed-ships](/tracks/crashed-ships.md)).
* Override-list positions offline; sentinel-mode placement.
* Which interaction seed is the appearance seed ([ship-appearance](/tracks/ship-appearance.md)).
* Exact per-planet draw order in the system generator; the save `VP` value ([galaxy-and-planets](/tracks/galaxy-and-planets.md)).

## Next live session (batch these)

* Capture current-game crashed-ship mSeeds plus planet radius and divisions (`cGcPlanet+0x33d0..0x33e0`) on a planet and a moon. This re-grounds 14/14 and the radius table on the current build.
* Dump `GcBuildingDefinitionData[63]` live (`tools/dump_runtime_building_defs.py`; pointer chain offsets need re-locating first).
* Slot-roll confirmation flight, and a visit to a predicted portal (needs the predict tools rebuilt first).
* Planet-attribute write watchpoint (`cGcPlanet+0x3238` in 5.97; likely `+0x3318` now given the +0xE0 shift, unverified).
* Capture a rendered ship's selection for appearance-seed pairing (current fighter tree).

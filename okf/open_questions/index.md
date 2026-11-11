# Open questions

## Now (current binary)

* Re-port the July 2–3 Voronoi block into `predictor/4_seed_engine/crash_sites.py`: float32 sector transform (5.97 `FUN_1418215f0`; pseudocode recovered complete), `planet_voronoi_seeds`, `voronoi_point_divisions`, `enumerate_building_sector_ids`, `building_sector_record_for_cell`, `building_placement_sector_record`, `_floor_to_grid`, `_terrain_face_for_position`; then re-apply the `locate_building_sector_by_seed` hunk and the f32 `×999.0` slot-roll fix.
* Get a save with discoveries made after the 2026-11-08 update to test whether galaxy generation changed ([update-changed-generation-data](/findings/update-changed-generation-data.md)).
* Update `validate_building_table` / `validate_ship_appearance` expectations for the current game data, keeping the 5.97 values as history.

* Finish Ghidra analysis of the [target binary](/project/target-binary.md), then re-locate the core functions ([relocate-5-97-functions](/playbooks/relocate-5-97-functions.md)): personal RNG, solar-system generator, Voronoi sector transform, building placement and slot roll.
* Record the current game version number in [target-binary](/project/target-binary.md).
* Repair the recovered `crash_sites.py` (missing tail, then re-apply the f32 `×999.0` slot-roll fix) and rewrite `portal.py` ([recovery-2026-11-10](/project/recovery-2026-11-10.md)).
* Check whether a current libMBIN release matches this build ([game-data-mbin](/tracks/game-data-mbin.md)).

## Carried over from 5.97

* Planet attributes (`planet_type`, `relic_gate`, water) from planet seed: the keystone for fully offline crash sites ([crashed-ships](/tracks/crashed-ships.md)).
* Override-list positions offline; sentinel-mode placement.
* Which interaction seed is the appearance seed ([ship-appearance](/tracks/ship-appearance.md)).
* Exact per-planet draw order in the system generator; the save `VP` value ([galaxy-and-planets](/tracks/galaxy-and-planets.md)).

## Next live session (batch these)

* Planet-attribute write watchpoint (`cGcPlanet+0x3238` equivalent).
* Slot-roll confirmation flight and a visit to a predicted portal.
* Capture a rendered ship's selection for appearance-seed pairing.

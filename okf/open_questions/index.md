# Open questions

## Now (current binary)

* (Done 2026-11-11: building definitions read offline and crash-site prediction rebuilt; first in-game hit 2026-11-12.)
* Flag byte `0x1452f0a2c`: the massive radius table (128/96/64/16) is in use in this build (body positions match live); the byte itself not re-read.
* Get a save with discoveries made after the 2026-11-08 update to test galaxy generation, including the planet generator (93% skeleton match) ([update-changed-generation-data](/findings/update-changed-generation-data.md)).
* **Ship texture options:** the chooser is ported ([ship-texture-option-choice-26540391](/findings/ship-texture-option-choice-26540391.md)); the offline chain (`ship_colours.py`) runs end to end, but the model resource's material order is a hypothesis. Settle it with a capture that includes the main heap (chunk mappings over 1 GiB) and read `*(0x146efe870)` → the ship model resource → its material list.
* **Pool RNG seed:** closed ([system-rng-attractor-ledger-26540391](/findings/system-rng-attractor-ledger-26540391.md)). `predictor/tools/search_systems.py` searches regions by pool/Exotic parts. The web app now runs on `system_rng` via `4_seed_engine/system_report.py` (2026-11-13); `predictor.py` and the old `ships.py` pool path are kept only for legacy validators.
* **Crashed ship type/class:** matches 3/3 types and 2/2 classes ([ship-inventory-class-roll-26540391](/findings/ship-inventory-class-roll-26540391.md), fixture `crashed_ship_observations.json`). More sightings with class would firm up the class rule.
* **Planet water / Sentinel / scrap flags:** biome and subtype are done ([planet-biomes-26540391](/findings/planet-biomes-26540391.md)); water level (0/120) is a per-planet roll still to port (lead: `WaterActiveFrequency`).
* **Which systems exist in a region:** closed ([galaxy-region-system-count-26540391](/findings/galaxy-region-system-count-26540391.md)). Purple systems (1000..1064) need the unlock flags; not modelled.
* **Interceptors:** check in game the colour predictions for owned Sentinel ships #0 and #4 (this maps overlays 1–3 to colour schemes), and whether all crashed Interceptors in a system share the preloaded `CRASHSITE_SENTINEL` appearance.
* Resolve the cell-31 vs `WaterAbandoned`/`WaterDistressSignal` enum discrepancy.
* Check whether a current libMBIN release matches this build ([game-data-mbin](/tracks/game-data-mbin.md)); record the game version number in [target-binary](/project/target-binary.md).

## Carried over from 5.97

* Planet attributes: biome (`planet_type`) and subtype (`relic_gate`) done; water level still open.
* Override-list positions offline; sentinel-mode placement.
* Which interaction seed is the appearance seed ([ship-appearance](/tracks/ship-appearance.md)).
* Exact per-planet draw order in the system generator; the save `VP` value ([galaxy-and-planets](/tracks/galaxy-and-planets.md)).

## Next live session (batch these)

* Capture current-game crashed-ship mSeeds plus planet radius and divisions (`cGcPlanet+0x33d0..0x33e0`) on a planet and a moon. This re-grounds 14/14 and the radius table on the current build.
* Dump `GcBuildingDefinitionData[63]` live (`tools/dump_runtime_building_defs.py`; pointer chain offsets need re-locating first).
* Slot-roll confirmation flight, and a visit to a predicted portal (needs the predict tools rebuilt first).
* Planet-attribute write watchpoint (`cGcPlanet+0x3238` in 5.97; likely `+0x3318` now given the +0xE0 shift, unverified).
* Capture a rendered ship's selection for appearance-seed pairing (current fighter tree).

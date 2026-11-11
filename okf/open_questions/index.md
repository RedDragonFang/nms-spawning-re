# Open questions

## Now (current binary)

* **Divisions 66 on k=2/4/5** of fixture system `0x2700fc164930`: their live mSeeds enumerate only at divisions 66 (radius 15360 at spacing 250). Find what sets radius or Spacing for planet types 3 and 6 (size class `+0x3b80` → `FUN_1416a2bd0`, log2 in `FUN_1402c5d80`), or whether Spacing is overwritten after `Generate` ([voronoi-path-unchanged-current-binary](/findings/voronoi-path-unchanged-current-binary.md)).
* Port planet radius from the size class, so address-only enumeration doesn't need a radius search.
* Rebuild `tools/predict_planet_crash_sites.py` and `tools/predict_planet_portal.py` on top of the restored engine (behaviour in [crashed-ships](/tracks/crashed-ships.md)).
* Compare the key-attribute function (5.97 `FUN_141216950`, current `FUN_1413546f0`) with its 5.97 decompile.
* Get a save with discoveries made after the 2026-11-08 update to test whether galaxy generation changed ([update-changed-generation-data](/findings/update-changed-generation-data.md)).
* Resolve the cell-31 vs `WaterAbandoned`/`WaterDistressSignal` enum discrepancy.
* Check whether a current libMBIN release matches this build ([game-data-mbin](/tracks/game-data-mbin.md)); record the game version number in [target-binary](/project/target-binary.md).

## Carried over from 5.97

* Planet attributes (`planet_type`, `relic_gate`, water) from planet seed: the keystone for fully offline crash sites ([crashed-ships](/tracks/crashed-ships.md)).
* Override-list positions offline; sentinel-mode placement.
* Which interaction seed is the appearance seed ([ship-appearance](/tracks/ship-appearance.md)).
* Exact per-planet draw order in the system generator; the save `VP` value ([galaxy-and-planets](/tracks/galaxy-and-planets.md)).

## Next live session (batch these)

* Capture current-game crashed-ship mSeeds plus planet radius and divisions (`cGcPlanet+0x33d0..0x33e0`) on one planet each of types 0/1, 3 and 6. This re-grounds 14/14 on the current build and settles the divisions-66 question.
* Slot-roll confirmation flight, and a visit to a predicted portal (needs the predict tools rebuilt first).
* Planet-attribute write watchpoint (`cGcPlanet+0x3238` in 5.97; likely `+0x3318` now given the +0xE0 shift, unverified).
* Capture a rendered ship's selection for appearance-seed pairing (current fighter tree).

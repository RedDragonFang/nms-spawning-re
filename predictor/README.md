# NMS Spawn Predictor

A local, read-only predictor for No Man's Sky (Steam build 26540391). From a
portal address alone it predicts what the game generates in a star system:
whether the system exists, its race and economy, its planets and biomes, the
ships in its pool, and the crashed ships on each planet.

## Quick start

From the repository root:

```bash
uv venv -p python3.14 .venv && uv pip install -p .venv/bin/python -r predictor/requirements.txt lz4
.venv/bin/python predictor/1_extraction/extract_ship_descriptors.py   # once, needs the game installed
predictor/run_local.sh
```

Open <http://127.0.0.1:5000>. See the [Local Usage Guide](docs/local_usage.md)
for inputs, the API and what each prediction rests on.

The game must be installed for the first run: game tables (biomes, inventory
classes, building definitions) are read from its paks and cached under the
ignored `data/game_files/`. Set `NMS_GAME_DIR` if it isn't in the default Steam
library.

## What is predicted, and how well

| Prediction | Status |
|---|---|
| System exists (index 1..region count) | Port of the galaxy-map generator; matches the game's own code on 200/200 regions |
| Race, economy, wealth, conflict, star | Ported; matches the save on 196/196 systems |
| Planets: seeds, sizes, biomes, start planet | Live-verified: planet seeds 5/5, biomes 16/16 |
| Ship pool: 21 seeds and types | Live-verified on 2 systems, 42/42 |
| Exotic ship parts | Part walk live-verified on 3 ships; Exotic always S class |
| Sentinel crash-site ship seed | Live-verified |
| Crashed-ship sites per planet (positions) | Slot roll on every Voronoi site; a pre-predicted site held a crashed ship in game |
| Crashed ship type and class | Draft: 3/3 types and 2/2 classes seen in game |

Not predicted: station arrival order (not deterministic), pool ships' classes,
ship colours, terrain and water acceptance of crash sites, and each planet's one
override crash site. The full research record is in `../okf/`.

The tool never modifies No Man's Sky or its save files.

## Command line

`tools/search_systems.py` runs the same search as the web app over larger
areas, for example:

```bash
.venv/bin/python predictor/tools/search_systems.py --region -1744 -4 356 --radius 2 --race 2 --biome Lush --exotic-part _WINGS_C
```

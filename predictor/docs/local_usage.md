# Local Usage Guide

The web app runs on your machine and works from the address alone. It doesn't
need the game running, doesn't read your save, and never writes to game files.

## Setup

Python 3.14 (for `compression.zstd` in the pak reader), Flask and numpy.
From the repository root:

```bash
uv venv -p python3.14 .venv
uv pip install -p .venv/bin/python -r predictor/requirements.txt lz4
.venv/bin/python predictor/1_extraction/extract_ship_descriptors.py
predictor/run_local.sh            # or: .venv/bin/python predictor/6_ui/backend/app.py
```

`run_local.sh` uses `predictor/.venv`, then the repository's `.venv`, then
`$PYTHON`, then `python3`. Set `NMS_PREDICTOR_PORT` or `NMS_PREDICTOR_HOST` to
change where it listens (default `127.0.0.1:5000`).

Game data: the ship descriptor trees come from the extraction step above
(`data/ship_descriptors/raw/`). Everything else (biome tables, inventory
classes) is read from the installed game's paks on first use and cached in
`data/game_files/`. Both folders are git-ignored. Set `NMS_GAME_DIR` if the
game isn't at `~/.local/share/Steam/steamapps/common/No Man's Sky`.

## System tab

Type or tap an address. Three forms are accepted:

| Form | Example | Notes |
|---|---|---|
| Portal glyphs | `00A3FC164930` | 12 hex digits: planet, system (3), Y (2), Z (3), X (3). The planet digit is ignored. |
| Signal-booster coordinates | `012F:007B:0963:00A3` | X:Y:Z:system as shown in game (X and Z offset by 0x7FF, Y by 0x7F) |
| Packed game address | `0xa300fc164930` | Must start with `0x`. The system index is in bits 40–51. |

A bare 12-digit string is always read as glyphs. (The old app read
`0x10A3FC164930`-style strings as packed addresses, which gave the wrong
system.)

The result shows:

- **Existence.** The galaxy-map generator gives each region a number of
  systems; only indices 1..count exist. A red badge means the game would
  reject the portal address. Indices 1–120 are guide stars, 121 the black hole
  and 122 the Atlas interface.
- **System facts:** race, wealth and economy, conflict, star colour, and the
  abandoned, uninhabited and pirate flags.
- **Planets:** number, biome, size class, radius, seed, and which is the start
  planet. The number is the planet digit used in portal addresses.
- **Ship pool:** the 21 ships the system generates, with type and seed, and the
  part list for Exotic, living and solar ships. Every pool has one Exotic.
  Station arrival order isn't deterministic, so the order of the list isn't the
  order ships land.
- **Sentinel crash site:** seed of the system's crashed Interceptor, used only
  on planets with corrupted Sentinels.

### Crashed ships

**Crashed ships** on a planet row rolls every Voronoi site on that planet
(about 440,000; 4–5 s) and lists the ones that become a crashed ship
(`DistressSignal`), with latitude, longitude, ship type and class. You can
filter by type and class, and enter your in-game latitude and longitude to sort
by distance.

What to expect in game:

- The listed positions are the game's own site positions. A site picked in
  advance held a crashed ship at the predicted coordinates (B-class Shuttle,
  2026-11-12).
- Type and class are drafts: they match 3/3 types and 2/2 classes seen so far.
- Terrain and water checks aren't modelled, so some sites will be under water or
  empty.
- Each planet also has one override crash site that isn't listed.

## Search tab

Searches the systems of a region, or of the 3×3×3 block around it (radius 1),
for the given system index range. Only systems that exist are searched.
Filters: race, wealth, planet biomes (all must be present), and Exotic part
substrings (all must match, for example `_WINGS_C`). Results stop at 300.
Click a result to open it in the System tab. For wider searches use
`tools/search_systems.py`.

## API

All endpoints take and return JSON.

```bash
curl -s localhost:5000/api/health
curl -s -X POST localhost:5000/api/system -H 'Content-Type: application/json' \
  -d '{"address": "00A3FC164930", "galaxy": 0}'
curl -s -X POST localhost:5000/api/system -H 'Content-Type: application/json' \
  -d '{"x": -1744, "y": -4, "z": 356, "system": 163}'
curl -s -X POST localhost:5000/api/crash-sites -H 'Content-Type: application/json' \
  -d '{"address": "00A3FC164930", "planet": 1}'
curl -s -X POST localhost:5000/api/search -H 'Content-Type: application/json' \
  -d '{"x": -1744, "y": -4, "z": 356, "radius": 1, "systems": [1, 120], "race": 1, "biomes": ["Lush"], "exotic_parts": ["_WINGS_C"]}'
```

Errors come back as `{"error": "..."}` with status 400. The 5.97-era endpoints
(`/predict/*`, `/api/ships/*`, `/api/crash-sites/predict`, `/api/traffic/first-wave`)
were removed: they ran stale 5.97 code.

## After a game update

The engine is pinned to build 26540391. If the game updates, the binary and the
generation data may change; see `okf/project/target-binary.md` and re-run the
validators in `5_validation/` before trusting results.

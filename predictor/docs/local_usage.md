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

## Address bar

Type an address at the top, or open the keypad. Three forms are accepted:

| Form | Example | Notes |
|---|---|---|
| Portal glyphs | `00A3FC164930` | 12 hex digits: planet, system (3), Y (2), Z (3), X (3). A non-zero planet digit opens that planet. |
| Signal-booster coordinates | `012F:007B:0963:00A3` | X:Y:Z:system as shown in game (X and Z offset by 0x7FF, Y by 0x7F) |
| Packed game address | `0xa300fc164930` | Must start with `0x`. The system index is in bits 40–51. |

A bare 12-digit string is always read as glyphs. The galaxy is chosen in the
list next to it (1 = Euclid). The last eight addresses are remembered in the
browser, and the page address (`#/system/…`, `#/planet/…`) can be bookmarked.

## System tab

- **Existence.** The galaxy-map generator gives each region a number of
  systems; only indices 1..count exist. A red badge means the game would
  reject the portal address. Indices 1–120 are guide stars, 121 the black hole
  and 122 the Atlas interface. Purple systems are 1001–1065 (glyphs 3E9–429);
  they open, but their rules aren't ported and the result is unverified.
- **System facts:** race, wealth and economy, conflict, star colour, and the
  abandoned, uninhabited and pirate flags. The arrows step to the previous and
  next system of the region.
- **Layout:** a top-down sketch with each body at its real angle around the
  star (spacing is compressed). Click a body to open it.
- **Planets and moons:** biome, size class, radius and the portal glyphs with
  that planet's digit. "Count crashed ships on every planet" rolls every
  planet and shows the totals by class and type.
- **Ship pool:** the 21 ship designs the system generates, grouped by type,
  with seed and parts. Every pool has one Exotic (Royal or, rarely, Squid).
  Which ship arrives when isn't deterministic, and each arrival rolls its own
  class.
- **Sentinel crash site:** seed of the system's crashed Interceptor.

## Planet tab

Opening a planet rolls every building site on it (0.4 to 1.8 million sites,
well under a second) and plots the ones that become a crashed ship
(`DistressSignal`) on a latitude/longitude map, coloured by ship type.

- Scroll to zoom, drag to pan, click a ship for its coordinates.
- Filter by type. Enter your in-game latitude and longitude to mark
  your position and sort by distance; the selected ship then shows how far the
  coordinates have to move.
- "Other buildings" plots the rolled sites of any other building class
  (monoliths, factories, crashed freighters, settlements, …), up to eight at once.
- "Download CSV" saves the filtered list.

What to expect in game:

- The listed positions are the game's own site positions. A site picked in
  advance held a crashed ship at the predicted coordinates (B-class Shuttle,
  2026-11-12).
- Ship type is a draft rule (3 of 3 sightings).
- The crashed ship is one of the system's 21 pool ships, so the map shows which
  pool ship (#1–21), its seed and its parts. The rule gives every crashed ship
  of a type in a system the same design (2 of 2 checked in game; two crashed
  Fighters in one system that look different would disprove it). "Find crashed ships on every planet" on the System tab lists
  where each pool ship lies crashed, including the Exotic.
- Class isn't predicted. The app shows the system's odds (game inventory table
  by wealth); Exotics are always S. See
  `okf/findings/ship-inventory-class-roll-26540391.md`.
- Terrain and water checks aren't modelled, so some sites will be under water or
  empty.
- Each planet also has one override crash site that isn't listed.

## Region tab

Loads every system that exists in a region (the X/Y/Z part of the address), or
in the 3×3×3 block around it, and filters the list in the browser: race,
wealth, economy, conflict, star colour, pirate/abandoned/uninhabited, planet
biomes (all selected must be present), Exotic body style and Exotic part
substrings (comma separated, all must match, for example `WINGS_C, COCKPIT_A`).
Click a row to open the system. Loaded regions are cached under
`data/cache/regions/`, so repeat searches are instant; the folder is safe to delete.

For scripted searches use `tools/search_systems.py`.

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
curl -s -X POST localhost:5000/api/buildings -H 'Content-Type: application/json' \
  -d '{"address": "00A3FC164930", "planet": 1, "classes": ["Monolith", "Factory"]}'
curl -s -X POST localhost:5000/api/system-crashes -H 'Content-Type: application/json' \
  -d '{"address": "00A3FC164930"}'
curl -s -X POST localhost:5000/api/region -H 'Content-Type: application/json' \
  -d '{"x": -1744, "y": -4, "z": 356, "galaxy": 0}'
curl -s -X POST localhost:5000/api/search -H 'Content-Type: application/json' \
  -d '{"x": -1744, "y": -4, "z": 356, "radius": 1, "systems": [1, 120], "race": 1, "biomes": ["Lush"], "exotic_parts": ["_WINGS_C"]}'
```

Errors come back as `{"error": "..."}` with status 400.

## After a game update

The engine is pinned to build 26540391. If the game updates, the binary and the
generation data may change; see `okf/project/target-binary.md` and re-run the
validators in `5_validation/` before trusting results.

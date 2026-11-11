# Local Usage Guide

## What the tool does

The local browser interface accepts:

- twelve hexadecimal portal glyphs; or
- voxel X/Y/Z, Solar System Index, and galaxy.

It displays:

- normalized address and system seed;
- economy, conflict, race, star type, anomaly, and system flags;
- ordered planets and moons with exact procedural seeds;
- the predicted civilian ship pool, including each ship seed, class, model ID,
  and procedural scene resource.

The interface is read-only. It does not inject code, edit saves, contact a
server, or need No Man's Sky to be running.

## Requirements

- Python 3.10 or newer;
- Flask 3.x;
- a modern browser.

Normal use does **not** require Ghidra, Java, .NET, Steam, Proton, Node, the
game installation, or any files under `data/ghidra_exports`.

## Install and start

From the project root:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
./run_local.sh
```

If your shell does not use the virtual environment automatically:

```bash
PYTHON=.venv/bin/python ./run_local.sh
```

Then open:

<http://127.0.0.1:5000>

Stop the server with `Ctrl+C`.

### Run without the helper

```bash
.venv/bin/python 6_ui/backend/app.py
```

Optional environment variables:

```bash
NMS_PREDICTOR_HOST=127.0.0.1
NMS_PREDICTOR_PORT=5000
```

Keep the default host for a private machine-local service. To use the companion
from another device on your trusted LAN, set the host to `0.0.0.0`, allow the
chosen port through the firewall, and browse to the computer's LAN address.
There is no authentication, so do not expose it directly to the internet.

## Using the browser interface

### Portal glyphs

1. Select **Portal glyphs**.
2. Enter the twelve hexadecimal glyph digits in their displayed order.
3. Select the galaxy. Euclid is index 0.
4. Leave **Include civilian ship roster** enabled if you want ship results.
5. Select **Predict**.

The glyph representation used by this research tool is hexadecimal `0–F`.

### Coordinates

Select **Coordinates** and enter:

- Voxel X;
- Voxel Y;
- Voxel Z;
- Solar System Index;
- galaxy.

Coordinates are signed where appropriate. Planet index is not required for a
whole-system prediction.

### Reading ship results

The pool contains generated entries, not twenty-one visually identified hulls.
Several entries share an archetype and scene resource but use different seeds.

The displayed class names are the game's ship archetypes:

- Dropship/Hauler;
- Fighter;
- Scientific/Explorer;
- Shuttle;
- Royal/Exotic;
- Alien/Living;
- Sail/Solar;
- Robot/Sentinel.

The browser does not yet expose those seeds as cockpit, nose, wing, engine,
decal, or color choices. The research code has recovered descriptor selection
and visible-module catalogs, but seed -> visible-module parity and colors still
need live validation before they should be shown as predictions. The current UI
can therefore be checked only at the broad archetype/model-resource level. Raw
seeds are diagnostic data, not a human-verifiable appearance.

See [Prediction Scope](prediction_scope.md) and [Finish Plan](finish_plan.md)
for what remains for visual ship descriptions, crashed ships, and first-wave
arrival prediction.

## API examples

### Predict a system from a packed UniverseAddress

```bash
curl -s http://127.0.0.1:5000/api/predict \
  -H 'Content-Type: application/json' \
  -d '{"universe_address":133045190759514}'
```

### Predict a complete civilian roster

```bash
curl -s http://127.0.0.1:5000/api/ships/roster \
  -H 'Content-Type: application/json' \
  -d '{"universe_address":133045190759514}'
```

### Inspect extracted NMS 5.97 data

```bash
curl -s http://127.0.0.1:5000/api/game-globals
curl -s http://127.0.0.1:5000/api/ship-models
```

### Query known crash-site rows

```bash
curl -s http://127.0.0.1:5000/api/crash-sites/predict \
  -H 'Content-Type: application/json' \
  -d '{"universe_address":"0x00002700FC164930","ship_model":"FIGHTER","include_ship_roster":false}'
```

For captured systems, the response includes validated generated-building counts
per planet plus any offline catalog rows matching the optional `ship_model`
filter. Rows without captured coordinates remain model-filterable but not
navigable.

Other expert endpoints are documented in
[In-Game Validation Plan](in_game_validation_plan.md).

## Validation and limitations

Confirmed:

- packed UniverseAddress layout;
- system seeds, 166/166 reference discoveries;
- ordered planet seeds, 112/112 exact saved slots;
- NMS 5.97 solar globals and AI ship model table;
- deterministic body geometry, locator collision path, civilian pool, and
  model-resource resolver.
- descriptor selection and visible-module catalog generation, pending live
  seed-to-module parity.
- crash-site generated-building counts for the captured fixture system, plus an
  offline placed-site catalog filterable by base ship model.

Still pending:

- broad in-game validation of complete ship rosters;
- procedural ship part/color rendering;
- C/B/A/S inventory grade and slot layout;
- generated crash-site coordinate enumeration for arbitrary systems;
- supercharged slot positions;
- automatic live-save monitoring.

The bundled tables target NMS 5.97. A later game update may change executable
draw order, global values, or model tables. The API reports its engine and data
version so results can be tied to the correct build.

## Performance and disk footprint

The normal predictor is lightweight:

- one small Python process;
- no database;
- no background game-memory reader;
- no Node build or frontend framework;
- only the Flask dependency;
- predictions complete locally and normally return immediately.

At the time of writing, the project-owned runtime files total approximately
124 KB before the Python virtual environment. Flask and its small dependencies
add only a few megabytes.

The large repository footprint comes from reverse-engineering assets:

- Ghidra installation and analyzed project;
- thousands of pseudocode exports;
- extracted game data and validation saves;
- PyGhidra virtual environment.

Those assets are not loaded by the local application. A distributable runtime
can consist only of:

```text
4_seed_engine/
6_ui/
data/game_globals/
requirements.txt
run_local.sh
```

## Troubleshooting

### `Flask is not installed`

Install into the project virtual environment:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
PYTHON=.venv/bin/python ./run_local.sh
```

### Port 5000 is already in use

```bash
NMS_PREDICTOR_PORT=5050 PYTHON=.venv/bin/python ./run_local.sh
```

Then open <http://127.0.0.1:5050>.

### Results differ after a game update

Check the game's version. This dataset and executable analysis target NMS 5.97.
Do not silently treat results from a later build as validated.

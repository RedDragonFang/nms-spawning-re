# Next session: address-only terrain (water, slopes, override crash site)

Paste everything below the line into a fresh Claude Code session started in this repo.

---

You're continuing a reverse-engineering project that predicts No Man's Sky spawns offline from a galactic address. As of 2026-11-14:
- Systems (attributes, purple systems, giant planets, gas giants), planets, biomes, ship pools, Exotic parts, region system counts and building/crash-site positions are ported and verified (see `okf/index.md`). System attributes and body layouts match the game's own code run in an emulator on 1500/1500 systems.
- Crashed ships are fully traced in the game code: type, Sail override, pool design and class all come from the site id (`system_rng.crashed_ship`, `crash_scan.crashed_ships`). The visited B-class Shuttle's class was read from live memory.
- The web app (`predictor/run_local.sh`) shows systems, a planet map of crashed ships with class filter and other buildings, and a region browser.
- `tools/emu_nms.py` runs NMS.exe functions on a live snapshot in Unicorn (`ship-name`, `key-attrs`, `bodies`, region counts). Use it as an oracle for any pure function.

## Start-up

1. Read `CLAUDE.md`, `okf/index.md`, the newest section of `okf/log.md`, and `okf/findings/terrain-context-builder-26540391.md`.
2. `md5sum work/bin-26540391/NMS.exe` must be `02a844201976f3cd08c582312433f3bf` and match the Steam copy. If not, the game updated: tell me first.
3. Baseline from `predictor/` with `../.venv/bin/python -B 5_validation/validate_*.py`. All pass except `validate_expert_boundaries.py` (needs a capture).

## Main task: derive the terrain context from the address

The terrain context (planet `+0x2090`, the slice `terrain_elevation.py` reads) is built by `FUN_1416bde60` from row `planet+0x332c` (8 on home planet 1) of the voxel-generator settings table, one `FUN_1416c9180` roll per noise layer. See the finding for offsets.
1. Find what sets `+0x332c` (probably the biome/subtype file's terrain controls, or a roll on the planet seed).
2. Parse `VOXELGENERATORSETTINGS.MBIN` (0x22a0-byte rows) from the reflection tables.
3. Port `FUN_1416c9180` / `FUN_1416ca980` / `FUN_1416c9b00`; emulate them first as an oracle; match the live context fixture `terrain_ctx_planet1_26540391.json`.
4. Then: water level (WaterActiveFrequency roll), the acceptance gate for every rolled site (removes underwater/steep sites from the map), and the override crash site (`crash_sites.override_crash_site`).

## Other open work

- Ship colours (`ship_colours.py`, material-order hypothesis): needs live data while a ship is generated.
- "Ageol QG3" (`0x1821B5E45320E751`) is in no pool of 60k systems around its sighting; unexplained.
- Runtime-only attribute inputs (settlement wealth bump, Atlas removal) aren't modelled.

## In-game checks worth asking me for

- Two crashed ships of one type on different planets of one system (same design expected).
- Any crashed ship with its class noted (the app predicts it; a miss is informative). A crashed S-class Fighter in a Vy'keen system should be the Sail-fallback pool entry the app shows.
- A purple system with a gas giant, to confirm the giant flag rate and the five moons.

## Hard rules

- 16 GB machine: cap Ghidra/rea/emulator runs with `systemd-run` (see `okf/playbooks/ghidra-memory-capped.md`); stream snapshots; decompress a snapshot only when needed and delete `rw.raw` afterwards (disk is ~90% full).
- Never commit game files, decompiler output, saves or `data/known_spawns/`.
- Don't trust earlier conclusions until a validator or live data confirms them; record negatives in `okf/`.
- End each session with a dated `okf/log.md` entry, `tools/okf_check.py` PASS, a commit, and a rewrite of this file.

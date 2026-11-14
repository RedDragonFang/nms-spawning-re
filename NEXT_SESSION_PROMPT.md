# Next session: crashed-ship class

Paste everything below the line into a fresh Claude Code session started in this repo.

---

You're continuing a reverse-engineering project that predicts No Man's Sky spawns offline from a galactic address. As of 2026-11-13:
- Systems, planets, biomes, ship pools, Exotic parts, region system counts and building/crash-site positions are ported and verified (see `okf/index.md`).
- The web app (`predictor/run_local.sh`) shows systems, a planet map of crashed ships and other buildings, and a region browser.
- `tools/emu_nms.py` runs NMS.exe functions on a live snapshot in Unicorn, including the game's ship-name generator (`tools/emu.sh … ship-name SEED`).

## Start-up

1. Read `CLAUDE.md`, `okf/index.md`, the newest section of `okf/log.md`, and `okf/findings/ship-inventory-class-roll-26540391.md`.
2. `md5sum work/bin-26540391/NMS.exe` must be `02a844201976f3cd08c582312433f3bf` and match the Steam copy. If not, the game updated: tell me first.
3. Baseline from `predictor/` with `../.venv/bin/python -B 5_validation/validate_*.py`. All pass except `validate_expert_boundaries.py` (needs a capture). SKIP lines are lost fixtures, not passes.

## Main task: crashed-ship class, and confirm one design per type

Crashed ships are the system's pool ships (2/2): type from draw 1 of `scrambled(site id)`, pool entry from draw 2. Draw 2 is also the slot draw, so the rule gives one design per type per system. Read `okf/findings/ship-inventory-class-roll-26540391.md` first.
- **Class is open.** The roll on the pool seed gave A for the B-class Shuttle; the roll on the site seed fits 2/2 but is tied to type (S only on Shuttles/Exotics), which players contradict. Read the class from a live crashed ship (ship data `+0x980`, class `+0x100`) in a capture next to a crash site of known class, then find the seed it was rolled from.
- "Ageol QG3" (`0x1821B5E45320E751`) is in no pool of its region: check the 5.97 sighting's system/site.
- Ask me to visit two crashed ships of one type in one system: different designs would disprove the rule.

## Other open work

- Terrain/water acceptance for rolled sites (`terrain_elevation.py` works on a live terrain context; the per-planet inputs aren't derived from the address yet).
- Gas giants and purple-system rules (never produced by `galaxy.planet_layout`).
- Ship colours (material order hypothesis, `ship_colours.py`).

## Hard rules

- 16 GB machine: cap Ghidra/rea/emulator runs with `systemd-run` (see `okf/playbooks/ghidra-memory-capped.md`); stream snapshots; decompress a snapshot only when needed and delete `rw.raw` afterwards (disk is ~90% full).
- Never commit game files, decompiler output, saves or `data/known_spawns/`.
- Don't trust earlier conclusions until a validator or live data confirms them; record negatives in `okf/`.
- End each session with a dated `okf/log.md` entry, `tools/okf_check.py` PASS, a commit, and a rewrite of this file.

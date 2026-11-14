# Next session: find the crashed ship's own seed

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

## Main task: the crashed ship's seed

A claimed crashed ship keeps a seed that is **not** the site mSeed: the save's Fighter `0xF69A262062476CDC` and Explorer `0x1821B5E45320E751` are named "Areya HO7" and "Ageol QG3" by the game's name generator, the names seen at sites `0x656ea697efa2697e` and `0x49d8774ad0a1153d`. No simple RNG path from the mSeed reaches them (negatives in the finding).
- Find who sets the crashed ship node's seed. Lead: `FUN_141015eb0` copies it from the scene node (`FUN_14187a6c0(node)+0x10`) into the interaction object (`+0x58`), which `FUN_1408f84e0` then uses for name and class.
- Once found, gate it on the two names above, then switch the app's crash-site class (now labelled "unconfirmed") to the true seed. Every visited crashed ship shows its name, so names are a free in-game check.

## Other open work

- Terrain/water acceptance for rolled sites (`terrain_elevation.py` works on a live terrain context; the per-planet inputs aren't derived from the address yet).
- Gas giants and purple-system rules (never produced by `galaxy.planet_layout`).
- Ship colours (material order hypothesis, `ship_colours.py`).

## Hard rules

- 16 GB machine: cap Ghidra/rea/emulator runs with `systemd-run` (see `okf/playbooks/ghidra-memory-capped.md`); stream snapshots; decompress a snapshot only when needed and delete `rw.raw` afterwards (disk is ~90% full).
- Never commit game files, decompiler output, saves or `data/known_spawns/`.
- Don't trust earlier conclusions until a validator or live data confirms them; record negatives in `okf/`.
- End each session with a dated `okf/log.md` entry, `tools/okf_check.py` PASS, a commit, and a rewrite of this file.

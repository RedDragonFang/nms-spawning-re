---
okf_version: "0.2"
---

# NMS Spawning Reverse Engineering — Knowledge Bundle

How No Man's Sky turns a galactic address into planets, ships, crashed ships and buildings. Start with [target-binary](/project/target-binary.md) and [recovery-2026-11-10](/project/recovery-2026-11-10.md): most knowledge here was recovered from a lost project built against **NMS 5.97**. It is `status: draft` until re-verified against the current binary.

Trust convention: no `verified` key means unverified. `verified` by a `human:` actor means confirmed in-game by the user. Recovered concepts carry the tag `recovered-5.97`.

# Project

* [target-binary](/project/target-binary.md) — Which NMS.exe we analyze, its hashes, and how it differs from 5.97.
* [recovery-2026-11-10](/project/recovery-2026-11-10.md) — What survived the data loss, where it came from, and how complete it is.

# Playbooks

* [ghidra-memory-capped](/playbooks/ghidra-memory-capped.md) — Running Ghidra/rea on an 89 MB binary on a 16 GB machine without freezing or OOM.
* [relocate-5-97-functions](/playbooks/relocate-5-97-functions.md) — Re-finding the old 5.97 functions in the new binary by constants, strings and RTTI.

# Algorithms

* [personal-rng](/algorithms/personal-rng.md) — cTkPersonalRNG and the Stafford Mix02 finalizer used everywhere for seeding.
* [universe-address](/algorithms/universe-address.md) — Packed 64-bit universe address layout and portal glyphs.
* [voronoi-sector-hash](/algorithms/voronoi-sector-hash.md) — Planet-surface Voronoi lattice that places buildings and crashed ships.
* [ship-part-selection](/algorithms/ship-part-selection.md) — Seeded walk over ship descriptor trees that picks visible parts.

# Research tracks

* [galaxy-and-planets](/tracks/galaxy-and-planets.md) — Address to system and planet seeds (planet seeds 112/112 in 5.97).
* [crashed-ships](/tracks/crashed-ships.md) — Crash-site coordinates, ship class and portal positions offline (most advanced track).
* [ship-appearance](/tracks/ship-appearance.md) — Ship seed to visible parts; seed pairing with a live ship unfinished.
* [first-wave](/tracks/first-wave.md) — Ships arriving at a station: pool predictable, wave from save RNG, order not deterministic.
* [save-files](/tracks/save-files.md) — Decoding .hg saves for ground truth.
* [game-data-mbin](/tracks/game-data-mbin.md) — Extracting tables from game paks; libMBIN version drift and baked Precache bodies.

# Findings and corrections

* [update-changed-generation-data](/findings/update-changed-generation-data.md) — The November update changed the building table and ship descriptors; formats and code still work.
* [voronoi-path-unchanged-current-binary](/findings/voronoi-path-unchanged-current-binary.md) — Voronoi seeds, sector transform and slot roll are identical in the current binary; re-port passes 14/14.
* [old-note-constant-errors](/findings/old-note-constant-errors.md) — Two hash constants in an old note were mis-converted; correct values recorded.

# Open questions

* [open-questions](/open_questions/index.md) — Ranked remaining work, starting with re-locating everything in the new binary.

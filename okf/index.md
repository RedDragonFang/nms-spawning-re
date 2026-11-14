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

* [system-rng-attractor-ledger-26540391](/findings/system-rng-attractor-ledger-26540391.md) — Address → body positions → attractors → 21-entry civilian pool → Sentinel crash seed, fully offline; 2 live systems exact (42/42 pool entries). Every pool has one Exotic.
* [ship-inventory-class-roll-26540391](/findings/ship-inventory-class-roll-26540391.md) — C/B/A/S roll (wealth row of ClassProbabilityData); crashed ships fully traced: type, Sail, pool design and class from the site id (live class B).
* [system-key-attributes-26540391](/findings/system-key-attributes-26540391.md) — Current system attributes and body layout incl. purple systems, giant planets and gas giants; 1500/1500 against the emulated game.
* [terrain-context-builder-26540391](/findings/terrain-context-builder-26540391.md) — Where the terrain context is built (settings row by planet+0x332c, per-layer rolls); leads for address-only terrain.
* [planet-biomes-26540391](/findings/planet-biomes-26540391.md) — Biome, subtype and start-planet class of every body from the address; 16/16 planets (2 live systems + 5.97 capture).
* [galaxy-region-system-count-26540391](/findings/galaxy-region-system-count-26540391.md) — Galaxy-map generator ported: exact number of systems in any region (valid indices 1..count); bit-exact noise, matches an emulator running the game's own code.
* [sentinel-interceptors-26540391](/findings/sentinel-interceptors-26540391.md) — Interceptors: crash-site class 52 only, per-system seed solar+0x2490 from the system RNG (= scrambled(UA), live-verified), sentinelproc colour schemes.
* [ship-texture-option-choice-26540391](/findings/ship-texture-option-choice-26540391.md) — Texture-layer merge and seeded option chooser ported (draft, not live-verified); seed = part-walk seed.
* [ship-colour-palettes-26540391](/findings/ship-colour-palettes-26540391.md) — System palette set (66 × 5 colours, seed = packed UA) ported, 66/66 bit-exact live; AI-ship texture chooser located.
* [ship-pool-and-part-walk-26540391](/findings/ship-pool-and-part-walk-26540391.md) — Ship pool data and code unchanged (prefix not live-checked); part walk re-ported with ReferencePaths and confirmed against 3 live ships.
* [override-crash-site-chain](/findings/override-crash-site-chain.md) — The one override crashed ship per planet is the first point of the game-start chain of planet-seed sphere samples; 7/7 5.97 overrides and the live chain reproduced.
* [offline-building-defs-and-type-attribution](/findings/offline-building-defs-and-type-attribution.md) — 63 building definitions read offline; 895/902 live site IDs roll accepted; 422 crashed-ship sites predicted on a live planet.
* [live-capture-26540391-planet-seeds](/findings/live-capture-26540391-planet-seeds.md) — Planet seeds from the address confirmed 5/5 in live memory after the update; cGcPlanet stride now 0xD9170; capture tools' 5.97 offsets are stale.
* [hgpak-offset-base-bug](/findings/hgpak-offset-base-bug.md) — Pak reader read wrong bytes for every file; all raw extracts (building table, ship descriptors) were other data. Fixed.
* [update-changed-generation-data](/findings/update-changed-generation-data.md) — SUPERSEDED: artifact of the pak reader bug, not a game change.
* [voronoi-path-unchanged-current-binary](/findings/voronoi-path-unchanged-current-binary.md) — Voronoi seeds, sector transform and slot roll are identical in the current binary; re-port passes 14/14.
* [old-note-constant-errors](/findings/old-note-constant-errors.md) — Two hash constants in an old note were mis-converted; correct values recorded.

# Open questions

* [open-questions](/open_questions/index.md) — Ranked remaining work, starting with re-locating everything in the new binary.

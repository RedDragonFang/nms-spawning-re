---
type: RE Finding
title: Planet seeds and building sector IDs confirmed live on build 26540391; cGcPlanet stride is now 0xD9170
description: All 5 planet seeds predicted from the save's current address were found in live game memory after the 2026-11-11 update. The per-planet object stride grew from 0xD9070 (5.97) to 0xD9170, so the 5.97 offsets in the capture tools are stale.
tags: [galaxy, planets, live-capture, current-binary, cGcPlanet]
status: stable
generated:
  by: claude-code/claude-opus-5-5
  at: 2026-11-11T17:35:00-07:00
verified:
  - by: claude-code/claude-opus-5-5
    at: 2026-11-11T17:28:00-07:00
    method: live /proc/pid/mem scan of the running game (build 26540391) for the 5 seeds from galaxy.planet_layout_from_address; every seed found 4-9 times, 8-byte aligned
  - by: claude-code/claude-opus-5-5
    at: 2026-11-11T17:45:00-07:00
  - by: human:RedDragonFang
    at: 2026-11-11T17:50:00-07:00
    method: in-game lat/long of a scanner building on planet 1 read as (7.11, 57.99); matches predicted site 0xcd653394d72675a9 within 2.7 m
  - by: human:RedDragonFang
    at: 2026-11-11T17:55:00-07:00
    method: in-game lat/long of a minor settlement on planet 1 read as (-26.67, 97.93); matches predicted site 0x9cc6cd504f50e3f0 within 20.4 m (next site 368 m)
  - by: claude-code/claude-opus-5-5
    at: 2026-11-11T17:45:00-07:00
    method: all 443,904 building sector IDs enumerated offline for planet 1 (crash_sites.enumerate_building_sector_ids) searched in an rw-memory snapshot taken on the surface; 731 distinct 64-bit IDs found (754 hits)
sources:
  - id: snap
    resource: /var/home/admin/nms-re-work/live-26540391/
    title: Raw rw-memory snapshot, maps, save.hg, seed hit list, descriptor scan (local only, not committed)
  - id: galaxy
    resource: ../../predictor/4_seed_engine/galaxy.py
---

# Result

The save written 2026-11-11 17:21 after loading puts the player in Euclid, voxel (−1744, −4, 356), system index 163 (packed UA `0xa300fc164930`). Prediction: 4 base planets + 1 additional, with moons enabled. System seed `0x4d42092e07c29231`.

| Planet | Predicted seed | Found in live memory |
|---|---|---|
| 1 | `0x7c127f455ba312e8` | yes (10 hits) |
| 2 | `0xa68ad68ad0740ba2` | yes (8) |
| 3 | `0x28ef0c038e66d728` | yes (9) |
| 4 | `0x46032b428a3e4c7d` | yes (9) |
| 5 | `0xd76ccf768731012b` | yes (8) |

This is the first test of the galaxy port on the post-update game. Earlier passes (196/196, 157/157) used a save from before the update.

# Building sector IDs on the surface (planet 1)

A snapshot was taken while the player stood next to a scanner building on planet 1 (save `PlanetIndex` 1, seed `0x7c127f455ba312e8`). Planet radius 64512, Voronoi divisions 272, sector seed `0x351`. The offline enumeration gives 443,904 sites (6 cross-face edge cells skipped by `building_sector_record_for_cell`).

- **731 distinct predicted sector IDs are present in live memory** (754 hits). The IDs are 64-bit, so chance matches are negligible. Address → planet seed → Voronoi seeds → lattice → sector ID (= building mSeed) is confirmed on the post-update game.
- A planet-wide **256-entry table with stride 0x530** at `0xb5c97020` (this run) holds sector IDs spread over the whole planet. Its role (placed buildings? scan targets?) is unknown.
- A local cluster on face 2, cells (82..93, 7..23), lat 2.5..8.2, long 55.6..58.9, holds the IDs repeated 2-5 times. This is presumably the player's surroundings. Two of these IDs also sit inside planet 0's block at +0x3c28/+0x3c38.
- Files: `/home/admin/nms-re-work/live-26540391/snap-20261111-173424-scanner/` (snapshot, both saves, `predicted_sites_planet1.json`, `planet1_sector_id_hits.json`, scripts).
- **Human anchor: scanner building.** The user read lat/long (7.11, 57.99) at the building. The nearest predicted site is face 2, cell (85, 20), lat 7.1088, long 57.9920, sector ID `0xcd653394d72675a9`, **2.7 m** away; the 2-decimal rounding window is ±5.6 m and the next site is 336 m away. The ID is in memory once, at `0xb728c0c0` (this run), in a placed-building record:
  - Before the ID: a 3×3 rotation (rows padded to 16 bytes) and then a translation (−20452.06, 1022.42, −70904.13). Minus planet 1's centre from the save's `PlanetPositions[0]` (−75000, −7000, −105000), this gives (54547.9, 8022.4, 34095.9). Its direction equals the predicted `surface_position` direction to float32 precision, and the third rotation row (0.8415, 0.1238, 0.5260) equals the predicted surface normal.
  - |offset| = 64825.7, so the building stands **313.7 m above the base radius** 64512. This is terrain elevation, not predicted yet, and is a live sample for the terrain track.
  - After the ID: f32 85.0078, f32 1.0, u32 4, u32 3. The meaning of 4/3 (building class? variant?) is unknown; the decompile will tell.
  - Record bytes: snapshot `snap-*-scanner`, VA 0xb728c020..0xb728c0d8.
- **Human anchor: minor settlement.** The user read (−26.67, 97.93). The nearest site is face 2, cell (−19, −69), lat −26.6761, long 97.9491, ID `0x9cc6cd504f50e3f0`, 20.4 m away (next site 368 m). Snapshot `snap-*-settlement`; the ID is at `0xb728a2f0` in a record with the same layout as the scanner's. Its position direction is (0.8852, −0.4486, −0.1234) against the predicted (0.8850, −0.4489, −0.1236), an offset of about 20 m from the site point (the scanner's was under 1 m). The building is 173.5 m above base radius.
- **Negative result: the record tail does not encode building type.** Scanner and settlement both end with u32 4, 3. The f32 after the ID is about the cell's cube coordinate (85.0078 vs predicted 85.0085; −18.9902 vs −18.9904), not a type. Two more hits of the settlement ID are smaller child records (own derived 64-bit IDs; tails 4,3 and 4,0), probably the settlement's individual buildings. The building type must come from the placement-table lookup or another field; this needs the decompile.
- Heap addresses are reused between snapshots: in the settlement snapshot, the scanner's old record address holds a different site.

# Layout observations (this run's heap addresses; they are not stable between runs)

- Each planet's seed appears at 4 offsets inside one repeating block. Block k starts at `0xb27f8e50 + k*0xD9170` for k = 0..4. The seed sits at block-relative 0, +0x2b30, +0x3270 and +0x3b50. **Stride is 0xD9170** (5.97: 0xD9070, so +0x100). Which hit is the 5.97 `+0x31a0` seed field is not yet known.
- A 5-entry array of seeds with 0x58 stride sits just before planet 0 (`0xb27f81b0…`); two arrays with 0x10 stride are at `0xb27f89a0` and `0xb27f8b80`. These are probably `cGcSolarSystem` per-planet records.
- `cGcApplication` is a static object at `0x146f6c250`. Its vtable `0x144b1d458` was found through RTTI. No global in `.data` points to it from outside the object. The 5.97 chain `P = *(0x146b44dd8)`, `M = *(P + 0x7008b0)` does not apply: the static object ends before `+0x7008b0`.
- `cGcSolarSystem` and `cGcPlanet` have no RTTI, so they must be found by seed anchors or by decompiling.

# Consequences

`capture_planet_attrs.py`, `capture_placement_table.py`, `dump_runtime_building_defs.py` and `dump_runtime_ship_models.py` all hardcode 5.97 addresses and offsets. Do not run them against this build. Re-derive offsets by decompiling build 26540391, then interpret the saved snapshot offline.

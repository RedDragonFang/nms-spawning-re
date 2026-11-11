---
type: RE Finding
title: The "selector site" is the override list's own cell-20 entry
description: FUN_1414db420 (not previously exported) scans cGcPlanet's own override list, reached via a system-array/planet-index path, for the first entry with spawn-data type byte 0x14/0x20; since building-def cell 20 is uniquely DISTRESSSIGNAL and always array-index 2, this always and only picks the cell-20 override row -- fully explaining the single persisted selector site per planet without any live-streaming pass.
resource: 4_seed_engine/crash_sites.py
tags: [track-b, confirmed, port-pending]
timestamp: 2026-07-04T00:00:00Z
status: CONFIRMED (decompile + existing live fixture, no fresh live capture this session)
---

# What was open

`okf/open_questions/sector_placement_table_filter.md` item 3: ~1000 sectors
pass table index 200 per planet, but exactly one exists as a placed
building — true even on a planet nobody has visited. The prior session's
best candidate call chain (`FUN_14115b500`/`FUN_141183140`/`FUN_1414d5d10`)
turned out to be real-time, proximity/frustum-gated terrain streaming, which
cannot explain persistence on an unvisited planet — reframed as needing
either unexported pseudocode or a live capture.

# What was found

`FUN_1414db420` (master decompile, line ~2966704; not in the curated
`data/ghidra_exports/pseudocode/` set) was exported and read in full. It:

1. Picks a target type byte: `0x14` (DISTRESSSIGNAL) normally, `0x20`
   (its waterworld variant) when `planet+0x3238 == 0xE`.
2. Computes `iVar10 = min(*(int*)(manager+0x2264) - 1, planet_index)` where
   `manager = *(longlong*)(DAT_146b44dd8 + 0x7008b0)` (the same
   already-known global manager pointer used elsewhere in this codebase)
   and `planet_index = *(int*)(planet+0x50)`.
3. Reads, at `manager + iVar10*0xd9070 + {0x5908, 0x5910, 0x58e8}`:
   a list pointer, a list count, and a spawn-data-array base.
4. Scans the list **in fixed index order 0, 1, 2, ...**, `break`-ing on the
   first entry whose `*(byte*)(spawn_data_base + entry.spawn_row*0xe0 + 0xd3)`
   (the already-known building type-byte field) equals the target byte.

**Offset arithmetic proves the scanned list IS `cGcPlanet+0x32d8`** (the
already fully-validated override list), just reached through the system's
per-planet array instead of a live `cGcPlanet*`: `cGcPlanet::Generate`
(`FUN_14153c570`) places the `cGcPlanet` object at `+0x2630` inside each
`0xd9070`-byte per-planet slot of the system's planet array (confirmed at
its own call site, `planet_index*0xd9070 + 0x2630 + system_base`). Adding
that same `0x2630` to the three offsets above reproduces exactly the three
already-known override-list fields:

| `FUN_1414db420` offset (planet-slot relative) | `+0x2630` | known `cGcPlanet` field |
|---|---|---|
| `+0x5908` | `0x2630+0x32d8` | override list pointer (`+0x32d8`) |
| `+0x5910` | `0x2630+0x32e0` | override count (`+0x32e0`) |
| `+0x58e8` | `0x2630+0x32b8` | spawn-data array base (`+0x32b8`) |

So this is not a separate save-state mirror or a new draw — it is a **fixed,
index-order re-scan of the same, already-validated override list**.

# Why this closes the question

`data/crash_sites/fixtures/override_row_cell_map_20260703.json`'s
`override_structure.cells_in_entry_order` is `[2, 16, 20, 22, 28, 28, 28, 28]`
for all 6 fixture planets — a uniform, live-verified array order. Building-def
cell 20 is uniquely `DISTRESSSIGNAL`
([distresssignal_building_def_index](distresssignal_building_def_index.md));
no other cell in that order can carry type byte `0x14`/`0x20`. A fixed
"first `0x14`/`0x20` match, index order 0,1,2,..." scan over that array
therefore **always** lands on array index 2 (cell 20's override row) and
**never** anything else — deterministically, for every planet, independent
of visit state, matching the live-observed selector site (table index 200 =
cell 20) 6/6.

No fresh live capture was needed for this: it follows from (a) an
unambiguous, non-conditional-on-live-state control-flow read of
`FUN_1414db420`, and (b) the existing, independently live-verified override
list structure. The only remaining uncertainty is cosmetic (what exactly
`manager+0x2264`/`planet_index` select when there's more than one candidate
planet slot) — it does not affect the "cell 20 always wins" conclusion.

# What this does NOT close

The override list's own per-entry `sector_id`/`valid` population (where a
sampled 3D position gets converted into a sector_id) is still not found —
see the Task 2 update in
[sector_placement_table_filter](../open_questions/sector_placement_table_filter.md)
for `FUN_1414da2f0`, the position generator, and the still-open conversion
step. This finding only closes *which* override entry is "the" selector
site, not how its coordinates are produced from scratch for an unvisited
planet with no live capture on file.

# Related

* [distresssignal_building_def_index](distresssignal_building_def_index.md)
* [Open question: sector placement-table filter](../open_questions/sector_placement_table_filter.md) item 3
* [Track B — Crashed Ships](../tracks/track_b_crashed_ships.md)

# Citations

[1] Master Ghidra decompile `/home/admin/Documents/nms/NMS.exe.c`, `FUN_1414db420` (~line 2966704)
[2] `data/crash_sites/fixtures/override_row_cell_map_20260703.json`

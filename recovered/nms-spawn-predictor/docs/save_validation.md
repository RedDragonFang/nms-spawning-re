# Validation against ChatGPT's live dumps + save extraction

NMS 5.97. Inventory of the ground-truth data collected, what each validates, and
the precise gaps that remain.

## Data sources located

| Source | Location | Content |
|---|---|---|
| Save extraction | `data/known_spawns/save_deobf.json` (7.7 MB) | deobfuscated save: ship/freighter seeds, owned-ship resources, creature seed+descriptors, building seeds+locations, mission state |
| Live solar globals | `/tmp/nms_597_solar_globals.json` | runtime dump: ship weighting rows, spawn-freq multipliers |
| Live ship models | `/tmp/nms_597_ship_models.json` | runtime AI ship model table |
| Descriptor extracts | `/tmp/*.descriptor.mbin` (215 files) | proc + part descriptors incl. freighter/frigate/legacy families |

## Validated

- **Solar globals pipeline** — the live dump's `spaceship_spawn_frequency_multipliers`
  `[0.5, 2.0, 5.0, 2.0]` and all 8 AlienRace weighting rows match
  `data/game_globals/nms_5_97_solar.json` exactly.
- **Ship seeds are real** — owned ships in the save carry
  `Resource.Seed` (e.g. `0xBBF6B007C6D76BB4` SENTINELSHIP, `0xC8EFDEDBA05F14CF`
  S-CLASS). All 6 inspected are SENTINEL/S-CLASS — the parameter-driven families
  (no descriptor tree), consistent with `descriptors.py` returning empty trees.
- **Descriptor output format** — save objects that DO store resolved selections
  (`Pets[0].Descriptors`, `Multitools[*].CustomisationData.DescriptorGroups`,
  character `CustomData.DescriptorGroups`) confirm the structure `descriptors.select`
  emits: one selected id per group, terminated by a numeric model hash
  (e.g. creature `...,"^579392835"`).
- **Address cascade on save buildings** — 39 building records
  (`data/crash_sites/fixtures/save_buildings.json`) all decode through
  `galaxy.planet_seed`; buildings sharing an address share a planet seed.

## Gaps (data not present in these sources)

1. **Ship seed -> resolved descriptors** is NOT in the save: ships regenerate
   descriptors from the seed at load and do not store them. The only objects
   storing resolved descriptors are creatures/multitools/characters, and the
   creature part groups (`_RIBCAGE_`, `_LEGSBACK_`, …) are NOT in any parseable
   `.descriptor.mbin` (creatures assemble parts via a different runtime path).
   => the descriptor *selection* (Track A `select`) cannot be validated from the
   save; it needs a **live runtime dump of the selected-id vector** or a visual
   id->part mapping.
2. **Ambient building/crash seed** — the save's `BuildingSeed`s come from the
   **mission/marker system**, whose derivation differs from the ambient
   `cGcPlanetBuildingGenerator` (FUN_1414dc770) modelled in `crash_sites.py`.
   A brute-force of `building_content_seed(slot, planet_base)` over slot 0..4095
   and many `planet_base` derivations did not reproduce them — expected, since
   these are mission seeds, not ambient VEHICLECRASH seeds. Ambient validation
   needs ambient-building ground truth (a visited crash site) or the grid port.

## Live capture needed to close Track A validation

When NMS is running with a procedural ship (fighter/dropship/scientific/shuttle)
loaded, dump the model's selected-descriptor vector — the structure written by
`FUN_141045dd0`:

```text
model + 0x717   pointer to selected TkID array (0x10 bytes each)
model + 0x38b4  uint32 count
```

paired with the ship's appearance seed. Running `descriptors.select(parse_file
(<family>), seed)` should reproduce that id list. The existing read-only dumpers
(`tools/dump_runtime_*.py`) provide the process-memory + image-base plumbing to
build this on.

## Live capture at a crashed ship (2026-06-25)

NMS running (pid 1706478), player at a regular crashed ship. Built
`tools/scan_runtime_descriptors.py` (read-only heap scan for 0x10-stride TkID
runs) and captured 42 live descriptor selections to
`data/ship_descriptors/validation/live_selections.json`.

Confirmed:
- **Selection format** matches `descriptors.select()` output: a contiguous run
  of 16-byte TkIDs (one chosen id per group), null slots between entries.
- **Creature selection validated structurally** vs the save: a live robotantelope
  run `_HEAD_DISC,_ACC_BACKORB,_RIBCAGE_1,_LEGSBACK_1,_PLATING_2,_CORDSLEGBACK_,
  _BODY_1,_LEGSFRONT_1,_CORDSLEGFRONT_,_SHOULDERACC_HEX` matches the save's
  `Pets[0].Descriptors` group-for-group (different variant, same structure).
- **`_proc.descriptor` parser is correct** — fighter/dropship/shuttle/scientific
  procs all use `_TRUNK_/_BRANCH_/_LEAF_/_ACC_` (the skeleton), which is exactly
  what `descriptors.py` parses.
- **Dual descriptor system discovered** — a full ship also loads separate
  scene-module descriptor selections the proc skeleton does not contain:
  `_COCKPIT_/_CANOPY_/_CACC_` (cockpit module), `_WINGS_/_SUBWINGS_/_THRUSTERS_/
  _ENGINES_` (wing module), `_CONTAINER_/_CARGO_/_CARGOSMALL_` (cargo module),
  plus `_SMALLSIGN/_LETTER` decals. The crashed ship here is a hauler (cargo +
  wings + cockpit modules).

Still open: pairing a captured selection with its **master seed** to run
`select()` end-to-end. The seed is not adjacent to the selection vector (the
bytes around it are floats), so this needs the ship model/resource struct layout
(targeted RE) or a capture at generation time. The crashed ship confirmed live
capture works and the selection/format/vocabulary; the seed link is the last
piece.

### Live session conclusion (seed-link is offline work)

Attempts to recover a captured selection's master seed from memory failed by
scan: the selection vectors are inline 0x20-stride recorded entries with no
direct pointer to them, ship resource filenames in memory are list entries (not
0x80-padded cGcResourceElement fields), and bytes adjacent to selections are
floats. So pairing seed->selection needs the ship model/resource **struct layout
from Ghidra** (which model field holds the cTkSeed), then a single live read at
that offset. The game does not need to stay open for the Ghidra step.

Net from the live session (high value, all captured/persisted):
- live descriptor-selection dumping proven (`tools/scan_runtime_descriptors.py`);
- 42 selections saved to `data/ship_descriptors/validation/live_selections.json`;
- creature selection cross-validated vs the save;
- selection format == `descriptors.select()` output;
- dual descriptor system (proc skeleton + scene modules) documented.

Next: Ghidra RE of the cGc...model struct to locate the seed field, then read it
live for a captured selection and run `descriptors.select()` to close
seed -> parts end to end.

### Station NPC-ship scan + architectural boundary (2026-06-25)

Scanned a station with landing NPC ships (pid 1783969). `--pair-seeds` finds
selections but its backward seed-scan only hit markers/floats for ships. Dumped
13 ±0x6000 windows around ship selections (data/ship_descriptors/validation/memdump/).
Offline analysis of those windows: the only seed-shaped value near each selection
is the marker `0x0101004bffffffff`; windows are full of vtable pointers but hold
no real cTkSeed. Conclusion:

- The visible ship modules (`_COCKPIT_/_CANOPY_/_CACC_`, `_WINGS_/_SUBWINGS_/
  _THRUSTERS_/_ENGINES_`, `_CONTAINER_/_CARGO_`) are **scene-node descriptor
  resolutions** — their group ids appear in NO `*.descriptor.mbin` (spacecraft
  path) in any pak, so they are embedded in the `*.SCENE.MBIN` node tree, a layer
  ABOVE the `_proc.descriptor.mbin` skeleton (`_TRUNK_/_BRANCH_/_LEAF_/_ACC_`)
  that `descriptors.py` parses.
- The master cTkSeed (cGcSpaceshipComponent+0x2b0) is in the parent component,
  NOT adjacent to these sub-module selections, so the backward-scan heuristic
  cannot pair them.

NOTE: avoid loading whole rw regions / all paks into memory at once — that OOM'd
the box. Stream/chunk reads.

Remaining to close seed -> visible parts: parse the `*.SCENE.MBIN` node-descriptor
layer (new format) OR pointer-chase scene-node -> cGcSpaceshipComponent (+0x2b0)
via the resource-graph struct layouts. Both are scoped Ghidra/format tasks, not
live scans.

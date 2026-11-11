# Handoff for ChatGPT/Codex — Finish the NMS Crash-Site Predictor

You are finishing an in-progress reverse-engineering project on **No Man's Sky
5.97** (telemetry build 170671; module preferred base `0x140000000`, so Ghidra VAs
map 1:1 to the live process). Project root: `/var/home/admin/Documents/nms-spawn-predictor`
(the dir `~/Documents/No Man's Sky` is just the game install).

This doc is self-contained and ordered. Do the steps in sequence. Don't re-derive
what's marked DONE.

---

## 0. Decisions already made (do not relitigate)

- **Finish path = LIVE CAPTURE**, not a from-scratch offline solar-generator port
  (that path is vtable-dispatched and multi-session; explicitly deferred).
- **Crash POSITIONS = community-shared coordinates** (supplied externally). The
  procedural terrain-gen port is intentionally NOT pursued. The deliverable is
  offline crash **TYPE + IDENTITY** (ship class/model, exotic = ROYAL) plus
  **validated per-planet counts**.

## 1. Current state (DONE + validated — build on this)

- Identity (seed → ship class/model, exotic=ROYAL): ported + validated.
- Per-planet building **count chain** ported in `4_seed_engine/crash_sites.py`:
  `region_building_count` → `region_placement_table` → `select_primary_building_for_sector`.
- A live capture on Korvax (`0x00002700FC164930`) confirmed the system and the
  count-input offsets, and two count bugs were fixed (WaterPlacement+0x74 vs
  Flattening+0x70; the `building_definition_emits` AND→OR structure + the missing
  `mabUsedInCluster` term). See `docs/handoff_offline_finish_re.md` "LIVE CAPTURE
  DONE" and the track-b memory for full detail.
- All 11 validators pass: `for f in 5_validation/validate_*.py; do python -B "$f"; done`.
- **Durable offline ground truth is saved** (no game needed to iterate the count):
  - `data/crash_sites/raw/planet_struct_dumps/planet_k{0..5}.bin` (+ `meta.json`)
  - `data/crash_sites/fixtures/planet_attrs_groundtruth.json` (real attr inputs +
    live counts 223/224/229/223/187/223).

### The exact remaining residual
`region_building_count` reproduces live counts up to: **uniform +7** on the five
"normal" planets, **+43** on planet k4 (`planet_type=6`). Both are caused by
specific runtime data missing from the offline fixture (below). Nothing else is
wrong with the port.

---

## 2. Task A — resolve the uniform +7 (mabUsedInCluster)

**Cause:** `FUN_1414fae20`'s emit gate reads `mabUsedInCluster[cell]`, marked at
generation start from the building table's **ClusterLayouts membership list at
`table+0xfc00`** (list begin; element count at `+0xfc08`; the membership is a list
of 0x10-stride entries, each marking a cell index at entry`+0xc`). This is runtime
data not in `building_definitions_runtime.json`, so the offline default treats all
cells as not-in-cluster and over-counts the cluster cells.

The code is already wired to accept it:
`crash_sites.region_building_count(..., used_in_cluster_cells=<set[int]>)` and
`crash_sites.building_definition_emits(..., used_in_cluster=<bool>)`.

**Steps:**
1. Extend `tools/dump_runtime_building_defs.py` to also capture the ClusterLayouts
   membership. The building table base is resolved there already (`T` =
   `mpBuildingTable`); read `list_begin = *(T+0xfc00)`, `count = *(T+0xfc08)`, then
   walk `count` member sub-lists and collect every cell index found at member`+0xc`.
   Cross-check shape against the loop at `FUN_1414db6d0:53-63` (the pre-loop that
   sets `*(undefined1*)(cell + 0x10 + generator) = 1`). Write the resulting cell-set
   to `data/crash_sites/fixtures/cluster_membership_runtime.json`.
   - **Requires the game in-game on a planet.** Live pointer chain:
     `P=*(0x146b44dd8)`, `M=*(P+0x7008b0)` (cGcSolarSystem),
     `generator=M+0x51adb0`, `T=*(generator)`. Read-only; never write/lock saves.
2. Load that set in `crash_sites.load_runtime_building_defs`'s neighborhood (add a
   `load_cluster_membership()` loader) and have `region_building_count` default
   `used_in_cluster_cells` to it when present.
3. Re-run against ground truth (offline, no game):
   ```python
   # for each planet in planet_attrs_groundtruth.json build PlanetPlacementContext
   # (crash_sites.placement_context_from_attrs) and assert region_building_count
   # == live_array_count.
   ```
   The five normal planets should now hit 223/224/229/223/223 exactly. If not, the
   membership walk is wrong — compare to the `+0xfc00` loop in the decompile
   (`data/ghidra_exports/pseudocode/FUN_1414db6d0__1414db6d0.c`).

## 3. Task B — resolve k4 +43 (planet_type → region selection)

**Cause:** `planet_type=6` (a sparse planet class) selects a different per-region
building-prefab set via `FUN_140233ce0` (region table at
`generator+(region+9)*0x10`). `region_building_count` currently runs the full
63-cell table regardless of planet_type, so it over-counts sparse planets. The
selector primitive is ported (`crash_sites.region_table_index_clamp`) but not wired
into the count.

**Steps:**
1. Decompile/read the region-selection path (capped Ghidra only — see Guardrails):
   `FUN_140233ce0` and its caller in `FUN_14153c570` that uses `planet_type@+0x3238`
   as the region index. Determine how planet_type maps to which subset of the 63
   cells participates (or to a different table) for the count.
2. Capture the live region selection to anchor it: while in-game, for each of the 6
   planets read the region index and which cells the engine actually emitted (diff
   the live `+0x32b8` entries' building types vs the full 63-cell set). Save to
   `data/crash_sites/fixtures/region_selection_runtime.json`.
3. Wire it into `region_building_count` (e.g. a per-planet `region_cells` filter),
   then validate k4 → 187 and the others unchanged.

## 4. Task C — flip validation to PASS and finalize the deliverable

Once Tasks A+B reproduce 223/224/229/223/187/223 exactly:
1. Run the capture tool to write the auto-loaded fixture:
   ```bash
   python tools/capture_planet_attrs.py --ua 0x00002700FC164930 \
     --json data/crash_sites/fixtures/planet_attrs_runtime.json
   ```
   It self-validates (seed anchor `+0x31a0` == `galaxy.planet_seed`; predicted count
   == live). Confirm every planet prints `[VALIDATED]`.
2. `python -B 5_validation/validate_crash_sites.py` — the
   `crash-site captured planet-attrs count` gate flips SKIP → PASS.
3. `predictor.predict_crash_sites(...)` now reports exact per-planet counts
   (`planet_attributes_captured: true`, `confidence: count-validated-vs-live`) and
   marks positions community-shared. Confirm the web endpoint
   `POST /api/crash-sites/predict` returns the same.
4. Keep `validate_galaxy.py` / `validate_ships.py` / `validate_building_table.py`
   green throughout.

**Definition of done:** all validators green WITH the capture present;
`region_building_count` reproduces 223/224/229/223/187/223 exactly; the offline
predictor outputs per-planet crash TYPE + IDENTITY (exotic=ROYAL) + validated
counts; positions documented as community-shared.

---

## 5. Tools, files, guardrails

Key code:
- `4_seed_engine/crash_sites.py` — count chain. Relevant: `BuildingDefinitionData`
  (note `flatten_type`=+0x70 unused; `water_placement`=+0x74 is the gate),
  `building_definition_emits` (faithful `FUN_1414fae20` port; `used_in_cluster`
  input), `region_building_count` (`used_in_cluster_cells` input),
  `PlanetPlacementContext`, `placement_context_from_attrs`,
  `load_runtime_building_defs`, `load_planet_attrs_fixture`.
- `4_seed_engine/predictor.py` — `predict_crash_sites` (consumes
  `planet_attrs_runtime.json`), `predict_ship_roster` /
  `predict_system_ship_outlook` (offline identity/exotic, already done).
- `4_seed_engine/galaxy.py` — `planet_seed`, `planet_layout_from_address`,
  `system_seed` (validated).
- `tools/capture_planet_attrs.py` — self-validating live planet-attr capture.
- `tools/dump_runtime_building_defs.py` — building-def capture (EXTEND for Task A).
- `tools/scan_crash_sites.py`, `tools/dump_runtime_globals.py` — live readers /
  process-memory helpers (`ProcessMemory`, `find_nms_pid`, `find_image_base`).

Verified offsets (cGcPlanet, NMS 5.97, vs `FUN_1414db6d0` decompile + live):
seed `+0x31a0`; planet_type `+0x3238` (`==0xE` waterworld / `==7`); water `+0x30f8`;
relic `+0x323c`; corrupt/race `+0x344c + race*0x18` (`==3`); scrap `+0x3a4e`.
GcBuildingDefinitionData stride `0xa0`; fields used: Density `+0x50` (float[8]),
FlattenType `+0x70`, WaterPlacement `+0x74`, NumModels `+0x84`, NumOverrides `+0x88`,
NumOverridesWaterworlds `+0x8c`, EnabledWhenNoNPCs `+0x98`. ClusterLayouts list at
table `+0xfc00` (count `+0xfc08`).

Live pointer chain (read-only; game must be in-game on a planet):
`P=*(0x146b44dd8)`; `M=*(P+0x7008b0)` (cGcSolarSystem);
`cGcPlanet[k]=M+0x2630+k*0xD9070` (k=0..5); `generator=M+0x51adb0`;
`T=*(generator)` (building table). The live `+0x32b8` array size per planet is the
count ground truth.

Ghidra (ALWAYS memory-capped — uncapped froze the box):
```bash
systemd-run --user --wait --pipe -p MemoryMax=8G -p MemorySwapMax=2G \
  3_exe_analysis/run_decompile_addresses.sh <addr> [<addr> ...]
systemd-run --user --wait --pipe -p MemoryMax=8G -p MemorySwapMax=2G \
  3_exe_analysis/run_xrefs.sh <addr>
```
Decompiles cached in `data/ghidra_exports/pseudocode/`.

Guardrails:
- Do NOT claim a value/count is correct unless it matches ground truth. Prefer
  "blocked, needs capture" over a plausible guess (guessing `mabUsedInCluster` from
  ClusterLayout names overshot by −25 — that's why it's a real capture, not a guess).
- All live work is read-only; never write or lock saves.
- Add new ports to `4_seed_engine/` with a `5_validation/` check beside them; keep
  validators green.

Authoritative state (read if you need more than this doc):
- `docs/handoff_offline_finish_re.md` (FINISH STATE + LIVE CAPTURE DONE sections).
- `docs/codex_handoff_track_b_offline.md` (Track B overview; status banner at top).
- `docs/offline_planet_attributes_roadmap.md` (attr derivation + 2026-06-28 update).
- Memory: `~/.claude/projects/-var-home-admin-Documents-No-Man-s-Sky/memory/track-b-crash-sites.md`
  (full chronological detail; long but authoritative).

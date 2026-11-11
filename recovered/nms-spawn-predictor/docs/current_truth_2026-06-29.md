# Current Truth Snapshot - NMS Spawn Predictor

Date: 2026-06-29
Target repo: `/home/admin/Documents/nms-spawn-predictor`
Target game build: No Man's Sky 5.97, telemetry build 170671

This document is the compact current-state map for continuing with GPT,
Claude, Qwen, or Codex. It intentionally supersedes older handoff fragments
where they conflict.

## Where Work Should Continue

Use `/home/admin/Documents/nms-spawn-predictor` as the working repo.

The scratch workspace `/home/admin/Documents/nms` contains:

- `NMS.exe.c` and `Binaries/NMS.exe`, useful for raw reverse engineering.
- `crash_site_predictor.py`, a standalone experiment. Treat it as a reference
  scratch file, not the main product.
- `validate_crash_site_predictor.py`, local tripwires for the scratch file.

The real model, data, fixtures, UI/API, and validators live in
`nms-spawn-predictor`.

## Validation Gates

Run these before and after meaningful changes:

```bash
cd /home/admin/Documents/nms-spawn-predictor
python -B 5_validation/validate_galaxy.py
python -B 5_validation/validate_ships.py
python -B 5_validation/validate_crash_sites.py
python -B 5_validation/validate_ship_appearance.py
python -B 5_validation/validate_first_wave.py
python -B 5_validation/validate_expert_boundaries.py
```

Known green result on 2026-06-29 for crash sites:

```text
crash-site content seed mix: PASS
crash-site building instance seed: PASS
crash-site region count draws: PASS
crash-site decorator placement selector: PASS
crash-site lat/long conversion: PASS
crash-site generated params dedupe/extract: PASS
crash-site terrain sector transform: PASS
crash-site building predicates: PASS
crash-site catalog type classification: PASS
crash-site VEHICLECRASH table scan: PASS
crash-site captured planet-attrs count: PASS (6 planets)
```

## High-Confidence Algorithms

### Galaxy / Address / Planet

Validated:

- Packed UniverseAddress format.
- Address to system seed.
- System attributes and body layout.
- Planet/moon ordered seeds.

Primary files:

- `4_seed_engine/galaxy.py`
- `4_seed_engine/portal.py`
- `4_seed_engine/prng.py`
- `5_validation/validate_galaxy.py`

### Civilian Ship Pool

Validated:

- Address-derived system seed and race/economy context.
- Locator RNG path to pool start.
- System civilian ship roster seeds/classes/models/resources.
- NMS 5.97 solar globals and AI ship model table loaded from captured data.

Primary files:

- `4_seed_engine/ships.py`
- `4_seed_engine/predictor.py`
- `data/game_globals/nms_5_97_solar.json`
- `data/game_globals/nms_5_97_ship_models.json`
- `5_validation/validate_ships.py`

### Descriptor Skeleton Selection

Validated enough to use as a deterministic descriptor-tree selector:

- `*_proc.descriptor.mbin` parsing for standard ship descriptor skeletons.
- Descriptor walk and rarity selection.
- Child/reference seed derivation.

Important limitation: this is not full visible ship-part parity. Visible
cockpit/wing/container modules are scene-node/module layer data, not fully
covered by the descriptor skeletons.

Primary files:

- `4_seed_engine/descriptors.py`
- `4_seed_engine/scene_descriptors.py`
- `4_seed_engine/ship_scene_catalog.py`
- `docs/ship_descriptor_selection.md`
- `5_validation/validate_ship_appearance.py`

### Crash-Site / Building Core

Validated:

- Building content seed mix constant:
  `0x9DDFEA08EB382D69`.
- PersonalRNG constants and per-building seed primitives.
- Runtime 63-row `GcBuildingDefinitionData` capture path.
- Region count draws.
- `FUN_14150deb0` restrictions and `FUN_1414fae20` emission predicate.
- Primary `FUN_1414d5d10` placement selector.
- Terrain sector transform core from `FUN_142b2c550 -> FUN_1418215f0`.
- Native-input terrain sector helpers:
  `region_salt_from_voxel_seed(cGcRegionTerrain+0xab0)`,
  `terrain_sector_grid_scale(planet_radius)`, and
  `terrain_sector_record_from_native_inputs(...)`.
- Generated params dedupe/extract.
- VEHICLECRASH catalog scan.
- Captured planet attribute count parity for 6 planets.

Primary files:

- `4_seed_engine/crash_sites.py`
- `tools/capture_planet_attrs.py`
- `tools/dump_runtime_building_defs.py`
- `tools/scan_crash_sites.py`
- `tools/scan_crashed_ships.py`
  - Placed-building scanner now records `mpRegion = [mpPlanet field - 8]`,
    `cGcRegionTerrain+0xab0`, the `+0xab8` valid flag, and derived terrain salt
    for crash/distress rows.
- `data/crash_sites/fixtures/`
- `5_validation/validate_crash_sites.py`

## Scratch Predictor Corrections From `/home/admin/Documents/nms`

The standalone `crash_site_predictor.py` had useful decompile notes but several
important errors. On 2026-06-29 it was corrected as follows:

- Exact face basis tables were extracted from `Binaries/NMS.exe`:
  - `DAT_144dc1530` -> face U axes
  - `DAT_144dc1580` -> face V axes
  - `DAT_144dc15d0` -> face normals
- `VoronoiPointDivisions` handling was fixed. The game passes
  `VoronoiPointDivisions * 0.5`; the internal `65536` multiplier is fixed-point
  precision, not the number of grid cells.
- Float avalanche constant fixed to `0xE36AA5C613612997`.
- Sector hash multiplier fixed to `0x9DDFEA08EB382D69`.
- Duplicate center/jitter approximations were collapsed into one shared helper.
- Local scratch validation passes:
  `python validate_crash_site_predictor.py`.

These details should be used as sanity checks if anyone re-ports
`FUN_1418215f0`. The authoritative implementation remains
`4_seed_engine/crash_sites.py`.

## Superseded Or Risky Claims

Do not revive these without new evidence:

- "Crash site identity is derivable from `cGcPlanet+0x31a0` and planet seed."
  The current model treats `+0x31a0` / content seed as per-session or runtime
  state, and uses validated placed-building/region seed paths instead.
- "Descriptor skeleton selection equals visible ship appearance." It does not.
  Visible modules require scene-node/module selection.
- "Address alone predicts first-wave order." Current evidence only validates
  stable manager seed material; order/timing remains scheduler/context state.
- "MBINCompiler can decode all NMS 5.97 baked tables." Several important baked
  bodies drift from libMBIN layouts and need bespoke parsing or runtime capture.

## Current Finish Strategy

Work in this order:

1. Crash sites: convert captured/known-site parity into a useful model-filterable
   workflow, then finish sector enumeration and grouped spatial offsets.
2. Ship appearance: parse scene-node/module layer for visible parts, then add
   live seed fixtures for raw module ID parity.
3. First wave: trace scheduler state and reset context. Do not expose as a
   prediction until repeated-run fixtures pass.
4. UI/API: expose only validated claims; put uncertain seeds/tables in
   diagnostic fields.

## Practical Next Task

For Track B, the next highest-value implementation task is:

```text
Finish arbitrary terrain-sector enumeration in 4_seed_engine/crash_sites.py,
then compare generated sectors/placements against data/crash_sites/fixtures
and tools/scan_crash_sites.py captures.
```

Do not start by polishing UI copy or building a broad API. Keep the model
narrow, evidence-backed, and validator-gated.

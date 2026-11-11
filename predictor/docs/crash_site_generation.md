# Crashed-Ship / Building Generation — Track B research

NMS 5.97, telemetry build 170671. Status: call graph, seed cascade, the
per-cell restriction predicate, the building-emission predicate, and the raw
VEHICLECRASH filename-table scan are ported. Full region-grid placement is not
yet complete, AND (2026-06 finding) the planet base value `cGcPlanet+0x31a0`
that feeds the content-seed mix is not derivable offline from the planet seed
— so the "address -> crashed ship seed" milestone is blocked on runtime
region-prefab data, not just on placement. Validated pieces are intentionally
reported as primitives or capture-fed workflows, not address-only crash-site
prediction.

## Call graph (recovered via 3_exe_analysis/xrefs.py)

```text
planet generation
  FUN_14154f870  region/building generation
      seeds a cTkPersonalRNG from the planet seed (PersonalRNG steps @129-139)
      -> FUN_1414d9490  cGcPlanetBuildingGenerator building-generator entry
         -> FUN_1414db6d0  per-region placement over a 63-cell grid (0x3f),
            RNG-driven building counts (`rng*10000>>32 +1` @+0x32fc/+0x3300),
            per-cell eligibility via FUN_14150deb0
            -> FUN_1414dc770  cGcPlanetBuildingGenerator::SetupBuildingFilenames
               (cGcPlanet*, cGcBuildingSpawnData*, cGcBuildingDefinitionData*,
                cTkPersonalRNG&, int index, eAlienRace, char*, char*, char*)
```

The crashed-ship *scene* for the sentinel variant ("CRASHSITE_SENTINEL") is
assembled in `cGcAISpaceshipManager::CacheShips` (FUN_1415d8d80). Crash-site
building definitions live in
`metadata/simulation/environment/planetbuildingtable.mbin`. The compact runtime
`cGcBuildingDefinitionData` rows are 0xa0 bytes; libMBIN reports the relevant
fields as `Density` @0x50, `FlattenType` @0x70,
`NumModelsToGenerate` @0x84, override counts @0x88/0x8c, planetary
restrictions @0x94, and boolean flags @0x98-0x9a. The raw extracted table body
also contains 110 **`VEHICLECRASH`** filename entries. It is not a ship-style
`TkModelDescriptorList`, so `descriptors.py` is not the right parser for this
table.

## Seed cascade (formulas recovered)

`SetupBuildingFilenames` (FUN_1414dc770) derives two seeds per building:

1. **Building instance seed** — one PersonalRNG step on the region RNG, then
   FMix64Stafford02 (lines 75-83):

   ```text
   w   = s0*0x5A76F899 + s1 ; s0,s1 = lo,hi          # one PersonalRNG step
   seed = FMix64Stafford02(((s0)>>1) ^ ((s0<<32)|lo))  # *0x64DD81482CBD31D7,
                                                        # *-0x1C955A39EC9ED669
   ```
   (identical to the descriptor-walk child-seed derivation; prng.py).

2. **Building/ship content seed** stored at `cGcBuildingSpawnData+0x68`
   (lines 90-94) — a Murmur3-finalizer mix of the building index and a
   per-planet base value `p` at `cGcPlanet+0x31a0`. **`p` is NOT derivable
   offline from the planet seed** (see "Planet base value (`+0x31a0`)" below):

   ```text
   K   = 0x9DDFEA08EB382D69            # (= -0x622015F714C7D297), Murmur3/CityHash mix
   p   = *(planet + 0x31a0)            # per-planet base (from the planet seed)
   h   = (index ^ p) * K
   h   = ((h>>47) ^ h ^ p) * K
   seed= ((h>>47) ^ h) * K
   ```
   `index` (param_6) is the building's slot index in the region grid.

For a `VEHICLECRASH` building this content seed is the crashed ship's appearance
seed -> it feeds the ship descriptor walk (Track A `descriptors.select`) to give
the crashed ship's parts/colours, exactly as a normal ship seed does.

## Placement predicates ported

`crash_sites.py` now includes the two small predicates that gate region
placement:

- `building_cell_allowed()` ports FUN_14150deb0. It checks
  `GcPlanetaryBuildingRestrictions` against corrupt-sentinel, relic, scrap, and
  water flags.
- `building_definition_emits()` ports FUN_1414fae20's boolean result. It checks
  density, forced cell flags, generation mode, model/override counts,
  no-NPC override handling, the `0x200084` special-index mask, and the
  waterworld override-count branch.

`scan_vehiclecrash_filename_entries()` scans the extracted raw
`planetbuildingtable.mbin` body and confirms 110 VEHICLECRASH filename entries,
including `FLORACLUMP`, `SPARSECLUMP`, `BLANKETCLUMP`, `FOREST`, and related
variants. This is validation evidence for the table contents, not a complete
building-selection parser.

## Grouped-building offsets

`FUN_1414d5d10` can emit more than one grouped building index/seed for a sector
before calling `FUN_1414d6820`. The reusable, validated part of
`FUN_1414d6820` now lives in `crash_sites.apply_grouped_building_offsets()`:
given descriptor/capture-supplied local grouped offsets, it writes stable
41-slot `sAddBuildingParams` positions, directions, distances, `mpaSeeds`,
`mpaiBuildingIndices`, and initial-settlement flags.

Scope boundary: this does **not** derive native grouped-layout resources from a
planet address or building table. It is descriptor-fed/capture-fed until the
resource/template path inside `FUN_1414d6820` is captured or ported.

## Terrain-sector native inputs

The `FUN_142b2c550 -> FUN_1418215f0` terrain sample transform is ported in
`crash_sites.terrain_sector_record()`. The native input derivations now have
explicit helpers:

- `region_salt_from_voxel_seed(seed64)` hashes the authored
  `cGcRegionTerrain+0xab0` cTkSeed copied by `FUN_14115a7c0`.
- `terrain_sector_grid_scale(planet_radius)` returns `planet_radius * 0.5`,
  matching the `FUN_14115aea0` call into the sector transform.
- `terrain_sector_record_from_native_inputs()` combines a captured/authored
  voxel-generator seed, planet radius, and known sample position to compute the
  sector id.

Scope boundary: `+0xab0` is authored/template data, not a value currently
derived from only the address or planet seed. `tools/scan_crashed_ships.py` now
captures `mpRegion = [cGcBuilding.mpPlanet-8]`, reads
`cGcRegionTerrain+0xab0`, records the valid flag at `+0xab8`, and stores the
derived terrain salt beside each placed crash/distress row. This supports the
next known-site validator milestone. It still does not derive the native terrain
sample windows needed for full planet-wide enumeration.

## Known-site round trip

`data/crash_sites/fixtures/known_site_roundtrip.json` now curates a placed
distress-site row from the live `placed_crashed_ship_target_25_46_130_11.json`
scan. `validate_crash_sites.py` replays it through
`GeneratedBuildingParams -> crash_sites_from_generated_params` and verifies:

- captured world position converts back to the captured visor lat/long;
- `DISTRESSSIGNAL` classification is recovered from the scene path;
- the captured `cGcBuilding.mSeed` / `mpaSeeds` value survives extraction;
- the fixture building-record index is preserved;
- the same seed resolves to the captured base ship model (`FIGHTER`) via the
  system ship-model selector.

Scope boundary: this is a captured placed-site round trip, not native
terrain-sector selector parity. The fixture explicitly lists the missing native
source fields needed for the stronger check: authored voxel-generator seed,
planet radius, terrain sample position/window, and placement table. The derived
terrain salt, grid scale, and sector id are now validator-backed once those
source fields are captured.

## Inventory / damage

Crashed-ship inventory (class, slot count, broken-slot/tech chances, minimum
non-broken slots, repair-cost scaling, value discount) comes from
`GcAISpaceshipGlobals` scalars (already noted in ghidra_findings.md), applied
separately from appearance and reported with their own confidence.

## What remains to port

1. Region grid placement (FUN_1414db6d0): how `cGcPlanet+0x31a0` and the region
   RNG are seeded from the validated planet seed (galaxy.planet_seed), the
   remaining 63-cell iteration state, and the final building-type choice that
   decides whether a cell becomes a `VEHICLECRASH`.
2. Materialize or capture the runtime `cGcBuildingDefinitionData` table for
   NMS 5.97 so the ported predicates can run against exact density/restriction
   rows instead of fixture rows. **Status (2026-06):** the table ships ONLY in
   `NMSARC.Precache.pak` as a *baked, headerless* body — MBINCompiler / libMBIN
   (6.45) cannot decode it (a synthesised header + body still throws
   `MbinException: Non-negative number required`), so there is no decompile path
   here. A bespoke parser (`2_mbin_analysis/parse_planetbuildingtable.py`)
   instead extracts the reliable record skeleton to
   `data/crash_sites/fixtures/planetbuildingtable_catalog.json`: 226 records
   (116 `BASE` decorators + 110 `VEHICLECRASH`), each with building type,
   variant, decorator scene path(s), and a RAW float param block. The numeric
   *field names* (Density/FlattenType/restrictions/counts) cannot be safely
   mapped onto the drifted baked offsets, so the named values for the predicates
   still require a runtime capture of the 0xa0 `GcBuildingDefinitionData[63]`
   array (libMBIN layout confirmed == Ghidra runtime offsets; the 63-entry
   `BuildingPlacement` array == the 0x3f cell loop in `FUN_1414db6d0`).
   Validated by `5_validation/validate_building_table.py`.

   **Runtime pointer chain recovered (2026-06, Ghidra `NMS_Analysis`).** The
   clean numeric `GcBuildingDefinitionData[63]` array (with usable inline
   density floats + restriction bools) is reachable without scanning. Call graph
   up: `FUN_1414db6d0` ← `FUN_1414d9490` ← `FUN_14154f870`/`FUN_141551be0` ←
   `FUN_141547f90`, where (`FUN_141547f90:78-80`) the generator is
   `*(DAT_146b44dd8 + 0x7008b0) + 0x51adb0`. `FUN_1414db6d0` reads `*param_1`
   as the table and `*param_1 + 0xfc00` as `ClusterLayouts` (template offset),
   confirming `*generator` = `GcBuildingDefinitionTable`. Chain (NMS.exe at
   preferred base `0x140000000`):

   ```text
   P   = *(0x146b44dd8)
   M   = *(P + 0x7008b0)
   gen = M + 0x51adb0
   T   = *(gen)                      # mpBuildingTable
   BuildingPlacement[k] = T + k*0xa0 # k = 0..62
   ```

   `tools/dump_runtime_building_defs.py` resolves this (validating via the
   ClusterLayouts list pointer at `T+0xfc00`) and dumps the 63 named rows.
   **VERIFIED LIVE (2026-06, in-game on a planet):** the chain resolves
   (`DAT_146b44dd8` deref) to the table, and the 63 `GcBuildingDefinitionData`
   rows are captured to `data/crash_sites/fixtures/building_definitions_runtime.json`
   with correct named values — ClusterLayouts (`SINGLE_WAYPOINT`, `SETTLEMENT`,
   `LAND_WAYPOINT`, …), NumModels 1–10, densities, and `PlanetRestrictions` that
   match NMS planet types (corrupt-sentinel / relic-world / scrap-world rows).
   Note the chain needs the game **in a loaded system** — at the main menu
   `*(P+0x7008b0)` is null (the per-session manager isn't constructed yet).
   `crash_sites.load_runtime_building_defs()` loads these into
   `BuildingDefinitionData` rows so `building_cell_allowed` /
   `building_definition_emits` run on real values; validated by
   `5_validation/validate_building_table.py`. Remaining refinement: map each
   row index to its building TYPE (VEHICLECRASH/BASE/…) via the relocated
   BuildingFiles, which stores names as pointers rather than inline strings.
3. Building-type selection from planetbuildingtable (`VEHICLECRASH` weighting /
   biome filters).
4. **Planet base value (`+0x31a0`) — CLOSED: NOT derivable AND NOT needed
   (2026-06-27, path A).** Confirmed final by re-reading both writers:
   `FUN_142b24b40`/`FUN_142b2b470` (the RNG seeders for the `FUN_141547f90` draw)
   are two-line functions that **literally call `GetTickCount64()`**, so `+0x31a0`
   is per-session random; `FUN_141554cd0` prefab-copies it. The `+0x68` content
   seed FMix'd from it is therefore also per-session random — but it is **not** the
   crash identity source. Validated identity (the shuttle+explorer match) comes
   from the region-RNG per-building seed (`mpaSeeds`/`cGcBuilding.mSeed`), which is
   planet-seed-derived and shareable. **The offline finder must not depend on
   planet_base.** Original (still-accurate) writer analysis follows for the record:
   The earlier "RESOLVED: one gen_seed() draw of the planet RNG" claim was wrong.
   Both writers of `+0x31a0` in the export were traced:
   - `FUN_141547f90` +0x207 draws one `gen_seed()` from an RNG seeded by
     `GetTickCount64()` (`FUN_142b24b40` / `FUN_142b2b470`) — wall-clock entropy,
     non-deterministic per session.
   - `FUN_141554cd0` +0x85 *copies* `+0x31a0` from a runtime region-prefab row
     (`lVar37+0x284`, selected by `FUN_140233ce0` from region tables at
     `param_1+(region+9)*0x10`) — data-driven, no planet-seed RNG involved.

   Empirical confirmation: none of the 39 saved building seeds in
   `data/crash_sites/fixtures/save_buildings.json` reproduce from `planet_seed`
   or `system_seed` via 256 region-RNG `gen_seed()` draws or 256 content-seed
   slot mixes. `crash_sites.planet_base_value()` now raises
   `PlanetBaseValueNotDerivable` instead of returning a plausible-but-wrong
   value. Unblocking requires materializing the runtime region-prefab data
   (item 2 above), or capturing `+0x31a0` live per planet.
5. Inventory scalar application.

## Recommended first deliverable (per handoff)

Do NOT start by enumerating every crash site on a planet. Implement:

```text
planet UA + known building slot index (param_6) + planet base value
   -> content seed (Murmur3 mix above)
   -> crashed ship appearance via descriptors.select
```

Then move outward to grid enumeration once placement (item 1) is ported. Build an
append-only fixture (build, system+planet UA, lat/long or region coords, observed
ship archetype/class/inventory, predicted seed) before claiming accuracy.

## Crash ship <-> system ship-pool linkage (A0, 2026-06)

Confirmed (from existing decompilation; no new Ghidra run): **crashed ships are
ordinary AI ships drawn from the same tables as the rest of the system**, so a
system's ship pool — including its exotic (ROYAL) model — is the offline,
address-derivable part. Exact per-site archetype/appearance needs the crash
content seed, which needs `planet_base` (in-game only).

Evidence:
- `cGcAISpaceshipManager::CacheShips` (`FUN_1415d8d80`) resolves every cached
  ship via `FUN_1415d99a0` = `resolve_ai_ship_model` (the SAME resolver
  `ships.resolve_ai_ship_model` ports) over the SAME 30-entry AI ship-model
  table (`data/game_globals/nms_5_97_ship_models.json`), which includes
  `ROYAL` (ship_class 6, role 0) = the exotic archetype.
- The crash case is handled in that same manager (the `CRASHSITE_SENTINEL`
  branch, `s_CRASHSITE_SENTINEL_144836bb0`), and the per-ship descriptor/
  appearance seed is mixed from a spawn seed (`*(param_1+0x68)` +
  `0x9ae16a3b2f90404f` via `FUN_142b29df0`) — i.e. the crash content seed
  (`cGcBuildingSpawnData+0x68`, set in `FUN_1414dc770`) drives the same
  appearance/model path as any AI ship.
- Community evidence (r/NMSCoordinateExchange crashed-exotic posts) confirms
  exotics do spawn as crashes.

Scope decision for the web app (A1): claim the **full system ship pool incl.
the exotic model** as offline-derivable for "what can crash here", but DO NOT
claim per-site archetype odds — the exact crash archetype weighting (whether a
given crash leans exotic/fighter/etc.) is content-seed-driven and not yet
reversed. Exact identity is the companion's job (A2).

## Companion scanner groundwork (A2, 2026-06)

Goal: in-game CLI that lists live crash sites on the current planet and resolves
each crashed ship (incl. exotic). Structural facts recovered (offsets to be
pinned/verified live, like the building-table chain was):

- **Crash-site instances** live in `cGcPlanet+0x32b8` — a cTkDynamicArray of
  `cGcBuildingSpawnData` (sized by `FUN_140214040(param_5+0x32b8, total)` in
  `FUN_1414db6d0`; entry stride **0xe0**). Each entry's **content seed at +0x68**
  is the crashed ship's identity seed (`FUN_1414dc770`). Read +0x68 directly
  in-game (no need to recompute via planet_base).
- **Reaching cGcPlanet:** flows as `*(regen_task + 0x818)` in `FUN_141547f90`
  (caller `FUN_141540250`, not yet decompiled — event-driven, no clean global).
  Faster route: from the VERIFIED generator-chain root
  `M = *(0x146b44dd8 (deref) + 0x7008b0)` (the solar-system/region manager that
  holds the building generator at `M+0x51adb0`), explore M live for the current
  `cGcPlanet` pointer (identify it by the `+0x32b8` spawn array + plausible
  content seeds). Pin the offset once, in-game.
- **Ship resolution:** content seed -> same generator as civilian (A0):
  `ships.resolve_ai_ship_model` + the weighted class roll. Exotic = ship_class 6
  (ROYAL). Confirm the crash class-roll source live against an observed site.

A2 is therefore a LIVE-iteration task (build + verify on a planet), mirroring
`tools/dump_runtime_building_defs.py`. Do it next time NMS is in-game on a planet.

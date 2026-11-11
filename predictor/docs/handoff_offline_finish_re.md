# Handoff — Finish the Offline Crash-Site Reverse Engineering

## ✅ FINISH STATE (2026-06-28) — decisions made, pipeline wired to one capture

Project decisions (user, 2026-06-28):
- **Finish path = LIVE-CAPTURE**, not the offline-purist solar-gen grind. The
  count/type/identity chain is fully ported + internally validated; it only needs
  the per-planet attributes, which a single in-game read supplies AND validates.
- **Positions = COMMUNITY-SHARED coordinates** (supplied externally). The
  terrain-gen noise port is intentionally NOT pursued. The engine delivers crash
  TYPE/IDENTITY (class/model, exotic=ROYAL) + validated per-planet counts.

What is wired and green now (offline, no capture needed):
- `tools/capture_planet_attrs.py` — read-only, self-validating live capture of the
  6 planets' attr fields. Cross-checks each `+0x3140` seed vs `galaxy.planet_seed`
  (catches wrong object/stride) and immediately runs `region_building_count` vs the
  live `+0x32b8` size, printing VALIDATED/MISMATCH. `--json` writes the fixture.
- `crash_sites.load_planet_attrs_fixture()` / `placement_context_from_attrs()` —
  load the capture into `PlanetPlacementContext`.
- `predictor.predict_crash_sites()` — consumes the fixture when present: fills
  exact per-planet `crash_site_count`, flips `human_verification`, marks positions
  community-shared. Degrades cleanly to "pending-planet-attribute-capture" without
  one. Identity/exotic via `predict_ship_roster` is already offline.
- `5_validation/validate_crash_sites.py` — new gate asserts predicted count == live
  per planet when a capture exists; SKIPs cleanly until then. All suites green.

### LIVE CAPTURE DONE (2026-06-28) — system confirmed, count port refined, 2 bugs fixed

Ran `capture_planet_attrs.py` in-game. Live `+0x32b8` counts read back EXACTLY
**223/224/229/223/187/223** and all 6 predicted planet seeds were found in their
structs → confirmed same **Korvax 0x00002700FC164930**. Outcomes:

- **Seed-anchor offset fixed**: per-planet seed is at `cGcPlanet+0x31a0` (NOT the
  roadmap's `+0x3140`; also mirrored at `+0x10`/`+0x2a60` and the input-data copy
  `+0x3a80`). `capture_planet_attrs.py` `OFF_SEED` updated; all 6 anchors now match
  `galaxy.planet_seed`. (NB `+0x31a0` holds the *deterministic* planet seed here —
  worth revisiting the old "planet_base is GetTickCount-random" claim.)
- **Count INPUT offsets verified** against the `FUN_1414db6d0` decompile:
  `planet_type@+0x3238`, `water@+0x30f8`, `relic@+0x323c`, `corrupt@+0x344c+race*0x18`,
  `scrap@+0x3a4e`. Live: planet_type=[1,0,3,0,6,3], water=[0,120,0,0,0,0], scrap k2=1.
- **Two real count bugs found+fixed**: (1) the no-water gate used `Flattening`(+0x70)
  but the engine uses **`WaterPlacement`(+0x74)==3** (cells 29-32) → added
  `BuildingDefinitionData.water_placement`; (2) `building_definition_emits`
  (`FUN_1414fae20`) was mis-structured as AND — the decompile is
  `COND = ((C1a && mabUsedInCluster) || C3)` (OR), and it **omitted the
  `mabUsedInCluster` term** → re-ported faithfully with an explicit `used_in_cluster`
  input; `region_building_count` now takes `used_in_cluster_cells`.
- **Result**: count is now structurally faithful. Residual vs live is clean —
  uniform **+7** on the five normal planets and **+43** on k4. All 11 validators green.

**Durable offline ground truth saved** (no more live capture needed to iterate):
`data/crash_sites/raw/planet_struct_dumps/planet_k{0..5}.bin` + `meta.json`, and
`data/crash_sites/fixtures/planet_attrs_groundtruth.json` (real attr inputs + live
counts). Refine the count entirely offline against these.

### THE TWO REMAINING COUNT GAPS — each needs ONE targeted live capture:
1. **Uniform +7** = `mabUsedInCluster[cell]` (ClusterLayouts membership) is runtime
   data absent from the offline fixture. It lives in the building table at
   **`table+0xfc00`** (list begin; count at `+0xfc08`); each 0x10-stride member entry
   marks the cell index at member`+0xc`. Capture it (extend
   `tools/dump_runtime_building_defs.py` to walk `table+0xfc00`), pass the cell set as
   `region_building_count(..., used_in_cluster_cells=...)` → the +7 resolves. (Verified
   the wiring already moves the count in the right direction.)
2. **k4 +43** (planet_type=6, a sparse class) = the **planet_type→region-prefab
   selection** (`FUN_140233ce0`, region table at `generator+(region+9)*0x10`) picks a
   different per-region building set; that selection is not wired into the count.
   Capture the per-planet region index + region-prefab cell set next time in-game.

Once both land, `region_building_count` reproduces 223/224/229/223/187/223 exactly;
then write `planet_attrs_runtime.json` (the auto-loaded fixture) so the validator gate
flips SKIP→PASS and `predict_crash_sites` reports validated per-planet counts.

---

## Original handoff (full state) follows

You are picking up an in-progress reverse-engineering effort on **No Man's Sky
5.97** (telemetry build 170671, module preferred base `0x140000000` so Ghidra VAs
map 1:1 to the live process). Project root: `/var/home/admin/Documents/nms-spawn-predictor`
(the working dir `~/Documents/No Man's Sky` is just the game install).

## Mission

Make the **offline crashed-ship / crash-site finder** fully offline (no in-game
capture). From a planet's address it should output each crash/distress site as
`{lat, long, building-type, crashed-ship class/model (exotic=ROYAL)}`, matching
the "coordinates that work for everyone" the community shares.

**Read these first (they hold the full state — do not re-derive):**
- `docs/offline_planet_attributes_roadmap.md` — the planet-attribute derivation roadmap + field map + blockers.
- `docs/codex_handoff_track_b_offline.md` — Track B overview, validated facts, the deterministic chain.
- `docs/crash_site_generation.md` — call graph + seed cascade.
- Memory: `~/.claude/projects/-var-home-admin-Documents-No-Man-s-Sky/memory/track-b-crash-sites.md` (full chronological detail; long but authoritative).

## What is DONE and validated (build ON this; do not redo)

The per-planet, planet-seed-derived placement pipeline is ported in
`4_seed_engine/crash_sites.py` and behaves correctly:
- `region_building_count(defs, ctx, scene_code_pass=True)` — both count passes of
  `FUN_1414db6d0`. With placeholder attrs gives 234 vs live 223-229 (right
  magnitude; exact match pending real planet attrs — see below).
- `region_placement_table(...)` — the 10-slot fractional-fill table
  (`FUN_1414db6d0` inner loop). VERIFIED: density 2.6 -> selector accepts exactly
  2.6/10 of sectors.
- `select_primary_building_for_sector(...)` — `FUN_1414d5d10` selector.
- `weighted_attribute_index(weights, rng)` — the attribute weighted-pick
  (`FUN_141556110`). VERIFIED `[3,1,0,0]` -> 3:1.
- `region_table_index_clamp(...)` — `FUN_140233ce0`.
- `prng.generate_data_mix(parent, value)` — GenerateData Murmur3 combinator
  (K=0x9DDFEA08EB382D69). VERIFIED bit-identical to `building_content_seed`.
- `terrain_sector_record` + `world_position_to_lat_long` (lat/long math EXACT),
  `region_salt_from_voxel_seed`, `region_count_draws`, building defs loader.
- `galaxy.py`: `system_seed` (166/166), `planet_seed` (112/112) validated.
- `ships.py`: civilian model/class resolution; exotic = class 6 = ROYAL.

RESOLVED dead-ends (do NOT chase): `cGcPlanet+0x31a0` planet_base is per-session
random (GetTickCount64-seeded) and NOT the identity source — identity uses the
region-RNG `mpaSeeds`. Salt `+0xab0` is authored template data, not seed-derived.

## Validation targets (definition of done)

- System `0x00002700FC164930` (Korvax). Live `+0x32b8` building counts per planet:
  **223, 224, 229, 223, 187, 223** (from a prior capture). `region_building_count`
  must reproduce these once real attrs are wired.
- Explorer crash at planet **lat -14.22 / long +68.49**, identity SCIENTIFIC
  (explorer), with a shuttle as the other distinct type. Positions need the
  terrain sweep (below).
- Keep green: `python -B 5_validation/validate_galaxy.py`,
  `validate_ships.py`, `validate_building_table.py`.

## Remaining RE, in priority order

### 1. KEYSTONE — derive planet attributes offline (unblocks count/placement exactly)

The count/placement need these `cGcPlanet` fields: planet type `+0x3238`
(`==0xE` waterworld / `==7`), water `+0x30f8` (`>0`), relic gate `+0x323c`,
corrupt/race `+0x344c` (`==3`), scrap `+0x3a4e`. **All originate from
`cGcPlanetGenerationInputData` @ `cGcPlanet+0x3a60`**, copied into the planet in
`FUN_14154f870:90-107`, then some are weighted-rolled in `FUN_141556110` from the
planet RNG + 4-float weight tables.

The input-data struct is filled by the **solar-system generator** from the system
seed + planet index. BLOCKER: the two planet-gen entries (`FUN_14153c570`,
`FUN_1401a2630`) are vtable-dispatched (no static callers), and `FUN_1401a2630`
is 800 lines of vtable calls. Approaches to try:
- **vtable resolution**: find the cGcPlanet/cGcSolarSystemGenerator vtable in the
  binary and the slot that points at these methods; trace the caller that runs
  per-planet during solar generation.
- **writer-scan the input-data biome field**: use
  `3_exe_analysis/find_field_writers.py` for writes near the standalone
  `cGcPlanetGenerationInputData` (biome at struct+0x30); the solar generator
  writes it from a weighted roll off the system seed.
- Likely it's the same bounded weighted-roll shape (reuse `weighted_attribute_index`).
- Port the result into `galaxy.py`/`predictor.py` (this is the system/planet
  generation layer). Then build `PlanetPlacementContext` from the derived attrs
  and validate `region_building_count` == 223/224/229/223/187/223.

### 2. Weight tables for the attribute rolls

`FUN_141556110` reads 4-float weight arrays at runtime `generator+0x50+0xf74` and
`generator+0x80+0x3c8`. Candidate on-disk source:
`gcsolargenerationglobals.global.mbin` (NMSARC.globals.pak, 1248B) — it dumps as a
repeating ~28-30-float record (header `0.15 1.2 0.1 60` at +0x000/+0x078/+0x0e8).
Need the struct field-map to pin which floats are which weights. Find the loader
function that reads this `.mbin` into the generator object (xref the file's
TkID/string), or read the runtime weight arrays live to anchor offsets.

### 3. Salt — offline value of the voxel-gen seed `+0xab0`

`salt = region_salt_from_voxel_seed(seed64)` where `seed64 = cGcRegionTerrain+0xab0`
(authored data, NOT computed). Source file: `metadata/simulation/solarsystem/
voxelgeneratorsettings.mbin` (baked, in `data/crash_sites/raw/`). It's a
non-uniform baked body (363 `STANDARD/VEHICLECRASH/clump` entries + scene paths).
Need the deserializer/field-map to read `+0xab0`, or a live read to anchor the
offset in the baked file. Salt is a per-terrain-template constant (shareable).

### 4. POSITIONS — the terrain sweep (the big wall, needed for lat/long)

This is independent of 1-3 and is the largest piece. Crash positions come from
the terrain SAMPLE sweep feeding the sector transform. The sector math
(`terrain_sector_record`) + lat/long are ported, but generating the sample
positions requires NMS's procedural terrain generation (multi-octave noise
heightfield + the seed->noise-parameter generation). See
`codex_handoff_track_b_offline.md` blocker #1. Scope this as a major dedicated
track; consider whether the finder can ship with type+identity offline and use
community shared coordinates for position as an interim.

## Tools & guardrails

- Ghidra project: `data/ghidra_exports/ghidra_project/NMS_Analysis` (read-only).
  Decompiles cached in `data/ghidra_exports/pseudocode/`.
- ALWAYS run Ghidra memory-capped (uncapped froze the box):
  ```bash
  systemd-run --user --wait --pipe -p MemoryMax=8G -p MemorySwapMax=2G \
    3_exe_analysis/run_decompile_addresses.sh <addr> [<addr> ...]
  systemd-run --user --wait --pipe -p MemoryMax=8G -p MemorySwapMax=2G \
    3_exe_analysis/run_xrefs.sh <addr>
  ```
- Read-only RE tools (model new ones on these): `3_exe_analysis/find_field_writers.py`
  (stores to a struct displacement), `data_xrefs.py` (refs to a data addr, W/R),
  `read_consts.py` (read .rdata floats — note BSS/runtime globals read as 0).
- Pak reading: `1_extraction/hgpak.py` (`HGPAK(path).list_files()/read(name)`).
- Live runtime chain (only if game is in-game on a planet; read-only, never
  write/lock saves): `P=read_u64(0x146b44dd8)`, `M=read_u64(P+0x7008b0)` =
  cGcSolarSystem, `planet[k]=M+0x2630+k*0xD9070` (k=0..5), building generator =
  `M+0x51adb0`. Tools: `tools/dump_runtime_globals.py`, `tools/scan_crash_sites.py`.

## Guardrails (important)

- Do NOT claim a value is correct unless it matches ground truth — a wrong salt
  or wrong attribute silently corrupts the finder. Prefer "blocked, needs anchor"
  over a plausible guess.
- Label outputs only as strongly as evidence supports; keep validators beside new
  features.
- Add new ports to `4_seed_engine/` with a `5_validation/` check; don't fold into
  ad-hoc scripts.
- The fast path to VALIDATE (not derive) anything blocked: one in-game read of the
  6 baseline planets' attr fields / the voxel-gen `+0xab0`. The user can play
  tomorrow. The offline ports and the capture converge — a capture also anchors
  the offline field-maps so they become verifiable rather than guesswork.

## Suggested first move

Start on #1 (keystone). Resolve the cGcPlanet/solar-generator vtable to find the
per-planet generation method, or writer-scan the `cGcPlanetGenerationInputData`
biome field, to locate where biome/type/water are rolled from the system seed.
Port it, build `PlanetPlacementContext`, and validate the count against
223/224/229/223/187/223. That single validation confirms the whole already-ported
count->placement->selector chain.

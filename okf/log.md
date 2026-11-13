# Log

## 2026-11-13

**Web app rewired onto the build-26540391 engine** — Binary unchanged (`02a84420…`, Steam copy identical). Acts on the 2026-11-12 audit.
- New `predictor/4_seed_engine/system_report.py` shared by the app and `tools/search_systems.py` (output unchanged): address parsing, system report (existence from `galaxy_map`, attributes, planets with biomes and radius, 21-ship pool, Exotic parts, Sentinel seed), per-planet crash sites, search.
- `planet_crash_sites`: slot roll over every Voronoi site (density index 2, water on, no relic/scrap/corrupt flags), DistressSignal sites with lat/long and `system_rng.crashed_ship` type and class. 4.5 s per planet. Home planet 1 gives the same 422 sites as `crash_predictions_planet1.json`, including the verified B-class Shuttle `0xbc8fad15e8e3d333`. Six cross-face edge cells are skipped (transform round-trip raises).
- `6_ui` rewritten: endpoints `/api/system`, `/api/crash-sites`, `/api/search`; the 5.97 endpoints (roster, crash catalog, appearance, first-wave stub) were removed. Address input accepts glyphs, signal-booster `X:Y:Z:SYS` and `0x` packed UAs; a bare 12-digit string is always glyphs, which fixes the `0x10A3FC164930` mis-parse. Crash list filters by type/class and sorts by distance from an entered lat/long.
- New gate `5_validation/validate_web_api.py` (address forms, the verified crash site, 220/220 search hits in the home region). `run_local.sh` now finds the repo-root `.venv`. Docs: `predictor/README.md`, `docs/local_usage.md`, `docs/prediction_scope.md`, root `README.md`.
- Not in the app: pool ships' classes (seed → class link unknown), colours, terrain/water acceptance, override crash sites.

## 2026-11-12

**Live session (evening)** — Binary unchanged (26540391). New capture helper `nms-re-work/live-26540391/capture.sh <label>` (main heap included, saves copied). Negative/tooling: the first capture attached to Steam's `reaper` wrapper (30 MB); the helper now picks the NMS.exe-matching process with the largest RSS.
- **First in-game hit of a pre-predicted crashed ship:** site `0xbc8fad15e8e3d333` at (−32.83, 102.84) on planet 1 holds a crashed B-class gold Shuttle (human-verified). The ID is in live memory (4 hits) in `snap-20261112-210736-crash-visit` (4.44 GiB raw). Recorded in [offline-building-defs-and-type-attribution](/findings/offline-building-defs-and-type-attribution.md).
- Captures (all in `nms-re-work/live-26540391/`, main heap included, about 4.5 GiB raw / 0.6 GiB zstd each): `snap-20261112-211028-space-home` (system 163 Milunib-Xoban, in space near the station), `snap-20261112-211142-sysB-space` (after warping to system 211 Altaydu-Amoi; its save still predates the warp), `snap-20261112-211401-sysB-moon` (landed on body index 0 of system 211; save at 21:13:35 shows `vby` 211 `jsv` 0). Same voxel (−1744, −4, 356). Purpose: second solar+0x2490 value for the pool-prefix draw count, new planet blocks for planet attributes, moon radius/divisions, ship material lists.
- Tooling note: `predictor/5_validation/hg_save.decompress` returns `str`; use the repo `.venv` (needs `lz4`).
- **Offline: system RNG draw ledger solved** ([system-rng-attractor-ledger-26540391](/findings/system-rng-attractor-ledger-26540391.md)). System 211's sentinel seed `solar+0x2490` = draw 982 (home 1080); pool arrays start at 898 / 996. From the second `reseed_scrambled(UA)` (`FUN_141683e60`): 38 + Σ_planets(1 + 4k + accepted) + 3, k = GenInt[30,65] per planet (4 planets, moons excluded), accepted counts read from the `solar+0x2470` locator list. The fit is unique. New `predictor/4_seed_engine/system_rng.py`, gate `validate_system_rng_attractor_ledger` (2 systems, exact). Negatives: no fit without rejections or with 3 shuffles per attractor; the generator object is transient (state not in snapshots); `FUN_14168a930`/`FUN_141686d70` don't draw. Next: port the overlap test (generator `+0x6b8` list).
- **Offline: whole system generator closed** ([system-rng-attractor-ledger-26540391](/findings/system-rng-attractor-ledger-26540391.md)). Body layout (`FUN_141683ec0`, first scrambled(UA) seeding, draw 0; y = sin(elevation), base count for the azimuth step, additional bodies on a copied state) matches all 10 live bodies; attractor overlap rejection is just the body spheres (1.5·r + 500), 348/348 live locators; pool from the race weight row (`*DAT_1452f1940`, size 20) gives 42/42 live pool seeds and types. Every system pool holds one Royal. The recovered `ships.generate_body_collision_spheres` had the y axis wrong and no base/additional split.
- **Ship class roll** ([ship-inventory-class-roll-26540391](/findings/ship-inventory-class-roll-26540391.md)): `FUN_1404da470`, `inventorytable.mbin` `ClassProbabilityData[wealth]` (60/30/10/0, 49/35/15/1, 30/40/28/2, 5/5/5/5). Royal/Alien forced to S. mSeed rule predicted the visited B-class Shuttle (1/1, draft). New `tools/reflect.py --class`.
- New `predictor/tools/search_systems.py` (region box × system range → pool, Exotic seed and parts, Sentinel seed; filters for race, wealth and Exotic parts). Region system existence is not modelled; galaxy-map noise port deferred.
- **Crashed-ship sightings from the old logs:** the C-class green Explorer at (25.46, 130.11) resolves offline to site `0x49d8774ad0a1153d` (15.1 m), and with the Fighter anchor `0x656ea697efa2697e` the mSeed rule matches 3/3 types and 2/2 classes (new fixture `crashed_ship_observations.json` and gate). The 2026-07-06 seven-hit fixture (`predict_and_verify_live_20260706.json`) was not recovered.
- **Planet biomes ported** ([planet-biomes-26540391](/findings/planet-biomes-26540391.md)): `FUN_141682bf0` on the generator RNG after the layout (12 draws), tables parsed from `biomefilenames`, `biomefilenamesarchive` and `biomelistperstartype` (new `biome_tables.py`, `planets.py`, gate `validate_planet_biomes`), 16/16 planets including the 5.97 fixture. 5.97 `planet_type` and `relic_gate` = biome and subtype; cGcPlanet offsets are +0xD0 against 5.97. Water level not ported (no direct writer; lead `WaterActiveFrequency`). Race weight table has 8 rows (3..7 identical).
- **Region system existence located, not ported** ([galaxy-region-system-count-26540391](/findings/galaxy-region-system-count-26540391.md)). Path: `UI_PORTAL_ERROR` → `FUN_14081ebd0` (portal validity) → `FUN_141391480` (region star generator; Threefry + noise, ~1400 lines). Region attributes `FUN_141354330` fix guide stars 0–119, black hole 120, Atlas 121, purple 1000–1064. Negatives: `FUN_1411fc860`/`FUN_14190f…` are galaxy-map display readers of the generation thresholds; `FUN_142dcd070`/`FUN_142dcc4f0`/`FUN_142da49a0` are resource or debug-UI code; `FUN_141355660` is per-system. Reddit/NMSCE dataset access was blocked (Reddit 403; mirror and UA fetches refused by policy); options recorded for the user.
- `search_systems.py` now defaults to indices 1–119 (guide stars, exist outside the core) and tags each hit's existence. **Web app audit:** `6_ui` still runs the recovered 5.97 paths. Hex `universe_address` strings are mis-parsed (0x10A3FC164930 → galaxy 163, system 16; outlook then says Gek). `/api/ships/pool` needs a raw `rng_seed`. `/api/ships/appearance` 500s on the lost 5.97 scene catalog. First-wave is a stub. It should be rewired onto `system_rng`, `planets`, `crashed_ship` and the search tool.
- **Galaxy-map generator ported** ([galaxy-region-system-count-26540391](/findings/galaxy-region-system-count-26540391.md)). New `tools/emu_nms.py` (Unicorn harness running NMS.exe code on a decompressed live snapshot, CRT imports stubbed in Python, game allocator replaced) as the reference. New `galaxy_noise.py`: simplex3 with derivatives and fbm3, bit-exact on 3000 + 500 points. New `galaxy_map.py`: transit paths (`FUN_1413945b0`, ported from assembly), path walk, percentage roll, 19³ noise grid. It matches the emulated `FUN_141391480` on 200/200 save regions (gate `validate_galaxy_map.py`, fixture `data/galaxy/region_counts_emulated_26540391.json`). A 600-region random batch (100 near the core) was still running at commit time.
- System indices are 1-based: valid 1..count, guide stars 1..120, black hole 121 (0x079), Atlas 122 (0x07A). A real save location at index 558 in a region with count 558 confirms it. `search_systems.py` now searches only existing systems. `numpy` added to requirements.

**Update (Sentinel Interceptors)** — Researched Sentinel ships ([sentinel-interceptors-26540391](/findings/sentinel-interceptors-26540391.md)).
- Class Robot = 9. It has zero pool weight for every race; crashed Interceptors come only from `SentinelDistressSignal` (class 52, corrupt-Sentinel planets, no override site).
- `cGcAISpaceshipManager::Prepare` preloads one `CRASHSITE_SENTINEL` ship per system, seeded by `solar+0x2490`.
- **Live-verified:** the system RNG is `reseed_scrambled(packed UA)`, and `solar+0x2490` is the GenSeed after 1080 shuffles in system `0xa300fc164930` (new gate `validate_system_rng_sentinel_seed`). This settles the pool-seed lead: `ships.py`'s plain `system_seed` reseed is wrong.
- Colours: `robots/sentinelproc` FIXED/OVERLAY/BASE, body = Paint Primary from the ship's own palette set, consistent with the community's 4 schemes and 64-colour palette. Wrote in-game-checkable predictions for owned ships #0 and #4.
- Web sources: Sentinel Interceptor wiki page, community parts guide, Destructoid/Dot Esports acquisition guides.

**Update (ship appearance: offline material chain)** — `FUN_14063d400` builds the texture cache from the model resource's material list (vtable+0xd8) using `gDiffuseMap`/`gDiffuse2Map`. Ported the rest offline: `scene_mbin.py`, `game_files.py`, `ship_colours.py` (seed → parts → materials → texture lists → options), gate `validate_ship_colour_pipeline` (self-regression). Material order is a **hypothesis** (depth-first over selected scene nodes, unique materials); the vtable+0xd8 implementation wasn't found (no RTTI on resource classes).
- Negative: `snapshot.py` skips mappings over 1 GiB, so the 1.7 GiB main heap holding the resource manager (`*(0x146efe870)` = `0x21930000`) is in no snapshot. Next capture: chunk it, then read the ship model resource's material list.
- Sentinel ships use `textures/common/robots/sentinelproc.texture.mbin`, not a spacecraft list. The stray live `COATING` record doesn't match them.

**Update (ship appearance: texture options)** — Ported the procedural-texture option choice ([ship-texture-option-choice-26540391](/findings/ship-texture-option-choice-26540391.md)); `status: draft`, not live-verified.
- MBIN layouts read from the game's reflection field tables, not guessed. All 96 spacecraft texture lists (460 textures) parse. New `1_extraction/extract_ship_textures.py`, `4_seed_engine/procedural_textures.py`, and gate `validate_texture_option_choice` (parse sanity plus a pinned self-regression).
- Traced the inputs: seed = task+0x138 = the part-walk seed; system palette set for classes 2–6, otherwise one built from the ship seed; filter = the pool entry's first 32 bytes.
- Negative: no persistent chosen-option vectors in the snapshots (one plausible Sentinel record amid freed data). Procedural ships save empty `ProceduralTexture.Samplers`. The 0x228 texture-path records are freed request blocks, not the cache table. Live validation needs a capture during generation or the scene → material order.

**Update (ship appearance: colours)** — Binary unchanged (26540391, `02a84420…`, Steam copy identical).
- **System palette set ported, 66/66 bit-exact against live memory** ([ship-colour-palettes-26540391](/findings/ship-colour-palettes-26540391.md)). New `predictor/4_seed_engine/palettes.py` (`FUN_14063a460`/`FUN_14063ab90`/`FUN_14021fe40`), with `basecolourpalettes.mbin` extracted to ignored `predictor/data/palettes/`. New gate `validate_live_palette_set`. Fixture: indices plus SHA-256 of the 66 records.
- The seed is the packed universe address (`solar+0x2480` = `{0xa300fc164930, 1}`), not `galaxy.system_seed`: the system seed gave 0/66, the UA 66/66. This means the system generator is seeded by the UA. Lead for the pool RNG mismatch, recorded in open questions.
- Located `cGcAISpaceshipManager::CacheShips` = `FUN_14175af10`: palette set once per system; per pool entry, part walk, then procedural-texture task `FUN_140645d90` with the palette set for classes 2–6. Texture-layer chooser `FUN_14063f2f0` mapped (probability, weighted option, palette/colour-alt lookup), not ported.
- Negative: the "6-part live windows" are uninitialised stack bytes copied into 0x228-stride texture-cache records by `FUN_14063ed30`, not a part array. No 32-byte-stride run of predicted ids longer than 6 exists in any of the 3 snapshots (same addresses in all), so a full-list check needs another capture.
- Negative/tooling: `hgpak.py` raises "Unknown frame descriptor" on most Tex*/Mesh* paks; Precache was enough here.
- Validators: all pass except the pre-existing `expert_boundaries`.

**Session** — Binary unchanged (26540391, `02a84420…`). rea opens the new project in existing-project mode. Added `tools/pe_refs.py` (NumPy RIP-relative reference finder + .pdata function lookup; 4 s per query) and `nms-re-work/decomp-26540391/dump.sh` (batch decompiles, about 8 s each).
- Relocated in 26540391: slot roll `FUN_141635be0`, table builder `FUN_14163b8e0` (+0x670 from 26386568), sector loop `FUN_1412b6f40`, sector transform `FUN_1419c2810`, override generator `FUN_14163a320` and its caller `FUN_1416395c0`.
- **Override crash sites solved up to terrain acceptance** ([override-crash-site-chain](/findings/override-crash-site-chain.md)). The override list sits at planet+0x33b8/+0x33c0; the generator draws uniform sphere samples from a planet-seed `cTkPersonalRNG` and builds the Shelter/DistressSignal/GameStartSpawn chain in 101-sample blocks. All 7 override crashes in the 5.97 fixture are samples (indices 0, 101, 505, 707, 909, 1518, 1569); the live planet's chain starts at sample 2. New gate `validate_override_chain_samples`; new `crash_sites.override_*` functions.
- **Acceptance:** `terrain_elevation.py` works on the live terrain context (planet+0x2090): 314.3 vs 313.7 m and 174.3 vs 173.5 m at the anchor buildings. The override crash is the first sample ≥ water + 5 (planet 1: samples 0 and 1 underwater, sample 2 land), via the new `override_crash_site` and gate `validate_live_terrain_context`. The chain tail (links 2 and 4) still diverges; a slope cut doesn't fix it.
- Applied the land check to the 422 rolled DistressSignal predictions on planet 1: **219 pass**, including the in-memory one (`0xb221d6506aaa42cb`, 150.4 m). Two of the sites recommended earlier for an in-game check are underwater: (13.37, 58.30) and (−18.87, 98.36). Updated list: `nms-re-work/live-26540391/predictions/crash_predictions_planet1.json` (`accepted_land`, `terrain_height`).
- **Ships** ([ship-pool-and-part-walk-26540391](/findings/ship-pool-and-part-walk-26540391.md)):
  - Pool: data byte-identical to the 5.97 fixtures, and the algorithm identical (now inlined in `FUN_141680920`).
  - RNG prefix not recounted; the 21 predicted seeds are not in the surface snapshots, so a capture in space is needed.
  - Part walk re-ported (ReferencePaths, `_PLAYER_`, group-skip, LOD normalisation, root list at 0x20). Owned ships #0, #4 and #8 match live 6-part windows exactly (entries 11–16, in order). New gate `validate_live_part_windows`.
  - Corrected the ship-part-selection note: the `_TRUNK_/_LEAF_` claim came from plant data.
  - Negative: the solar globals object was not found in the rw snapshot (searched for the Traders weighting row).
- Negative: the colour-curve 999.0f users and the terrain-jitter batch caller are not placement code (details in the finding).

## 2026-11-11

**Update (Ghidra 26540391 done)** — The analysis succeeded and saved: 2577 s wall (43 min), peak 7.9 GB plus 2 GB zram swap. About 25 min was a throttling stall at `MemoryHigh=7G` until the limits were raised live (see [ghidra-memory-capped](/playbooks/ghidra-memory-capped.md)). The project is at `nms-re-work/ghidra-26540391/`. The rea MCP still points at the 26386568 project. Policy: re-analysis is not needed for every patch; study logic in an analyzed build and byte-match the key functions in the new exe, and run a full analysis only when a match fails.

**Update (code moved to the real table)** — The parser now emits the 63 rows as `data/crash_sites/fixtures/building_definitions_offline.json`; `crash_sites.load_building_definitions` and `site_building_class` are new. Removed the foliage "VEHICLECRASH" needle scan and catalog. Replaced the local raw extracts (building table and 8 ship trees) with the correct bytes. New gates:
- live type attribution (895/902 vs 387/5000 random, anchors);
- 5.97 crash fixture: 1 rolled DistressSignal per planet 6/6, freighter right, 7 override-placed.

Ship appearance is re-pinned to the real fighter tree; the 5.97 "fighter" was a plant (`_TRUNK_/_BRANCH_/_LEAF_`). All validators pass except `expert_boundaries` (pre-existing: needs a planet-attrs capture).
- Inconclusive: predicted parts of the 9 owned ships (seeds from the save) were searched as null-terminated strings in the scanner snapshot; best clusters held 2/13 for the current Sentinel ship. Possible causes: 16-char IDs carry no terminator, parts may be held as scene names or hashes, or the 5.97 `descriptors.select` walk is wrong. Needs the selection function from the decompile. The old `scan_runtime_descriptors.py` prefix list was built from plant data.
- Negative/ops: the first 26540391 Ghidra run was **killed by systemd-oomd at 4 min**, because snapshot scripts loading a whole 3 GB snapshot ran at the same time. Relaunched as `ghidra-nms-26540391b`. Rule: don't run anything over about 1 GB while Ghidra analyzes; stream snapshots in chunks.

**Update (crash-ship prediction, offline)** — Ghidra analysis of 26540391 started (unit `ghidra-nms-26540391`, project `nms-re-work/ghidra-26540391/`). Meanwhile the correctly read building table yielded all 63 `GcBuildingDefinitionData` rows (0xA0 stride from 0x20). Built the placement table offline and ran the ported slot roll: **895/902 in-memory site IDs accepted vs 7.6% random**. Anchors: scanner → Beacon, minor settlement → Shop; density index is 1–3. Predicted 422 DistressSignal sites on planet 1, one of them also live (`0xb221d6506aaa42cb`, 2.2862, −154.8015) ([offline-building-defs-and-type-attribution](/findings/offline-building-defs-and-type-attribution.md)). This supersedes the negative result below: the live table was never needed.

**Update (crash-ship prediction attempt, negative)** — The user asked for a predicted crashed ship on planet 1. The positions are known; the type needs the per-planet 1000-entry placement table (cell = slot/10 = BuildingClassEnum; crashed ship = cell 20, DistressSignal). Searches of the settlement snapshot found nothing:
- the exact 5.97 layout signature (370 trailing `{0, 1.0f, 0}` 12-byte entries): 0 matches;
- 12-byte-stride runs of 1.0f: only 5 unrelated float arrays (`0xb3ae08c8`, `0xb3e69ee8`, …);
- std::vector triples within planet 1's block −0x4000..+0x10000 with a 1000×(8..32) span: none; only arrays of 0x960-stride object pointers at block+0x3cb8…;
- the 256-entry/0x530 site table: no enum-like u32 fields, only one string (`/COMMON/`).
Conclusion: the table layout or location changed in build 26540391. Locate it in the decompile (the selector `FUN_1414d5d10` and table builder `FUN_1414db6d0` in 5.97) and then read it from the existing snapshots.

**Update (second human anchor)** — A minor settlement at in-game (−26.67, 97.93) matches predicted site `0x9cc6cd504f50e3f0` within 20.4 m. Negative result: the record tail (u32 4, 3) is the same for scanner and settlement, so it is not the building type; the f32 after the ID is about the cell's cube coordinate.

**Update (human anchor)** — The scanner building at in-game (7.11, 57.99) on planet 1 matches predicted site `0xcd653394d72675a9` within 2.7 m (next site 336 m away). Its live world transform matches the predicted surface direction and normal exactly; the building is 313.7 m above base radius (terrain). Record tail u32 4, 3 is not yet decoded.

**Update (surface capture)** — Snapshot taken next to a scanner building on planet 1. Enumerated all 443,904 predicted building sites offline and found **731 of their 64-bit sector IDs in live memory**, including a 256-entry planet-wide table (stride 0x530) and a local cluster around lat 2.5..8.2, long 55.6..58.9 ([live-capture-26540391-planet-seeds](/findings/live-capture-26540391-planet-seeds.md)). Negative/tooling note: `building_sector_record_for_cell` raises on 6 cross-face edge cells; these were skipped.

**Update (live captures, build 26540391)** — The player was in-game in Euclid at voxel (−1744, −4, 356), system 163.
- Address → planet seeds: **5/5 found in live memory** ([live-capture-26540391-planet-seeds](/findings/live-capture-26540391-planet-seeds.md)). `cGcPlanet` stride is 0xD9170 (5.97: 0xD9070).
- Did not run the 5.97 pointer-chain capture tools, because their addresses are stale. Instead saved a full rw-memory snapshot (2.87 GiB raw, 0.42 GiB zstd, 5 s) with maps, the save and the seed hits to `nms-re-work/live-26540391/snap-*`. Interpret it offline once the build is decompiled.
- Ran `scan_runtime_descriptors.py` (address-free): 57 descriptor-selection runs (creatures, NPCs, ship cockpit/nose lists), saved in the snapshot folder.
- Negative result: `cGcApplication` (vtable `0x144b1d458`) is static at `0x146f6c250`, and no outside global points to it. `cGcSolarSystem`, `cGcPlanet`, `cGcPlanetBuildingGenerator` and `cGcAISpaceshipManager` have no RTTI names.


**Update (evening)** — The game updated again: Steam build 26386568 → 26540391, NMS.exe MD5 `02a84420…`. The new binary is pinned at `nms-re-work/bin-26540391/` and not yet analyzed ([target-binary](/project/target-binary.md)). Ghidra waits until the game is closed.
- All validators give the same results as before. They read cached `data/` extracts, so this only shows the code still runs.
- Compared the paks directly. Every old raw extract appears byte-identical in the new Precache, 0x60 bytes off. That exposed a reader bug: `hgpak.py` mapped offsets wrongly, so **every raw extract was a window of unrelated data** ([hgpak-offset-base-bug](/findings/hgpak-offset-base-bug.md)). Fixed: stream position = offset − data_start, verified on all 103 paks.
- [update-changed-generation-data](/findings/update-changed-generation-data.md) is superseded; it was an artifact of the bug.
- The real `planetbuildingtable.mbin` holds settlement, waypoint, shelter and abandoned definitions plus WFC building paths. The old parser finds 0 records in it, so it needs rewriting.
- Negative result: magic-byte scoring of candidate offset bases (−0x100…+0x30) was inconclusive. Locating whole old files in the stream and checking entry 0 = manifest settled it.


**Update (later)**
- rea project reuse fixed. The Homebrew build lacked it, so the MCP registration now points at the source-checkout build: a decompile takes under 45 s instead of about 14 minutes.
- Planet radius ported (size-class table, ×1024); the divisions-66 planets are moons. 14/14 now runs from the address alone.
- Planet generator: 93% skeleton match with 5.97.
- Negative result: the 63 building-definition rows could not be found in the extracted table, so the predict tools stay blocked.

**Session** — Binary unchanged (`99d4e94c…`, same as Steam). Re-ported the lost float32 Voronoi block, re-applied the slot-roll fix and class attribution, and pointed the data validators at the current game.
- rea works but re-analyzes on first query (~14 min at the 8 GB cap); it doesn't reuse `NMS.gpr` ([ghidra-memory-capped](/playbooks/ghidra-memory-capped.md)).
- The surviving `terrain_sector_record` was the pre-fix version; it was rewritten from the current decompile (`FUN_1419c2cb0`, identical to 5.97).
- Gates: 14/14 live mSeeds, human anchor (25.4662, 130.1126), July locator pins exact, k=0 live seeds (2888, 1991, 412). Spacing is 250.0f, hardcoded in `Generate`.
- Current relocation of seeds, divisions, transform, slot roll, Threefry and `system_seed`: all same ([voronoi-path-unchanged-current-binary](/findings/voronoi-path-unchanged-current-binary.md)).
- New open question: three fixture planets enumerate at divisions 66.
- Validators: 9/10 pass; `expert_boundaries` still needs live captures. Lost-fixture gates SKIP explicitly.

## 2026-11-10

**Update (evening)** — Rebuilt a working predictor in `predictor/`. `galaxy.py` was rebuilt from Codex patch hunks; `portal.py` and the ground-truth extractor were rewritten. Against the current save: system seeds 196/196, attributes 196/196, planet seeds 157/157; ship validator 9/9; web app serves portal-code predictions. `crash_sites.py` was rebuilt from a June 30 snapshot plus a July 4 `git diff` found in the logs. Still missing: the July 2–3 float32 Voronoi sector-transform block (needs re-porting from decompile). Ghidra analysis of the current binary finished in 16 minutes, peaking at 7.3 GB with `-max-cpu 3`.

**Update (evening)** — The game update changed generation data: building table 226 → 150 records, ship descriptor trees differ ([update-changed-generation-data](/findings/update-changed-generation-data.md)).

**Initialization** — Project restarted after the original `nms-spawn-predictor` repo and the 238 MB `NMS.exe.c` decompile were lost. Recovered knowledge from three old Claude Code memory folders and 19 Codex session logs: 164 files fully reconstructed, 2 approximate, 30 partial (see [recovery-2026-11-10](/project/recovery-2026-11-10.md)). Built this bundle on OKF v0.2; every recovered claim is `status: draft`.

**Update** — The game updated since the old work: NMS.exe is now 89.5 MB (MD5 `99d4e94c…`) vs 5.97 (MD5 `c3d5eb22…`). All `FUN_` addresses and struct offsets need re-locating ([target-binary](/project/target-binary.md)).

**Update** — First Ghidra analysis was OOM-killed at 3 minutes under an 8 GB cap: about 12 parallel native decompiler processes sit outside the Java heap. Relaunched with `-max-cpu 3` and `MemoryHigh=7G` ([ghidra-memory-capped](/playbooks/ghidra-memory-capped.md)).

**Update** — Found two mis-converted constants in an old note ([old-note-constant-errors](/findings/old-note-constant-errors.md)).

# Handoff to GPT — NMS 5.97 spawn predictor (updated 2026-06-27)

Project: `~/Documents/nms-spawn-predictor`. Game: `~/Documents/No Man's Sky` (5.97).
Read `docs/research_log.md` (Phases 8-10), `docs/ship_descriptor_selection.md`,
`docs/crash_site_generation.md`, `docs/save_validation.md`. Gates green
(`python -B 5_validation/validate_galaxy.py` + `validate_ships.py`).

## DONE / VALIDATED
- Descriptor selection algorithm fully recovered (FUN_142b1d130 walk + FUN_142b20c10
  pick + FUN_142b1dbb0 rarity). Rarity weights NORMAL/WEIRD=20, RARE=1, NEVER=0;
  Chance float unused; pick = (PersonalRNG_u32 * total)>>32; recurse Children then
  ReferencePaths with fresh FMix02 sub-seeds. RNG already in `4_seed_engine/prng.py`.
- Parser+selector `4_seed_engine/descriptors.py` parses baked Precache
  `*_proc.descriptor.mbin` (skeleton groups `_TRUNK_/_BRANCH_/_LEAF_/_ACC_`) ->
  `data/ship_descriptors/nms_5_97_*.json` (fighter47/dropship147/scientific60/
  shuttle56/sclass8; freighter=DECAL; living/solar/sentinel=parameter-driven empty).
  `select(forest, seed)` deterministic + seed-sensitive.
- Baked format: lists = i64 off + i32 count + 0xAAAAAA01 marker; group 0x20
  (TypeId@0x10); option 0xC8 (Id@0, Children@0x20, RefPaths@0x30, Chance@0x40,
  Name@0x44); option.Children -> 0x20 node-wrappers, real group-list at node+0x10.
- HGPAK reader bug fixed (manifest truncation) in `1_extraction/hgpak.py`.
- Seed init: appearance seed passed straight to walk (FUN_142b1d570).
- Ship-instance seed offset: cGcSpaceshipComponent +0x2b0 (cTkSeed value), +0x2b8
  (valid), inline cTkModelResource +0x368. CacheHangar=FUN_1415d8b20.
- Live-capture tools (read-only): `tools/scan_runtime_descriptors.py` (--pair-seeds),
  `tools/dump_runtime_descriptors.py`, `3_exe_analysis/xrefs.py`+run_xrefs.sh.
- Save (`data/known_spawns/save_deobf.json`) cross-validates: creature Pets[0]
  Descriptors match a live robotantelope selection group-for-group.
- Track B crash sites: call graph + seed cascade in crash_sites.py
  (`building_content_seed` = Murmur3 K=0x9DDFEA08EB382D69). Runtime building
  definitions are captured; `planet_base_value` is NOT derivable from planet
  seed and must come from live/runtime region-prefab state.
- Track C first-wave: manager `+0x68 = FMix02(packed UniverseAddress)` across
  five live systems; `+0x5c92c` stayed fixed across systems; scheduler floats
  near `+0x5c998` varied across reloads, so order/timing remains unsupported.

## KEY BLOCKER (Track A finish)
Ship VISIBLE parts (`_COCKPIT_/_CANOPY_/_CACC_`, `_WINGS_/_SUBWINGS_/_THRUSTERS_/
_ENGINES_`, `_CONTAINER_/_CARGO_`) are SCENE-NODE descriptors embedded in
`*.SCENE.MBIN` — they appear in NO `*.descriptor.mbin`. The `_proc.descriptor.mbin`
skeleton parser does NOT cover them. So `descriptors.select` validates structurally
(creature) but cannot yet reproduce a ship's visible parts.

## NEXT (pick one)
1. Track C: trace `FUN_1415d3e60` / `FUN_1415d6050` users of manager `+0x68`,
   `+0x5c92c`, and the scheduler float block near `+0x5c998`; do not claim
   first-wave order until this is ported or captured semantically.
2. Parse `*.SCENE.MBIN` node-descriptor layer (e.g. DROPSHIP_PROC.SCENE.MBIN) so
   cockpit/wing/container modules are predictable. THE path to full ship appearance.
3. Track B: find live `cGcPlanet+0x32b8` crash-site spawn arrays / region-prefab
   data; do not resurrect the old planet-seed-derived `planet_base` hypothesis.

## ENV / SAFETY
- Ghidra ONLY in memory-capped unit: `systemd-run --user --wait --pipe -p
  MemoryMax=8G -p MemorySwapMax=2G 3_exe_analysis/run_decompile_addresses.sh ADDR...`
  (project NMS_Analysis already imported; xrefs via run_xrefs.sh).
- DO NOT bulk-load NMS memory or whole paks — it OOM'd the 15GB box. Stream/chunk
  /proc/PID/mem reads; process one pak/region at a time.
- mbinx: `DOTNET_ROOT=/home/linuxbrew/.linuxbrew/opt/dotnet@8/libexec dotnet run
  --project tools/mbinx -- fields <Type>`. Live mem read needs NMS running
  (find real PID by largest RSS, not the "reaper").
- Captured live data: data/ship_descriptors/validation/{live_selections.json,
  live_ship_seeds.json,memdump/}. Never write to live saves.

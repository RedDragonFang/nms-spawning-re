# Next session: get the building-definition rows offline, then rebuild the prediction tools

Paste everything below the line into a fresh Claude Code session started in this repo.

---

You're continuing a reverse-engineering project that predicts No Man's Sky spawns (planets, ships, crashed ships) offline from a galactic address. As of 2026-11-11:
- The Voronoi path is re-ported and confirmed unchanged in the current binary.
- Planet radius is derived from the address (the divisions-66 planets were moons).
- rea reuses the analyzed Ghidra project.

Your job this session:
- Get the 63 building-definition rows without a live session.
- Rebuild the two prediction tools on top of them.

## Start-up (do this first, in order)

1. Read `CLAUDE.md`, `okf/index.md`, the newest section of `okf/log.md`, `okf/open_questions/index.md`, and `okf/findings/voronoi-path-unchanged-current-binary.md`.
2. Confirm the analysis target is unchanged: `md5sum work/bin/NMS.exe` must equal `99d4e94c291ced4dca269b8884572870`. If the Steam copy at `~/.local/share/Steam/steamapps/common/No Man's Sky/Binaries/NMS.exe` differs, the game updated again. Tell me before doing anything else.
3. Baseline the validators from `predictor/`, using `../.venv/bin/python -B`:
   - **Must pass:** `validate_galaxy.py`, `validate_systems.py`, `validate_planet_layout.py`, `validate_system_attributes.py`, `validate_ships.py`, `validate_first_wave.py`, `validate_crash_sites.py` (about 45 s; 14/14 from the address alone, plus the human anchor and the radius gate), `validate_building_table.py`, `validate_ship_appearance.py`.
   - **Expected to fail:** `validate_expert_boundaries.py`, because it needs live planet-attribute captures.
   - Several crash-site gates print `SKIP (fixture lost …)`. That is expected; don't treat it as a pass.
4. Tooling:
   - rea now reuses `work/ghidra/NMS.gpr` (its MCP registration points at `~/.local/share/rea/rea-9bea563/scripts/rea.mjs`), so a first query takes under a minute. If rea reports `ephemeral-source-immutable` in `analysis_profile`, the registration regressed; see `okf/playbooks/ghidra-memory-capped.md`.
   - For batch decompiles, use `work/decomp/dump.sh <addr>...` in a capped unit, then compare builds with `tools/decomp_diff.py` and `tools/decomp_consts.py`.
   - For constants, use `tools/pe_reader.py` and windowed `objdump`.

## Hard rules

- **16 GB machine.** Never run Ghidra or rea uncapped, and never run two Ghidra instances at once. Stream pak or memory reads; never load them whole. Run long enumerations as `systemd-run --user -p MemoryMax=1G` units.
- **Never commit** game files, extracted catalogs, decompiler output, or anything under `data/known_spawns/` (my save contains my Steam ID). Check `git status` before every commit.
- **Don't trust earlier conclusions**, including the recovered notes and my own summaries in `okf/`, until a validator or live data confirms them. All crash-site ground truth is still from 5.97.
- **Prefer bounded, deterministic porting.** Time-box any open-ended hunt to about 45 minutes. Bank partial results and record negative results with exact parameters in `okf/`.
- Commit and push in logical steps. Keep the repo-local git identity (GitHub no-reply email).

## Task 1: building-definition rows offline (main task)

`planet_placement_table` needs `GcBuildingDefinitionData[63]`: density, restrictions, NumModels and override counts. The July live dump is lost, apart from row 0 in `building_definitions_runtime.json.PARTIAL.txt`.
- The binary loads `METADATA/SIMULATION/ENVIRONMENT/PLANETBUILDINGTABLE.MBIN` as `GcBuildingDefinitionTable` (BuildingFiles, BuildingPlacement, ClusterLayouts).
- The extracted `predictor/data/crash_sites/raw/planetbuildingtable.mbin` contains the BuildingFiles lists. From `0x11950` it holds LUSH biome data, so the extractor's body window is probably wrong.
- Next steps:
  - Study `1_extraction/hgpak.py` and how Precache bodies are bounded.
  - Find the true extent of this file.
  - Locate the 63-row block. 5.97 runtime layout: row stride 0xA0; Density float[8] @0x50; Flatten/Water @0x70/0x74; ClusterSpacing @0x78; Max/MinHeight @0x7c/0x80; NumModels/NumOverrides/NumOverridesWaterworlds @0x84/0x88/0x8c; OverrideRadius @0x90; restriction bools @0x94; NoNPCs/Shelter/IgnoreParticles @0x98..0x9a.
- The current layout may differ. Use the reflection metadata near `GcBuildingDefinitionData` in `.rdata` (the field-name strings around `0x143533e78`) and its deserializer to confirm offsets.
- Time-box about 45 minutes. If it fails, record exact negatives and leave it for the live list.

## Task 2: rebuild the prediction tools

- **`tools/predict_planet_crash_sites.py`** (address in): derive planet seed, radius and Voronoi seeds; enumerate the lattice; apply `sector_selector_rng_seed`, then `select_primary_building_for_sector` over `planet_placement_table`. Emit every accepted DistressSignal-class cell (`spawn_row_building_class`, never a fixed row) with lat/long and the predicted ship class (`ships.select_civilian_model` on the raw mSeed with the scrambled init).
- **`tools/predict_planet_portal.py`**: find the cell-16 (Portal) override-list site.
- Planet attributes (`planet_type`, relic gate, water) are not derivable yet. Take them as inputs, defaulting to `planet_attrs_groundtruth.json`.
- Gate against the July FIGHTER anchor: planet `0xA019D3E2E567EE72`, radius 98304, Fighter at (+1.22, −61.26), portal at (−3.501, −64.107).

## Task 3: current-binary comparisons left

- Planet generator (`FUN_141355290`) vs 5.97 `FUN_1412174f0`: 93% constant-skeleton match. Read the non-codegen differences, especially the moon branch gated by the flag `0x1452f0a2c`.
- Ship-descriptor walk: 5.97 `FUN_142b1d130` / `FUN_142b20c10` / `FUN_142b1dbb0`. Their pseudocode wasn't exported either, so locate them by the rarity-name logic (xRARE/xNEVER/xWEIRD) and port-check them against `descriptors.py` instead.

## Needs me (ask, don't block)

- A save with discoveries made **after** the 2026-11-08 update. Re-run `hg_save.py`, `deobfuscate.py` and `extract_ground_truth.py`, and check the new discoveries at 100% before claiming galaxy generation is unchanged.
- A live session. The batched list is in `okf/open_questions/index.md` under "Next live session"; the priority is current-game mSeeds plus radius/divisions on planets of types 0/1, 3 and 6.

## End of session

- Run every validator and `.venv/bin/python tools/okf_check.py` (it must PASS).
- Add a dated entry to `okf/log.md`, and update `okf/open_questions/index.md` and the affected track and algorithm concepts.
- Commit and push.
- Rewrite this file for the following session (keep the same structure) and commit it.
- Give me a short summary: what passes now, what changed versus 5.97, and what you need from me.

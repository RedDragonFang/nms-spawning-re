# Next session: restore offline crash-site prediction, then re-validate on the current game

Paste everything below the line into a fresh Claude Code session started in this repo.

---

You're continuing a reverse-engineering project that predicts No Man's Sky spawns (planets, ships, crashed ships) offline from a galactic address. On 2026-11-10 the project was rebuilt after a data loss, and most of the engine works again. Your job this session is to restore the one missing crash-site block, re-apply two known fixes, and start re-validating against the **current** game build.

## Start-up (do this first, in order)

1. Read `CLAUDE.md`, `okf/index.md`, the newest section of `okf/log.md`, `okf/open_questions/index.md`, and `okf/findings/update-changed-generation-data.md`.
2. Confirm the analysis target is unchanged: `md5sum work/bin/NMS.exe` must equal `99d4e94c291ced4dca269b8884572870`. If the Steam copy at `~/.local/share/Steam/steamapps/common/No Man's Sky/Binaries/NMS.exe` differs, the game updated again. Tell me before doing anything else.
3. Baseline the validators from `predictor/`, using `../.venv/bin/python -B`:
   - **Must pass:** `validate_galaxy.py`, `validate_systems.py`, `validate_planet_layout.py`, `validate_system_attributes.py`, `validate_ships.py`, `validate_first_wave.py`. If `data/known_spawns/` is missing, regenerate it from my save (the README "Run" section).
   - **Expected to fail, and why:**
     - `validate_crash_sites.py`: imports `building_placement_sector_record`, which is missing.
     - `validate_building_table.py`: 5.97 counts; the current game has 150 records.
     - `validate_ship_appearance.py`: 5.97 part counts.
     - `validate_expert_boundaries.py`: needs live planet-attribute captures.
4. Check whether the `rea` MCP tools are available. They're registered for this project, memory-capped, and point at the analyzed Ghidra project `work/ghidra/NMS.gpr`.
   - If they're available, run one cheap query first (for example, list functions containing the constant `0x5A76F899`) to confirm rea accepts the pre-built project.
   - If rea rejects it, fall back to headless Ghidra scripts run through `systemd-run --user -p MemoryHigh=7G -p MemoryMax=8G -p MemorySwapMax=0`, with `GHIDRA_HEADLESS_MAXMEM=4G` and `-max-cpu 3`. Record which route worked in `okf/playbooks/ghidra-memory-capped.md`.

## Hard rules

- **16 GB machine.** Never run Ghidra or rea uncapped, and never run two Ghidra instances at once. Stream pak or memory reads; never load them whole.
- **Never commit** game files, extracted catalogs, decompiler output, or anything under `data/known_spawns/` (my save contains my Steam ID). Check `git status` before every commit.
- **Don't trust earlier conclusions**, including the recovered notes and my own summaries in `okf/`, until a validator or live data confirms them. Recovered concepts stay `status: draft` until verified.
- **Prefer bounded, deterministic porting.** Time-box any open-ended hunt to about 45 minutes. Bank partial results and record negative results with exact parameters in `okf/`.
- Commit and push in logical steps. Keep the repo-local git identity (GitHub no-reply email).

## Task 1: re-port the missing Voronoi block in `predictor/4_seed_engine/crash_sites.py` (main task)

### What's missing

About 500 lines written on 2026-07-02/03 were never captured in any log. The fixed float32 `terrain_sector_record` itself **did** survive (around line 604). These pieces did not:

| Name | Contract, as inferred from surviving callers |
|---|---|
| `_terrain_face_for_position(sample) -> (face_index, normal)` | Dominant-axis cube-face select; faces index the existing `FACE_U` / `FACE_V` / `FACE_NORMAL` tables. |
| `_floor_to_grid(x) -> int` | Used as `_floor_to_grid((component * grid_scale * 65536.0) + 0.5)`; floor in f32 semantics. |
| `DEFAULT_VORONOI_SPACING` | Default `spacing` argument for building placement. Find the value in the binary's `.rdata` or the 5.97 notes; don't guess. |
| `planet_generation_subseeds(planet_seed)` | 26 sub-seeds; see the mechanism below. |
| `planet_voronoi_seeds(planet_seed) -> (voronoi_point_seed, voronoi_sector_seed)` | |
| `voronoi_point_divisions(planet_radius, spacing) -> float` | |
| `enumerate_building_sector_ids(*, voronoi_sector_seed, voronoi_divisions, faces=None)` | Yields `(face_index, i, j, cube, sector_id)` for every lattice cell. |
| `building_sector_cell_cube(...)` | Name only known from the notes. |
| `building_sector_record_for_cell(face_index, i, j, *, voronoi_sector_seed, planet_radius, voronoi_divisions)` | Returns a record with `.surface_position`, round-tripped through the full validated transform. |
| `building_placement_sector_record` | Imported by `validate_crash_sites.py`. Read how the validator calls it before designing it. |
| `validate_voronoi_seed_derivation()` | Called at `validate_crash_sites.py:474`; the function itself is missing. |

### Mechanism (from the 2026-07-03 notes; treat as hypotheses to verify)

- **Seed derivation** (`cGcPlanet::Generate`, 5.97 `FUN_14154f870`):
  - Scramble-seed a `cTkPersonalRNG` from `planet_seed`: `s0 = lo32 + (lo32 == 0)`, `s1 = rotl16(lo32) ^ hi32 ^ lo32`. This variant was called `prng.reseed_scrambled`. Check whether recovered `prng.py` has it, and add it if not.
  - Draw 26 sub-seeds (13 iterations × 2 standard `gen_seed` draws). Each subsystem re-scramble-seeds from a fixed entry, where entry index = `(0x248 - stack offset of the local) / 0x10`.
  - The Voronoi path (`FUN_1414d9490 → FUN_1414db6d0`) uses **entry 3**. Its first two `(draw * 10000 >> 32) + 1` draws are `VoronoiPointSeed`, then `VoronoiSectorSeed`.
- **Divisions:** `2 * ceilf((2r / spacing) * float32(pi/6) * 0.5)`.
  - In 5.97 the `DAT_*` scalars were read straight from `NMS.exe` `.rdata` with a ~20-line PE-section reader. Reuse that technique on `work/bin/NMS.exe`.
  - Planet radius comes from the size class, `r = 1024 * (2^k - max(1, 2^k - n))`. That formula is unverified, but radii are multiples of 1024 (for example 64512). If radius is unknown for a fixture planet, search the small candidate set and let the enumeration gate decide.
- **Sector transform** (`FUN_1418215f0`): read `recovered/nms-spawn-predictor/okf/findings/sector_transform_voronoi.md` before touching it. Key points:
  - Every op is rounded to f32, in native order.
  - Jitter is hashed from **integer** lattice coordinates; the 113/57 coefficients must not be swapped; the jitter-word `*9` wraps at u32.
  - Classification epsilon is `0x358637bd`; the initial best distance is `160000.0`; the jitter scale is `0.01f`.
  - Degenerate inputs raise `ValueError` on purpose.
- **Enumeration:** `sector_id` is a pure function of (integer lattice cell, `grid_scale = VoronoiPointDivisions * 0.5`, salt = `VoronoiSectorSeed`). Enumerating a planet needs no world frame. It is about 1–2 M cells per planet, so keep a pure-Python reference implementation and add a vectorized path only if it's too slow.

### Sources

| Source | Location |
|---|---|
| 5.97 pseudocode (local, gitignored) | `recovered/nms-spawn-predictor/data/ghidra_exports/pseudocode/`: `FUN_1418215f0` (complete, 503 lines), `FUN_142b2c480`, `FUN_1414d9490`, `FUN_1414db6d0`, `FUN_1414d5d10`, `FUN_141183140`, `FUN_14154f870` (partial) |
| Current binary | `work/ghidra/NMS.gpr`. Re-locate each function by constants; see `okf/playbooks/relocate-5-97-functions.md`. Compare against the 5.97 pseudocode and note any algorithm change. |
| Recovered July 4 diff | `recovered/patches/2026-07-04_final_crash_sites.diff`. Hunk 0 adds `locate_building_sector_by_seed` right after `building_sector_record_for_cell`; apply it once that function exists. The other hunks are already applied. |

### Ground-truth gates (5.97 data; the code must reproduce them exactly)

- `predictor/data/crash_sites/fixtures/placed_crashed_ships_runtime.json`: 14 live-captured crashed-ship mSeeds (field `seed`, planet `planet_k`) for system `0x2700fc164930`. Get planet seeds from `galaxy.planet_seed(system_ua | (k+1) << 52)`.
  - **Gate:** every one of the 14 mSeeds must appear as a direct `sector_id` in its own planet's enumeration (14/14 in 5.97).
  - The `ship_model` and `ship_class` fields in that file were computed by the old scanner, not read from memory, and were later disproven. Don't use them as ground truth.
- **Human anchor:** planet k=3, mSeed `0x49d8774ad0a1153d`, must map to lat/long (25.4662, 130.1126). I stood at that crash; the visor read (25.46, 130.11). `world_position_to_lat_long` uses lat = asin(y/r), long = atan2(x, z).
- Some old validator pins (for example `0xDF24E1300BBC4500` and `0x87F09A85115555FD` around `validate_crash_sites.py:288`) were artifacts of the pre-fix implementation and were regenerated in July. If a pin disagrees with a passing 14/14 gate, trust the gate. Re-pin it and say so in the commit message.

### Done when

The 14/14 gate and the human anchor pass, `validate_crash_sites.py` runs end to end, and the new gates `validate_voronoi_seed_derivation` and `validate_mseed_sector_enumeration` exist.

## Task 2: re-apply the two lost July fixes

1. **Slot roll** in `select_primary_building_for_sector`: it currently rolls `int(gen_float() * len(table))` in double precision. 5.97 does an f32 `× 999.0` with a `2^-32 + 2^-64` normalizer (objdump-confirmed at 5.97 `0x1414d5daf`, constants `DAT_144869f64` and `DAT_1448683a0`). Find the equivalent in the current binary, port it bit-faithfully, and add a regression check. This fix took July's labelled cells from 7/10 real to 18/18 separable.
2. **Spawn rows are not class ids.** Attribute rows via `live_table_cell_ranges` and `spawn_row_building_class`. The 63 building-definition cells index `GcBuildingClassification.BuildingClassEnum` (cell 16 = Portal, override-only, one per planet). If these helpers are missing, reconstruct them from `okf/tracks/crashed-ships.md`.
3. If time allows, rebuild `tools/predict_planet_crash_sites.py` and `tools/predict_planet_portal.py`. Their behaviour is described in `okf/tracks/crashed-ships.md`; the code was lost.

## Task 3: current-game data

- Update `validate_building_table.py` and `validate_ship_appearance.py` so they check the **current** extraction: 150 building records (72 BASE, 78 VEHICLECRASH); fighter fixture seed `0xf1766bcdcf6d73fe` → 12 parts. Keep the 5.97 values in comments or the OKF finding as history, not as live assertions.
- Regenerate extracted inputs with **system `python3`** (3.14 is needed for `compression.zstd`): `1_extraction/extract_ship_descriptors.py`, then `2_mbin_analysis/parse_planetbuildingtable.py`.
- Diff a few current building-table VEHICLECRASH records against the 5.97 description in the notes. Record what changed in `okf/findings/update-changed-generation-data.md`.

## Task 4: has the algorithm changed? (only after Tasks 1–2)

Using rea or Ghidra on the current binary, re-locate and compare these with their 5.97 versions:
- the personal RNG (constant `0x5A76F899`)
- `system_seed`'s three-multiply hash (`0x1DDA411120D4608B`, kMul `0x9DDFEA08EB382D69`)
- the Threefry key-attribute path
- the sector transform
- the slot roll

For each, write `5.97 addr | current addr | anchor | same/changed` into the relevant OKF algorithm concept, and mark it verified only if the logic is identical.

## Needs me (ask, don't block)

- A save with discoveries made **after** the 2026-11-08 update. Re-run `hg_save.py`, `deobfuscate.py` and `extract_ground_truth.py`, and check the new discoveries at 100% before claiming galaxy generation is unchanged.
- A live session for a slot-roll confirmation flight and a predicted-portal visit. Batch these into a single "next live session" list in `okf/open_questions/index.md`.

## End of session

- Run every validator and `.venv/bin/python tools/okf_check.py` (it must PASS).
- Add a dated entry to `okf/log.md`, and update `okf/open_questions/index.md` and the affected track and algorithm concepts.
- Commit and push.
- Rewrite this file for the following session (keep the same structure) and commit it.
- Give me a short summary: what passes now, what changed versus 5.97, and what you need from me.

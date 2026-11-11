# Continuation Prompt: Finish Track B Override-List Terrain Acceptance

Read `AGENTS.md` first, especially rule 7. Then read:

- `okf/index.md`
- `okf/open_questions/sector_placement_table_filter.md`
- `okf/tracks/track_b_crashed_ships.md`
- `okf/findings/terrain_elevation_height_port.md`
- `okf/findings/terrain_acceptance_gate.md`
- `okf/modules/terrain_elevation.md`
- `okf/modules/crash_sites.md`
- `4_seed_engine/terrain_elevation.py`
- `4_seed_engine/crash_sites.py`
- `data/ghidra_exports/pseudocode/FUN_1414d58a0__1414d58a0.c`
- `data/ghidra_exports/pseudocode/FUN_141183140__141183140.c`
- `data/ghidra_exports/pseudocode/FUN_1414da2f0__1414da2f0.c`

Context:
Track B goal is full system-seed-only prediction of crashed ship coordinates
and types. Do not reopen solved pieces:

- `system seed -> planet_seed` works.
- `planet_seed -> Voronoi seeds/divisions` works, except radius still needs
  address-chain derivation.
- `mSeed == building sector_id` is validated.
- Given a real `mSeed`, offline coordinate lookup works.
- Raw `mSeed -> crashed ship model/type selection` is validated for the gold
  anchor.
- Cell 20 is `DISTRESSSIGNAL`.
- The selector site is the override list's own cell-20 entry.
- `FUN_14115b1a0` captured-context terrain height is promoted to
  `4_seed_engine/terrain_elevation.py` and parity-gated against 60 live
  samples.
- `FUN_1414d6680` pure slope/water/height-band acceptance gate is ported as
  `crash_sites.terrain_acceptance_gate_1414d6680` and gated by
  `validate_crash_sites.validate_terrain_acceptance_gate`.

Important wiring already banked:

- `FUN_1414d6680`: `xmm0` = slope/normal-derived value from
  `FUN_14115c4d0`, `xmm1` = terrain height, `xmm2` = planet water level
  (`planet+0x3098`), `r9` = `planet+0x3258` spawn-data holder, stack
  `[rsp+0x28]` = spawn row. It reads spawn row fields `+0x9c`, `+0xb4`,
  `+0xbc`, and holder byte `+0x4e`.
- Its constants are `DAT_144869c88 = 5.0`, `DAT_144869d98 = 35.0`,
  `DAT_144869dd8 = 60.0`.
- `FUN_1414da2f0 -> FUN_1414d58a0` has six real args despite Ghidra showing
  three.
- First probe at `0x1414da885`: `rcx=&candidate_vec`, `rdx=planet`,
  `r8=planet+0x60`, stack arg4 = sector output, arg5 = position output,
  arg6 = `0`.
- Per-override retry at `0x1414dae1b`: `rcx=&candidate_vec`, `rdx=planet`,
  `r8=planet+0x60`, stack arg4 = position output, arg5 = sector output,
  arg6 = `override_list_entry.spawn_row`.

Immediate objective:
Finish milestone 1 by porting and validating the rest of the acceptance wrapper
around the already-promoted height function and the now-ported
`FUN_1414d6680` gate:

1. Trace sentinel-mode `FUN_141183140` as called by `FUN_1414d58a0`
   (`param_11 == 1`, first arg sentinel `_DAT_144871ef0`). Identify exactly
   what it writes to the local position, sector, distance, and validity outputs.
2. Port the minimal `FUN_1414d58a0` wrapper path around:
   candidate vector -> sentinel-mode conversion -> height lookup
   (`terrain_elevation`) -> slope/normal (`FUN_14115c4d0`, if needed) ->
   `terrain_acceptance_gate_1414d6680` -> projected output position.
3. If Ghidra drops/miscounts arguments anywhere, use:
   `objdump -d -Mintel --start-address=<va> --stop-address=<va>`
   on the real `NMS.exe`; do not infer register/stack wiring from
   pseudocode alone.
4. Prefer adding a fixture/validator over a one-off scratch script. If a live
   fixture is needed, capture actual spawn-row fields `+0x9c/+0xb4/+0xbc`,
   holder byte `+0x4e`, candidate vector, sentinel outputs, height, slope
   value, and final accept/reject for a few override attempts.

After milestone 1:

- Locate/port the later raw-position to `{sector_id, valid, spawn_row}`
  conversion for override-list entries. Current understanding:
  `FUN_1414da2f0` writes raw position-like floats first, then a later
  conversion fills the known override-list fields.
- Once override positions and sector IDs derive offline, label predicted
  POI/site family from building-def cell/spawn row. Cell 20 is
  `DISTRESSSIGNAL`; cells 16, 22, and 28 must not be mislabeled as crashed
  ships.
- If blocked because terrain context is still capture-derived, inventory
  exactly what upstream terrain context/layer generation remains to make
  `terrain_elevation.py` address-only.

Validation rules:
Run these before and after any `4_seed_engine/` edit:

```bash
python -B 5_validation/validate_galaxy.py
python -B 5_validation/validate_ships.py
python -B 5_validation/validate_crash_sites.py
python -B 5_validation/validate_ship_appearance.py
python -B 5_validation/validate_first_wave.py
python -B 5_validation/validate_expert_boundaries.py
```

If editing OKF, run:

```bash
python -B tools/validate_okf_bundle.py
```

Protect existing dirty worktree changes; do not revert unrelated files.

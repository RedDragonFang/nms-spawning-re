# Next session: close the divisions-66 gap, port planet radius, and rebuild the prediction tools

Paste everything below the line into a fresh Claude Code session started in this repo.

---

You're continuing a reverse-engineering project that predicts No Man's Sky spawns (planets, ships, crashed ships) offline from a galactic address. On 2026-11-11 the float32 Voronoi block was re-ported, and the whole building-placement path was confirmed unchanged in the current binary. Your job this session:
- Explain why three fixture planets use a much smaller Voronoi lattice.
- Derive planet radius offline.
- Rebuild the two lost prediction tools.

## Start-up (do this first, in order)

1. Read `CLAUDE.md`, `okf/index.md`, the newest section of `okf/log.md`, `okf/open_questions/index.md`, and `okf/findings/voronoi-path-unchanged-current-binary.md`.
2. Confirm the analysis target is unchanged: `md5sum work/bin/NMS.exe` must equal `99d4e94c291ced4dca269b8884572870`. If the Steam copy at `~/.local/share/Steam/steamapps/common/No Man's Sky/Binaries/NMS.exe` differs, the game updated again. Tell me before doing anything else.
3. Baseline the validators from `predictor/`, using `../.venv/bin/python -B`:
   - **Must pass:** `validate_galaxy.py`, `validate_systems.py`, `validate_planet_layout.py`, `validate_system_attributes.py`, `validate_ships.py`, `validate_first_wave.py`, `validate_crash_sites.py` (about 40 s; 14/14 plus the human anchor), `validate_building_table.py`, `validate_ship_appearance.py`.
   - **Expected to fail:** `validate_expert_boundaries.py`, because it needs live planet-attribute captures.
   - Several crash-site gates print `SKIP (fixture lost …)`. That is expected; don't treat it as a pass.
4. Tooling: prefer the PE reader (`tools/pe_reader.py`) and windowed `objdump` for constants and instruction checks.
   - rea works, but it **re-analyzes on the first query**: about 14 minutes, sitting at the 8 GB cap. Budget for that once, batch your rea questions afterward, and **never cancel a rea query**, because cancelling throws the analysis away.
   - See `okf/playbooks/ghidra-memory-capped.md`.

## Hard rules

- **16 GB machine.** Never run Ghidra or rea uncapped, and never run two Ghidra instances at once. Stream pak or memory reads; never load them whole. Run long enumerations as `systemd-run --user -p MemoryMax=1G` units.
- **Never commit** game files, extracted catalogs, decompiler output, or anything under `data/known_spawns/` (my save contains my Steam ID). Check `git status` before every commit.
- **Don't trust earlier conclusions**, including the recovered notes and my own summaries in `okf/`, until a validator or live data confirms them. All crash-site ground truth is still from 5.97.
- **Prefer bounded, deterministic porting.** Time-box any open-ended hunt to about 45 minutes. Bank partial results and record negative results with exact parameters in `okf/`.
- Commit and push in logical steps. Keep the repo-local git identity (GitHub no-reply email).

## Task 1: explain divisions 66 (main task)

In fixture system `0x2700fc164930` (5.97 data), k=0 enumerates at divisions 412 (live radius 98304), and k=1 and k=3 at 546. k=2, k=4 and k=5 match their live mSeeds **only at divisions 66**, which at spacing 250 means radius 15360. The 64-bit matches are exact (6/6), so 66 is right; the open question is why.

| Lead | Where |
|---|---|
| Radius comes from the size class | `FUN_141638d00`: `(2^ceil(log2(x)) - max(1, 2^c - n)) * 32 * 32`, with `n = FUN_1416a2bd0(*(planet+0x3b80))` and `x = FUN_1402c5d80()` (Ghidra lost its argument; check `objdump`). |
| Spacing is overwritten after `Generate` | Look for other writes to `+0x3374` / `+0x33d4`. |
| Planet type matters | The failing planets are types 3, 6 and 3 (see `planet_attrs_groundtruth.json`); the working ones are types 1, 0 and 0. |

Port `planet_radius(planet_seed or size_class)` once it's understood, and gate it: k=0 → 98304, k=1/k=3 → divisions 546, k=2/4/5 → divisions 66. Then replace `FIXTURE_PLANET_RADII` in `validate_crash_sites.py` with the derived values.

## Task 2: rebuild the prediction tools

- **`tools/predict_planet_crash_sites.py`**: enumerate the lattice, apply `sector_selector_rng_seed`, then `select_primary_building_for_sector` over `planet_placement_table`. Emit every accepted DistressSignal-class cell (use `spawn_row_building_class`, not a fixed row number) with exact lat/long and the predicted ship class (`ships.select_civilian_model` on the raw mSeed with the scrambled init).
- **`tools/predict_planet_portal.py`**: find the cell-16 (Portal) override-list site.
- The placement table needs planet attributes (`planet_type`, relic gate, water), which are not yet derivable offline. Accept them as inputs, with the fixture values as defaults.
- Gate both tools against the July FIGHTER anchor: planet `0xA019D3E2E567EE72`, radius 98304, Fighter at (+1.22, −61.26), portal at (−3.501, −64.107).

## Task 3: finish the current-binary comparison

- Compare the key-attribute function (5.97 `FUN_141216950`, current `FUN_1413546f0`, 9 KB) with the 5.97 pseudocode in `recovered/nms-spawn-predictor/data/ghidra_exports/pseudocode/`. Save the current decompile under `work/`, normalize `FUN_`/`DAT_` names, and diff mechanically.
- Locate the current ship-descriptor walk (5.97 `FUN_142b1d130` / `FUN_142b20c10` / `FUN_142b1dbb0`) and compare it.
- Add rows to `okf/findings/voronoi-path-unchanged-current-binary.md` or the relevant algorithm concept.

## Needs me (ask, don't block)

- A save with discoveries made **after** the 2026-11-08 update. Re-run `hg_save.py`, `deobfuscate.py` and `extract_ground_truth.py`, and check the new discoveries at 100% before claiming galaxy generation is unchanged.
- A live session. The batched list is in `okf/open_questions/index.md` under "Next live session"; the priority is current-game mSeeds plus radius/divisions on planets of types 0/1, 3 and 6.

## End of session

- Run every validator and `.venv/bin/python tools/okf_check.py` (it must PASS).
- Add a dated entry to `okf/log.md`, and update `okf/open_questions/index.md` and the affected track and algorithm concepts.
- Commit and push.
- Rewrite this file for the following session (keep the same structure) and commit it.
- Give me a short summary: what passes now, what changed versus 5.97, and what you need from me.

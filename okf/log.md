# Log

## 2026-11-11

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

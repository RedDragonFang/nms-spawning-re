# Log

## 2026-11-10

**Initialization** — Project restarted after the original `nms-spawn-predictor` repo and the 238 MB `NMS.exe.c` decompile were lost. Recovered knowledge from three old Claude Code memory folders and 19 Codex session logs: 164 files fully reconstructed, 2 approximate, 30 partial (see [recovery-2026-11-10](/project/recovery-2026-11-10.md)). Built this bundle on OKF v0.2; every recovered claim is `status: draft`.

**Update** — The game updated since the old work: NMS.exe is now 89.5 MB (MD5 `99d4e94c…`) vs 5.97 (MD5 `c3d5eb22…`). All `FUN_` addresses and struct offsets need re-locating ([target-binary](/project/target-binary.md)).

**Update** — First Ghidra analysis was OOM-killed at 3 minutes under an 8 GB cap: about 12 parallel native decompiler processes sit outside the Java heap. Relaunched with `-max-cpu 3` and `MemoryHigh=7G` ([ghidra-memory-capped](/playbooks/ghidra-memory-capped.md)).

**Update** — Found two mis-converted constants in an old note ([old-note-constant-errors](/findings/old-note-constant-errors.md)).

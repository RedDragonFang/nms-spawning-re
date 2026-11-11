# NMS Spawning Reverse Engineering

Goal: reverse-engineer No Man's Sky procedural generation (galaxy/planets, ship spawns, crashed ships, buildings) so spawns can be predicted offline from a portal/universe address.

## Start of every session
1. Read `okf/index.md` and the newest entries in `okf/log.md`.
2. Check the target binary hasn't changed: `md5sum work/bin/NMS.exe` vs the `target-binary` concept in `okf/`. If the game updated, re-pin it in a new folder; do not overwrite the analyzed one.

## Knowledge: OKF v0.2 bundle in `okf/`
- Spec: https://github.com/GoogleCloudPlatform/knowledge-catalog/blob/main/okf/SPEC.md
- Every concept has frontmatter with at least `type`, plus `title`, `description`, `status`, `generated: {by, at}`, and `sources`.
- Claims recovered from the lost 5.97 project are `status: draft` and tagged `recovered-5.97` until re-verified against the current binary. Add a `verified` entry only after a real check (decompile match, validator pass, or live capture). Human-confirmed checks use `human:` actors.
- Record negative results too (what was tried, exact parameters), so they aren't redone.
- Add a dated entry to `okf/log.md` for every session.

## Reverse-engineering setup (16 GB RAM machine — keep it capped)
- Ghidra project: `work/ghidra/NMS.gpr` (`work` → `/var/home/admin/nms-re-work`; Ghidra rejects the apostrophe in this folder's path).
- Never run Ghidra/rea uncapped. Use a systemd user unit: `systemd-run --user -p MemoryHigh=7G -p MemoryMax=8G -p MemorySwapMax=0 ...` with `GHIDRA_HEADLESS_MAXMEM=4G` and `analyzeHeadless ... -max-cpu 3`. Without `-max-cpu`, the parallel native decompiler processes (one per core, outside the Java heap) blew past 8 GB in 3 minutes.
- rea MCP is registered with `REA_GHIDRA_PROJECT_PATH` pointing at the analyzed project, so it doesn't re-analyze.
- Toolchain: Bazzite (immutable) — install via Homebrew/uv, not dnf. `JAVA_HOME=/home/linuxbrew/.linuxbrew/opt/openjdk@21`, Ghidra at `~/.local/share/rea/ghidra_12.1.3`.
- Don't load whole paks, memory regions, or huge decompile dumps at once; stream and grep.

## Working rules
- Port deterministic code first; time-box live-memory hunts.
- Don't trust earlier LLM conclusions (including the recovered notes) without re-checking.
- Game files, decompiler dumps and save files stay in `work/` or ignored `data/` subfolders — never commit them.

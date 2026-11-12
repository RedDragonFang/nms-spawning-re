---
type: Playbook
title: Run Ghidra and rea on NMS.exe within 16 GB
description: The launch recipe that keeps Ghidra from freezing the desktop or being OOM-killed on the 89 MB NMS binary.
tags: [ghidra, rea, tooling, memory]
status: draft
generated:
  by: claude-code/claude-opus-5-5
  at: 2026-11-10T22:50:00-07:00
sources:
  - id: mem-ghidra
    resource: ~/.claude/projects/-var-home-admin-Documents-No-Man-s-Sky/memory/ghidra-memory-cap-and-pyghidra.md
    title: 5.97-era Ghidra memory notes
  - id: rea-docs
    resource: ~/.local/share/rea/rea-9bea563/docs/installation.md
    title: rea installation guide, "Ghidra heap and CPU controls" and "Reuse an existing Ghidra project"
---

# Why

The machine has 15.5 GB of RAM, and the desktop uses about 6–7 GB. Uncapped Ghidra pushed the box into swap and froze the desktop; it was not killed [^mem-ghidra]. Capping fixes the freeze, but the cap must also leave room for Ghidra's native decompiler processes. One runs per analysis thread, and they sit outside the Java heap.

# Recipe (headless analysis)

```bash
W=/var/home/admin/nms-re-work
systemd-run --user --unit=ghidra-nms-analyze --collect \
  -p MemoryHigh=7G -p MemoryMax=8G -p MemorySwapMax=0 \
  -p Nice=10 -p IOSchedulingClass=idle \
  -p StandardOutput=file:$W/ghidra_analyze.log -p StandardError=file:$W/ghidra_analyze.log \
  --setenv=JAVA_HOME=/home/linuxbrew/.linuxbrew/opt/openjdk@21 \
  --setenv=GHIDRA_HEADLESS_MAXMEM=4G --working-directory=$W \
  ~/.local/share/rea/ghidra_12.1.3/support/analyzeHeadless \
  $W/ghidra NMS -import $W/bin/NMS.exe -overwrite -max-cpu 3
```

- `-max-cpu 3` is required. Without it, the 2026-11-10 run reached 8 GB in 3 minutes and was OOM-killed (12 cores, so about 12 decompiler processes).
- `MemoryHigh` throttles and reclaims before `MemoryMax` kills, and the kill only affects the unit.
- systemd units survive the end of an agent session; plain background jobs were killed at session boundaries before.
- Ghidra rejects project paths containing `'`, so the project lives outside the "No Man's Sky…" folder.

# rea

rea 6.8.0 (installed via Homebrew) drives the same Ghidra. It sets `-Xmx` from `GHIDRA_HEADLESS_MAXMEM` (default 2G) and strips `_JAVA_OPTIONS`. The heap setting does not bound total memory, so the rea MCP server also runs inside a capped scope. To skip re-analysis, point it at the analyzed project with `REA_GHIDRA_PROJECT_PATH=/var/home/admin/nms-re-work/ghidra/NMS.gpr` and `REA_GHIDRA_PROGRAM_NAME=NMS.exe` [^rea-docs].

## Project reuse: fixed 2026-11-11

The Homebrew `rea-agents` build (labelled 6.8.0) **has no existing-project support** and silently imported fresh. The source checkout `~/.local/share/rea/rea-9bea563` (same version label, newer build) does. The MCP registration in `~/.claude.json` now runs `~/.local/share/rea/rea-9bea563/scripts/rea.mjs`, with `REA_GHIDRA_PROJECT_PATH`/`REA_GHIDRA_PROGRAM_NAME` set and `TMPDIR=/var/home/admin/nms-re-work/rea-tmp` (backup: `~/.claude.json.bak-2026-11-11`).

- Result: `import_mode: existing-project-private-copy-v1`; a decompile in under 45 s instead of about 14 minutes.
- rea copies the 1 GB `NMS.rep` on each start. `TMPDIR` keeps that copy on disk; the default `/tmp` is tmpfs, i.e. RAM.
- Batch decompiles without MCP: `/var/home/admin/nms-re-work/decomp/dump.sh <addr>...` in a capped `systemd-run` unit (see the 2026-11-11 log). Output `.c` files stay in `work/decomp/`, which is not committed.
- Compare builds with `tools/decomp_diff.py` (address- and temp-normalized text diff) and `tools/decomp_consts.py` (ordered constant skeleton).
- If the Homebrew package is upgraded, re-check before switching back: `grep -rl REA_GHIDRA_PROJECT_PATH <pkg>/dist`.

## What happened before the fix (2026-11-10)

rea **does not reuse** the pre-analyzed `NMS.gpr`. Its Ghidra provider uses an `ephemeral-source-immutable` import, so it re-imports `NMS.exe` into a temporary project and re-runs default auto-analysis on the first query after `open_binary`:

- First query: about 14 minutes, with the rea scope sitting at about 7.5–8.1 GB against its 8 GB cap (desktop RAM available fell to about 1.9 GB). It completed without an OOM kill.
- After that, queries return in seconds for the rest of the MCP session: decompile, xrefs, `search_bytes`, callers.
- **Never cancel a running rea query.** Cancelling discards the temporary database, and the next query re-imports and re-analyzes from scratch (another ~14 minutes).
- The analysis is lost when the MCP server restarts. Budget the 14 minutes once per session, and batch questions after it.

Cheaper routes for many questions, with no Ghidra at all:

- **`.rdata`/`.data` constants:** use a ~30-line PE section reader (map VA → file offset, then `struct.unpack`). It found the face-basis tables, 113/57, 250.0f, the `BuildingClassEnum` reflection table and π/6 directly.
- **Instruction-level checks:** `objdump -d -M intel --start-address=… --stop-address=…` on a small window (system binutils). Use it to check FMA versus scalar SSE, `movd` versus `cvttss2si`, and stack-frame offsets.
- **Locating a function:** find a distinctive constant's address with the PE reader, then `rea xrefs` + `resolve_containing_procedure`, then decompile only that function.

# Tuning a running analysis (2026-11-11, build 26540391)

The 26540391 analysis sat at 8.0 GB against `MemoryHigh=7G`, so it was throttled. Memory pressure stayed around 67–71% for 25+ minutes, close to systemd-oomd's 80% user-slice kill limit. The swap kill limit is 90% of the 7.6 GB zram. Live changes that fixed it, with no restart:

```bash
systemctl --user set-property --runtime <unit> MemoryHigh=7800M
systemctl --user set-property --runtime <unit> MemorySwapMax=2G   # zram; check `oomctl` swap use first
```

Within 45 s, pressure (avg10) fell from about 67% to 4%; the unit used 1.8 GB of zram, and total swap went to 63%. Close Steam and Discord first (about 0.7 GB). Consider starting new runs with `MemoryHigh=7800M -p MemorySwapMax=2G` instead of `MemorySwapMax=0`, watching `oomctl` swap use.

# Other memory rules

- While a capped Ghidra run is analyzing (about 7–8 GB), keep other jobs under about 1 GB. On 2026-11-11 a script holding a 3 GB memory snapshot triggered **systemd-oomd**, which killed the Ghidra unit after 4 minutes. That is system-pressure killing, separate from the unit's own `MemoryMax`.

- Never read whole `.pak` files, whole memory regions or full decompile dumps into RAM; stream them. The old project OOM'd with exit 137 doing this.
- Export pseudocode for targeted functions, not the whole program.

[^mem-ghidra]: 5.97-era notes; the 8G cap with a 4G heap and all analyzers succeeded on the 82 MB binary.
[^rea-docs]: rea docs.

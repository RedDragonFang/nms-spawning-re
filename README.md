# NMS Spawning Reverse Engineering

Research into how No Man's Sky generates planets, ships, crashed ships and other spawns, with the goal of predicting them offline from a galactic address.

- `okf/` — knowledge base in [Open Knowledge Format v0.2](https://github.com/GoogleCloudPlatform/knowledge-catalog/blob/main/okf/SPEC.md). Start at `okf/index.md`.
- `src/nmsre/` — Python ports of the game's generation algorithms.
- `tools/` — extraction, Ghidra and live-capture helpers.
- `work/` — local only (Ghidra project, pinned game binary); not committed.

Analysis uses [rea](https://github.com/morluto/rea) with Ghidra, memory-capped for a 16 GB machine. See `CLAUDE.md`.

No game files, binaries or decompiler output are included in this repository.

---
type: Research Track
title: Game data extraction (HGPAK and MBIN)
description: Reading game paks and MBIN tables; container solved, but libMBIN struct drift and baked Precache bodies blocked clean table decoding.
resource: ../../recovered/nms-spawn-predictor/1_extraction/hgpak.py
tags: [mbin, pak, extraction, recovered-5.97]
status: draft
generated:
  by: claude-code/claude-opus-5-5
  at: 2026-11-10T22:50:00-07:00
sources:
  - id: mem-mbin
    resource: ~/.claude/projects/-var-home-admin-Documents-No-Man-s-Sky/memory/mbin-struct-drift-blocker.md
    title: MBIN blocker notes
  - id: mem-a
    resource: ~/.claude/projects/-var-home-admin-Documents-No-Man-s-Sky/memory/track-a-ship-descriptors.md
    title: HGPAK manifest bug fix
---

- **HGPAK** (`hgpak.py`, recovered complete): a pure-Python reader. Fixed bug: `NMSARC.Precache.pak` uses data-relative offsets, so the manifest end must be found by scanning the path charset, not taken from `min(offset)` [^mem-a].
- **libMBIN drift** (5.97): no released libMBIN matched, and every target failed at its first `List<>` [^mem-mbin]. Field names and order were still recoverable through reflection.
- **Baked Precache bodies**: lists are inline `[ffffffff][count][payload]` or `i64 off + i32 count + 0xAAAAAA01`, with no header, so MBINCompiler cannot read them. Bespoke parsers exist for ship descriptors and `parse_planetbuildingtable.py`.
- **Confirmed**: `GcBuildingDefinitionTable` has 63 `BuildingPlacement` cells, which match the runtime offsets.

Re-check after the update: a newer libMBIN may now match the current game, which would remove this blocker.

[^mem-mbin]: MBIN notes.
[^mem-a]: Track A notes.

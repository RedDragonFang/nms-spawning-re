---
type: Research Track
title: Save-file decoding
description: Decoding NMS .hg saves to extract ground truth (system addresses, planet and ship seeds).
resource: ../../recovered/nms-spawn-predictor/5_validation/hg_save.py
tags: [saves, ground-truth, recovered-5.97]
status: draft
generated:
  by: claude-code/claude-opus-5-5
  at: 2026-11-10T22:50:00-07:00
sources:
  - id: mem-save
    resource: ~/.claude/projects/-var-home-admin-Documents-No-Man-s-Sky/memory/save-decode-and-validation.md
    title: Save decode notes
---

- **Location**: `~/.local/share/Steam/steamapps/compatdata/275850/pfx/drive_c/users/steamuser/AppData/Roaming/HelloGames/NMS/st_<steamid>/save*.hg`.
- **Format**: LZ4 blocks `[u32 0xFEEDA1E5][u32 csize][u32 usize][u32 reserved][payload]` (max chunk `0x80000`), concatenated into UTF-8 JSON with obfuscated keys [^mem-save].
- **Deobfuscation**: the key map comes from libNOM.map (`mapping_mbincompiler.json`).
- **Code**: `hg_save.py` and `deobfuscate.py` were recovered complete. `extract_ground_truth.py` is partial.
- **What a save provides**: about 166 discovered systems with packed address and `VP`, owned ships (seed, class, grid) and player position. Supercharged slots are not persisted.
- **Community data**: nmsce.com (Firebase) has glyph-level records. It is useful only to validate the end of the pipeline.

The save format may have changed with the update; re-check the magic number and key map.

[^mem-save]: Save decode notes.

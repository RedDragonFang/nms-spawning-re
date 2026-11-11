---
type: RE Finding
title: The November 2026 update changed generation data tables
description: The current game's planet building table and ship descriptor trees differ from 5.97 while their file formats and the extraction code still work.
tags: [game-update, mbin, crash-sites, ships]
status: draft
generated:
  by: claude-code/claude-opus-5-5
  at: 2026-11-10T23:05:00-07:00
verified:
  - by: claude-code/claude-opus-5-5
    at: 2026-11-10T23:00:00-07:00
sources:
  - id: parse
    resource: ../../predictor/2_mbin_analysis/parse_planetbuildingtable.py
    title: Baked building-table parser, run on the current Precache pak
  - id: val
    resource: ../../predictor/5_validation/validate_building_table.py
    title: 5.97 expectations (116 BASE + 110 VEHICLECRASH)
---

# Evidence (current binary, extracted 2026-11-10)

| Data | NMS 5.97 | Current |
|---|---|---|
| `NMSARC.Precache.pak` files | 13,824 | 14,907 |
| `planetbuildingtable.mbin` records | 226 (116 BASE, 110 VEHICLECRASH) [^val] | 150 (72 BASE, 78 VEHICLECRASH) [^parse] |
| Fighter descriptor walk, fixture seed `0xf1766bcdcf6d73fe` | 13 parts | 12 parts |

The baked record layout is unchanged: type TkID, `0xAAAAAA01` list marker, variant TkID at +0x20. The parser finds every VEHICLECRASH occurrence in the raw bytes, so the drop from 110 to 78 is a content change, not a parse failure.

# Consequences

- Crash-site predictions that depend on the building table (slot rolls, cell → class) will differ from 5.97 even where the algorithm is unchanged. 5.97 live fixtures are no longer valid ground truth for the current game.
- Galaxy-level generation (system and planet seeds) is verified 196/196 and 157/157 only against a save written **before** the update. Testing it on the current game needs a save with discoveries made after 2026-11-08.
- Ship part counts per family changed; re-validate ship appearance against a live or nmseeds capture.

# Not yet checked

Whether the generation *algorithms* (as opposed to data) changed: re-locate the functions in the [current binary](/project/target-binary.md) and compare them with the 5.97 pseudocode.

[^val]: 5.97 validator expectations.
[^parse]: Current-game parse result.

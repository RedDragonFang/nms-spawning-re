---
type: RE Finding
title: The November 2026 update changed generation data tables
description: The current game's planet building table and ship descriptor trees differ from 5.97 while their file formats and the extraction code still work.
tags: [game-update, mbin, crash-sites, ships]
status: deprecated
superseded_by: hgpak-offset-base-bug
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

> **Superseded 2026-11-11.** The "current" files compared here were read at the wrong pak offset by a reader bug; they were foliage/prop data, not the building table or ship descriptors. Nothing below shows a game change. See [hgpak-offset-base-bug](/findings/hgpak-offset-base-bug.md).

# Evidence (current binary, extracted 2026-11-10)

| Data | NMS 5.97 | Current |
|---|---|---|
| `NMSARC.Precache.pak` files | 13,824 | 14,907 |
| `planetbuildingtable.mbin` records | 226 (116 BASE, 110 VEHICLECRASH) [^val] | 150 (72 BASE, 78 VEHICLECRASH) [^parse] |
| Fighter descriptor walk, fixture seed `0xf1766bcdcf6d73fe` | 13 parts | 12 parts |

The baked record layout is unchanged: type TkID, `0xAAAAAA01` list marker, variant TkID at +0x20. The parser finds every VEHICLECRASH occurrence in the raw bytes, so the drop from 110 to 78 is a content change, not a parse failure.

# Further detail (2026-11-11)

- Re-extracting with system `python3` is byte-identical to the 2026-11-10 extraction, so the inputs are stable.
- Current VEHICLECRASH variants: FLORACLUMP 37, BLANKETCLUMP 16, SPARSECLUMP 11, FOREST 8, ROCKCLUMP 4, **GRASS 2**. The 5.97 notes record only that the first five existed; whether GRASS is new is unknown. Some VEHICLECRASH records carry `HUGEPROPS/HUGEROCK` scene paths.
- The fighter descriptor tree's groups changed: 5.97 walks started `_TRUNK_ / _ACC_ / _BRANCH_ / _LEAF_`, and current walks start `_FROND_ / _ACC_ / _BRANCH_ / _FROND_` with `LODn` suffixes. Seeds `0x0123…` and `0xFEDC…` give 9 parts (5.97: 13).
- `cGcPlanet` building fields shifted +0xE0, but the generation logic is unchanged ([voronoi-path-unchanged-current-binary](/findings/voronoi-path-unchanged-current-binary.md)).
- `GcBuildingClassification` in the current binary has 63 values (reflection table `0x144f8da80`), matching the 63 building-definition cells.

# Consequences

- Crash-site predictions that depend on the building table (slot rolls, cell → class) will differ from 5.97 even where the algorithm is unchanged. 5.97 live fixtures are no longer valid ground truth for the current game.
- Galaxy-level generation (system and planet seeds) is verified 196/196 and 157/157 only against a save written **before** the update. Testing it on the current game needs a save with discoveries made after 2026-11-08.
- Ship part counts per family changed; re-validate ship appearance against a live or nmseeds capture.

# Algorithms

Checked 2026-11-11 for the Voronoi/placement path, Threefry entry and `system_seed` hash: unchanged ([voronoi-path-unchanged-current-binary](/findings/voronoi-path-unchanged-current-binary.md)). Still unchecked: the key-attribute function (`FUN_1413546f0`) and ship-part selection code.

[^val]: 5.97 validator expectations.
[^parse]: Current-game parse result.

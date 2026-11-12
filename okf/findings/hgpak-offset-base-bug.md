---
type: RE Finding
title: HGPAK reader read the wrong bytes for every file
description: hgpak.py added entry offsets to the aligned manifest end; the real rule is stream position = offset - data_start. Every raw extract made with the old reader (building table, all 8 ship descriptor trees) is a window of unrelated data.
resource: ../../predictor/1_extraction/hgpak.py
tags: [pak, extraction, bug, mbin, ships, crash-sites]
status: stable
generated:
  by: claude-code/claude-opus-5-5
  at: 2026-11-11T18:00:00-07:00
verified:
  - by: claude-code/claude-opus-5-5
    at: 2026-11-11T17:55:00-07:00
    method: header check on all 103 paks (lowest entry offset == data_start, and that entry is the path manifest); after the fix 14908/14908 Precache files and 13906/13906 EntitySceneMBIN files start with MBIN magic 0xCCCCCCCC; globals 38/42 (the 4 others are .txt/.csv)
sources:
  - id: hdrs
    resource: ../../predictor/1_extraction/hgpak.py
    title: Fixed reader (data_base = -data_start)
---

# Rule

HGPAK v2: entry `offset` is a position in a virtual space where the decompressed block stream starts at `data_start` (header u64 at +0x28). So **stream position = offset − data_start**. Entry 0 (lowest offset, equal to `data_start` in all 103 paks of build 26540391) is the `\r\n` path manifest itself. Name → entry mapping by `md5(lowercase path)` was already correct (14908/14908 in Precache).

# What the old reader did

It used `aligned(manifest_end) + offset` when `min(offset) < manifest_end` (Precache, MetadataEtc, …). For Precache that is off by `aligned(manifest_end) + data_start` ≈ 1.6 MB, so every `read()` returned a same-sized window from **another file**.

The window happened to land on unchanged bytes before and after build 26540391. Every old extract still appears byte-for-byte in the new pak, 0x60 bytes earlier, because the manifest grew. That is how the bug showed up.

# What was wrong as a result

- `data/crash_sites/raw/planetbuildingtable.mbin` is not the building table. It is a foliage/prop placement table (FLORACLUMP, BLANKETCLUMP, HUGEROCK paths). The "72 BASE / 78 VEHICLECRASH" cardinality and `parse_planetbuildingtable.py` were fitted to it.
- The real `planetbuildingtable.mbin` holds building definitions: SETTLEMENT, SINGLE_WAYPOINT, SHELTER_WAYPOIN, LAND_SHEL_WAYP, ABANDONED, and 314 scene/WFC paths (`WFCBUILDINGS/{STONE,WOOD,FIBREGLASS,BUILDERS}/…`). The current parser finds 0 records in it. This is the likely home of the "missing" 63 building-definition rows.
- All 8 `data/ship_descriptors/raw/*_proc.descriptor.mbin` are wrong. For example, the "dropship" file is a rock/fragment model (`_FRAGM_`, `_ROCK_`), and the real dropship file starts `_COCKPIT_`, `_HULL_`. The `_TRUNK_/_FROND_/_LEAF_` groups seen in "fighter" walks were foliage.
- [update-changed-generation-data](/findings/update-changed-generation-data.md) is therefore an artifact of this bug, not evidence of a game change.

# Not affected

Galaxy/system/planet seeds, Voronoi placement and slot roll ([voronoi-path-unchanged-current-binary](/findings/voronoi-path-unchanged-current-binary.md)): these use the binary and save/live fixtures, not pak extracts.

# Follow-up

Re-extract the building table and ship descriptors with the fixed reader. Rewrite the building-table parser for the real layout. Re-derive the validator expectations in `validate_building_table.py` and the ship descriptor gates.

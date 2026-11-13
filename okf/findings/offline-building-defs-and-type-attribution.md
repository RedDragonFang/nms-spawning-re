---
type: RE Finding
title: Building definitions read offline; site type attribution confirmed against live memory
description: The 63 GcBuildingDefinitionData rows are in the correctly read planetbuildingtable.mbin (0xA0 stride from 0x20). Using them with the ported placement table and slot roll, 895/902 site IDs found in live memory roll "accepted" against 7.6% of random sites, and both human anchors classify consistently.
resource: ../../predictor/4_seed_engine/crash_sites.py
tags: [crash-sites, building-table, slot-roll, type-attribution, current-binary, live-capture]
status: stable
generated:
  by: claude-code/claude-opus-5-5
  at: 2026-11-11T18:15:00-07:00
verified:
  - by: claude-code/claude-opus-5-5
    at: 2026-11-11T18:10:00-07:00
    method: offline table + select_primary_building_for_sector over all site IDs present in two live snapshots (build 26540391, planet 0x7c127f455ba312e8); 895/902 accepted vs 382/5000 random
  - by: human:RedDragonFang
    at: 2026-11-12T21:10:00-07:00
    method: flew to predicted land-accepted DistressSignal site 0xbc8fad15e8e3d333 (-32.83, 102.84) on planet 1, chosen before the visit as the nearest to the confirmed settlement; found a crashed B-class gold Shuttle there. The site ID was in live memory (4 hits, snap-20261112-210736-crash-visit), absent from the 11-11 snapshots
sources:
  - id: defs
    resource: /var/home/admin/nms-re-work/live-26540391/predictions/building_defs_offline.json
    title: 63 parsed rows (local, derived from game data, not committed)
  - id: preds
    resource: /var/home/admin/nms-re-work/live-26540391/predictions/crash_predictions_planet1.json
    title: 422 predicted DistressSignal sites on planet 1
---

# Building definitions offline

The correctly read `metadata/simulation/environment/planetbuildingtable.mbin` (see [hgpak-offset-base-bug](/findings/hgpak-offset-base-bug.md)) holds `BuildingPlacement[63]` at file offset `0x20 + k*0xA0`. That is the same 0xA0 layout as the 5.97 runtime struct, so `tools/dump_runtime_building_defs.parse_entry` decodes it unchanged. Checks:

- exactly 63 MinHeight = −9999.0 at 160-byte spacing;
- `Settlement_Hub` → cluster `SETTLEMENT`, `Settlement_Hub_Builders` → `SETTLEMENT_BUI`, `Abandoned` → hint `ABANDONED`;
- all `Water*` rows have WaterPlacement 3; Portal is override-only (1); GameStartSpawn has 4 overrides;
- restrictions: Sentinel/RobotCamp/Crashed_Swarm need corrupt sentinels, AncientGuardian needs a relic world, CargoDrop/ScrapYard need a scrap world.

This replaces the lost 5.97 runtime capture and lifts the "predict tools blocked" negative result recorded in [voronoi-path-unchanged-current-binary](/findings/voronoi-path-unchanged-current-binary.md). That failure was the reader bug.

# Type attribution check (planet 1 of system 0xa300fc164930)

Inputs: the table is built per cell with `region_placement_table` (building_index is irrelevant to class: class = slot // 10), then `select_primary_building_for_sector(sector_selector_rng_seed(id))`. Assumed: water present, no relic, scrap or corrupt flags, `scene_path_present` false, and cluster cells = `NORMAL_REGION_CLUSTER_CELLS`.

| Test | Result |
|---|---|
| Scanner building (human anchor, site `0xcd653394d72675a9`) | **Beacon** (slot 86), accepted for density index 1–3; disabled for 0 and 4–7 |
| Minor settlement (human anchor, site `0x9cc6cd504f50e3f0`) | **Shop** (slot 50, cluster `SHELTER_WAYPOIN`), accepted for density index 1–3, 5 and 6 |
| All 902 site IDs found in the two live snapshots | **895 accepted** (density index 1, 2 or 3 alike) |
| 5,000 random site IDs | 382 accepted (7.6%) |

So the density index is 1, 2 or 3 (all give identical results here). The in-memory class mix is: Shelter 177, Terminal 114, DamagedMachine 75, Depot 74, Factory 68, MissionTower 62, Debris 56, Observatory 55, Shop 51, RadioTower 51, Abandoned 48, … DistressSignal 1. The 7 rejects are unexplained (overrides? grouped members?).

Open: in-game name ↔ class. Is the "scanner building" really `Beacon` and the "minor settlement" `Shop`? The human labels are from the user; the class names are the enum. Confirm with more anchors.

# 5.97 live crashed ships vs current definitions

The surviving 5.97 fixture (`placed_crashed_ships_runtime.json`, 14 live crashes on 6 planets) classifies with the current offline definitions and slot roll as follows:

- **each planet has exactly one slot-rolled `DistressSignal`** (6/6);
- the crashed freighter → `CrashedFreighter`;
- the other 7 are roll-rejected: one per planet plus the underwater `DISTRESSSCENE_UNDER`.

`DistressSignal` and `WaterDistressSignal` both have `NumOverridesToGenerate = 1`, so the 7 are the override placements. Nothing is misclassified. This holds for every density index except 6.

So each planet has **N rolled crash sites (predicted) + 1 override crash site (not yet predicted)**. Override placement needs the override list/row→cell map (the 5.97 fixture for it was lost).

Gates: `validate_crash_sites.validate_live_site_type_attribution` and `validate_597_crash_fixture_classes`; `validate_building_table` now checks the real rows.

# Crashed-ship prediction (planet 1)

422 sites roll `DistressSignal`, identical for density index 1–3. One, `0xb221d6506aaa42cb` at (2.2862, −154.8015), is also present as a live record. Not yet modelled: terrain acceptance (height/water gates), grouped offsets, overrides, scene-code rejects. So any single predicted site may still be suppressed in-game. 5.97 precedent: pre-predicted sites were found visor-exact 3/3.

# First in-game hit of a pre-predicted crash site (2026-11-12)

Picked from `crash_predictions_planet1.json` before the visit: the `accepted_land` site nearest the confirmed minor settlement, `0xbc8fad15e8e3d333` at (−32.83, 102.84), 8.4 km away, predicted terrain 273.5 m. In game there was a **crashed B-class Shuttle (gold)** at that position. The ID appeared in live memory only after the player approached (4 records at `0xa3628e10`, `0xa3629058`, `0xa36292a0`, `0xb70c86d0`). This confirms the whole chain on build 26540391: Voronoi site → offline placement table → slot roll → DistressSignal → land check.

Not yet predicted: the ship's class (B) and type (Shuttle) and its colours. The snapshot `snap-20261112-210736-crash-visit` (includes the main heap) holds the live crash record for that work.

#!/usr/bin/env python3
"""Validate the offline GcBuildingDefinitionData[63] rows from planetbuildingtable.mbin.

Checks the committed fixture (data/crash_sites/fixtures/building_definitions_offline.json)
for the row layout and for semantics that only the real table has. When the raw
extract is present, it also checks that a fresh parse equals the fixture.

History: until 2026-11-11 this validator checked a "72 BASE / 78 VEHICLECRASH"
catalog. That catalog came from a foliage table read at the wrong pak offset
(okf finding hgpak-offset-base-bug).
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "2_mbin_analysis"))
sys.path.insert(0, str(ROOT / "4_seed_engine"))

from parse_planetbuildingtable import DEFAULT_OUT, DEFAULT_TABLE, parse_table  # noqa: E402
from crash_sites import (  # noqa: E402
    BUILDING_CLASS_NAMES,
    DEFAULT_RUNTIME_DEFS,
    building_cell_allowed,
    building_definition_emits,
    load_building_definitions,
)


def row(entries, name):
    return entries[BUILDING_CLASS_NAMES.index(name)]


def main():
    fixture = json.loads(DEFAULT_OUT.read_text())
    entries = fixture["entries"]
    assert len(entries) == 63 == len(BUILDING_CLASS_NAMES)
    assert all(e["MinHeight"] == -9999.0 for e in entries)

    # Semantics that tie row k to BuildingClassEnum value k.
    assert row(entries, "Settlement_Hub")["ClusterLayout"] == "SETTLEMENT"
    assert row(entries, "Settlement_Hub_Builders")["ClusterLayout"] == "SETTLEMENT_BUI"
    assert row(entries, "Abandoned")["TextureNameHint"] == "ABANDONED"
    water = [n for n in BUILDING_CLASS_NAMES if n.startswith("Water")]
    assert len(water) == 4 and all(row(entries, n)["WaterPlacement"] == 3 for n in water)
    portal = row(entries, "Portal")
    assert portal["NumModelsToGenerate"] == 0 and not any(portal["Density"])
    assert portal["NumOverridesToGenerate"] == 1
    assert row(entries, "GameStartSpawn")["NumOverridesToGenerate"] == 4
    assert row(entries, "DistressSignal")["NumOverridesToGenerate"] == 1
    restricted = {
        BUILDING_CLASS_NAMES[k]: sorted(f for f, v in e["PlanetRestrictions"].items() if v)
        for k, e in enumerate(entries) if any(e["PlanetRestrictions"].values())
    }
    assert restricted == {
        "SentinelDistressSignal": ["RequiresCorruptSentinels"],
        "AbandonedRobotCamp": ["RequiresCorruptSentinels"],
        "AncientGuardian": ["RequiresRelicWorld"],
        "CargoDrop": ["RequiresScrapWorld"],
        "ScrapYard": ["RequiresScrapWorld"],
        "Crashed_Swarm": ["RequiresCorruptSentinels"],
    }, restricted
    assert len(fixture["building_files"]) >= 300
    print("offline GcBuildingDefinitionData[63] layout + semantics: PASS")

    # The engine loads the same rows, and the predicates run on them.
    defs = load_building_definitions()
    assert len(defs) == 63
    sample = defs[BUILDING_CLASS_NAMES.index("DistressSignal")]
    assert building_cell_allowed(sample)
    assert building_definition_emits(
        sample, building_index=20, probability=0.5, planet_building_type=0,
        generation_mode=0, density_index=1,
    )
    source = "runtime capture" if DEFAULT_RUNTIME_DEFS.exists() else "offline fixture"
    print(f"building definitions load into crash_sites ({source}): PASS")

    if DEFAULT_TABLE.exists():
        fresh = parse_table()
        assert fresh["entries"] == entries, "fixture is stale; re-run 2_mbin_analysis/parse_planetbuildingtable.py"
        assert fresh["building_files"] == fixture["building_files"]
        print("building table fixture determinism (fresh parse == fixture): PASS")
    else:
        print("building table fixture determinism: SKIP (no raw extract; run the fixed hgpak extractor)")


if __name__ == "__main__":
    main()

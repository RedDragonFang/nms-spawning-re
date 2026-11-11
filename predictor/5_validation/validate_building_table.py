#!/usr/bin/env python3
"""Validate the bespoke planetbuildingtable.mbin catalog parse (Track B item 3).

Game-free and reproducible: re-parses the baked Precache body and checks it
against the committed fixture and the independently-validated VEHICLECRASH scan.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "2_mbin_analysis"))
sys.path.insert(0, str(ROOT / "4_seed_engine"))

from parse_planetbuildingtable import parse_table, DEFAULT_OUT  # noqa: E402
from crash_sites import (  # noqa: E402
    DEFAULT_RUNTIME_DEFS,
    building_cell_allowed,
    building_definition_emits,
    load_runtime_building_defs,
    scan_vehiclecrash_filename_entries,
)


def main():
    catalog = parse_table()
    recs = catalog["records"]

    # cardinality: matches GcBuildingDefinitionTable's two real building types.
    # Current game (post 2026-11-08 update). History: NMS 5.97 had
    # {"BASE": 116, "VEHICLECRASH": 110}, 226 records.
    assert catalog["type_counts"] == {"BASE": 72, "VEHICLECRASH": 78}, catalog["type_counts"]
    assert len(recs) == 150

    # VEHICLECRASH records must agree with the independently-validated needle scan
    # (count and variant multiset) -- two parsers, one ground truth.
    cat_vc = sorted(r["variant"] for r in recs if r["building_type"] == "VEHICLECRASH")
    scan_vc = sorted(e.variant for e in scan_vehiclecrash_filename_entries())
    assert len(cat_vc) == 78, len(cat_vc)
    assert cat_vc == scan_vc, "catalog vs needle-scan VEHICLECRASH variants differ"
    assert {"FLORACLUMP", "SPARSECLUMP", "BLANKETCLUMP", "FOREST", "ROCKCLUMP"} <= set(cat_vc)

    # BASE decorator records expose their scene resources inline (a minority
    # store the path in an out-of-span baked sub-list). VEHICLECRASH records
    # carry placement params, not a decorator scene path.
    base = [r for r in recs if r["building_type"] == "BASE"]
    base_with_scene = [r for r in base if r["scene_paths"]]
    distinct = {p for r in recs for p in r["scene_paths"]}
    # Current game: 68 of 72 BASE records carry inline scenes, 42 distinct paths.
    # History: NMS 5.97 had >= 100 of 116 and >= 45 distinct.
    assert len(base_with_scene) >= 65, len(base_with_scene)
    assert len(distinct) >= 40, len(distinct)
    assert any(p.endswith(".SCENE.MBIN") for p in distinct)

    # every record exposes a raw (unmapped) float param block
    assert all(isinstance(r["raw_params"], list) and r["raw_params"] for r in recs)

    # determinism: committed fixture must equal a fresh parse
    assert DEFAULT_OUT.exists(), f"missing fixture {DEFAULT_OUT}"
    on_disk = json.loads(DEFAULT_OUT.read_text())
    assert on_disk["records"] == recs, "committed catalog fixture is stale; re-run the parser"

    # --- live-captured runtime GcBuildingDefinitionData[63] (Track B item 3) ---
    if DEFAULT_RUNTIME_DEFS.exists():
        defs = load_runtime_building_defs()
        assert len(defs) == 63, len(defs)
        # restriction coverage: the table has corrupt-sentinel / relic / scrap rows
        assert sum(d.restrictions.requires_corrupt_sentinels for d in defs) >= 1
        assert sum(d.restrictions.requires_relic_world for d in defs) >= 1
        assert sum(d.restrictions.requires_scrap_world for d in defs) >= 1
        # sane numeric ranges
        assert all(0 <= d.num_models_to_generate <= 64 for d in defs)
        assert all(all(0.0 <= x <= 1e4 for x in d.density) for d in defs)
        assert sum(d.num_models_to_generate > 0 or any(d.density) for d in defs) >= 40
        # predicates run on real rows without error and stay boolean
        sample = next(d for d in defs if d.num_models_to_generate > 0)
        assert isinstance(building_cell_allowed(sample), bool)
        assert isinstance(
            building_definition_emits(
                sample, building_index=5, probability=0.0, planet_building_type=0,
                generation_mode=0, density_index=0,
            ),
            bool,
        )
        print("runtime GcBuildingDefinitionData[63] capture (restrictions+predicates): PASS")
    else:
        print("runtime GcBuildingDefinitionData[63] capture: SKIP (no fixture; run dumper in-game)")

    print("planetbuilding catalog cardinality (72 BASE / 78 VEHICLECRASH, current game): PASS")
    print("catalog vs VEHICLECRASH needle-scan agreement: PASS")
    print("BASE scene-path coverage: PASS")
    print("catalog fixture determinism: PASS")


if __name__ == "__main__":
    main()

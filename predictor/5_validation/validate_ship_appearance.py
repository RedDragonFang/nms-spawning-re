#!/usr/bin/env python3
"""Regression checks for recovered ship-appearance building blocks.

This validates recovered data and deterministic selection behavior. It does not
claim final seed -> visible appearance parity; that still needs paired live
`cGcSpaceshipComponent+0x2b0` seed and selected scene-node ID fixtures.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "4_seed_engine"))

import descriptors  # noqa: E402


SHIP_PREFIXES = (
    "_COCKPIT", "_CANOPY", "_CACC", "_CONTAINER", "_CARGO",
    "_CARGOSMALL", "_WINGS", "_SUBWINGS", "_THRUSTERS", "_ENGINES",
)


def main():
    fighter_path = (
        ROOT / "data/ship_descriptors/raw/"
        "models__common__spacecraft__fighters__fighter_proc.descriptor.mbin"
    )
    forest = descriptors.parse_file(fighter_path)
    sel_a = descriptors.select(forest, 0x0123456789ABCDEF)
    sel_b = descriptors.select(forest, 0xFEDCBA9876543210)
    sel_c = descriptors.select(forest, 0xF1766BCDCF6D73FE)
    # Current game (post 2026-11-08 update) fighter tree. Self-regression pins on
    # the current extraction, not a live capture.
    # History (NMS 5.97): sel_a/sel_b had 13 parts starting
    #   _TRUNK_D / _ACC_D1 (sel_b: _ACC_DNONE1) / _BRANCH_D3 / _LEAF_D3B,
    # and seed 0xF1766BCDCF6D73FE gave 13 parts.
    assert len(sel_a) == 9, len(sel_a)
    assert len(sel_b) == 9, len(sel_b)
    assert len(sel_c) == 12, len(sel_c)
    assert sel_a != sel_b
    assert sel_a[:4] == [
        {"group": "_FROND_", "id": "_FROND_A1ALOD1"},
        {"group": "_ACC_", "id": "_ACC_EMPTY4LOD2"},
        {"group": "_BRANCH_", "id": "_BRANCH_A1LOD2"},
        {"group": "_FROND_", "id": "_FROND_A1ALOD2"},
    ]
    assert sel_b[:4] == [
        {"group": "_FROND_", "id": "_FROND_A1ALOD1"},
        {"group": "_ACC_", "id": "_ACC_EMPTY1LOD2"},
        {"group": "_BRANCH_", "id": "_BRANCH_A1LOD2"},
        {"group": "_FROND_", "id": "_FROND_A1ALOD2"},
    ]
    assert sel_c[1] == {"group": "_ACC_", "id": "_ACC_A4LOD2"}

    print("ship proc descriptor selection determinism: PASS")
    catalog_path = ROOT / "data/ship_descriptors/nms_5_97_ship_scene_catalog.json"
    live_path = ROOT / "data/ship_descriptors/validation/live_selections.json"
    if not (catalog_path.exists() and live_path.exists()):
        print(
            "ship visible-module catalog coverage: SKIP (5.97 scene catalog and "
            "live_selections.json lost in the 2026-11 data loss; needs a current-game "
            "live capture)"
        )
        print("ship appearance parity status: validation pending")
        return
    catalog = json.loads((
        ROOT / "data/ship_descriptors/nms_5_97_ship_scene_catalog.json"
    ).read_text())
    primary = {item["id"] for item in catalog["files"].values()}
    aliases = set(catalog["aliases"])
    all_ids = primary | aliases
    live = json.loads((
        ROOT / "data/ship_descriptors/validation/live_selections.json"
    ).read_text())["selections"]

    core_ship_ids = set()
    for entry in live[36:42]:
        core_ship_ids.update(
            item for item in entry["ids"] if item.startswith(SHIP_PREFIXES)
        )
    missing = sorted(core_ship_ids - all_ids)
    assert not missing, missing
    assert len(core_ship_ids) == 14

    assert "_COCKPIT_A" in primary
    assert "_COCKPIT_D" in primary
    assert "_CANOPY_B" in primary
    assert "_CONTAINER_C" in primary
    assert "_WINGS_B" in primary
    assert "_ENGINES_A" in primary
    assert "_THRUSTERS_A1" in aliases
    assert "_SUBWINGS_NULL27" in aliases
    print("ship visible-module catalog coverage: PASS")
    print("ship appearance parity status: validation pending")


if __name__ == "__main__":
    main()

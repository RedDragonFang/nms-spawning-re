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
    # Self-regression pins on the real fighter tree (fixed hgpak reader, build
    # 26540391), not a live capture. History: before 2026-11-11 every raw
    # extract was read at the wrong pak offset, so the "fighter" tree here (and
    # in 5.97: _TRUNK_/_BRANCH_/_LEAF_ parts) was a plant descriptor. See okf
    # finding hgpak-offset-base-bug. A 2026-11-11 check of 9 owned ships' predicted
    # parts against a live snapshot was inconclusive (see okf log).
    assert sel_a == [
        {"group": "_ENGINE_", "id": "_ENGINE_D"},
        {"group": "_WINGS_", "id": "_WINGS_I"},
        {"group": "_ACC_", "id": "_ACC_A10"},
        {"group": "_COCKPIT_", "id": "_COCKPIT_D"},
    ], sel_a
    assert sel_b == [
        {"group": "_ENGINE_", "id": "_ENGINE_D"},
        {"group": "_WINGS_", "id": "_WINGS_G"},
        {"group": "_ACC_", "id": "_ACC_A4"},
        {"group": "_COCKPIT_", "id": "_COCKPIT_B"},
    ], sel_b
    assert sel_c == [
        {"group": "_ENGINE_", "id": "_ENGINE_B"},
        {"group": "_WINGS_", "id": "_WINGS_E"},
        {"group": "_ACC_", "id": "_ACC_NONE2"},
        {"group": "_COCKPIT_", "id": "_COCKPIT_D"},
    ], sel_c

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

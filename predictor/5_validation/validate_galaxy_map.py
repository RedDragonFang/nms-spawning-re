#!/usr/bin/env python3
"""Galaxy-map port vs the game's own region generator (emulated), build 26540391."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "4_seed_engine"))

import galaxy_map  # noqa: E402


def validate_galaxy_region_counts():
    fx = json.loads((ROOT / "data/galaxy/region_counts_emulated_26540391.json").read_text())
    rows = fx["save"] + fx["random"]
    bad = [(r, galaxy_map.region_system_count(r[1], r[2], r[3], r[0]))
           for r in rows if galaxy_map.region_system_count(r[1], r[2], r[3], r[0]) != r[4]]
    assert not bad, bad[:5]
    print(f"galaxy region system counts vs emulated game: PASS ({len(rows)} regions exact)")


def validate_home_region():
    # Home region (-1744, -4, 356): live system 211 exists, count 220 (emulated).
    assert galaxy_map.region_system_count(-1744, -4, 356) == 220
    segs = galaxy_map.path_segments(-1744, -4, 356)
    assert len(segs) == 8
    print("galaxy home region (count 220, 8 transit segments): PASS")


if __name__ == "__main__":
    validate_home_region()
    validate_galaxy_region_counts()

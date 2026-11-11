#!/usr/bin/env python3
"""Regression checks for expert endpoints around unfinished tracks."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "4_seed_engine"))

from predictor import (  # noqa: E402
    predict_first_wave_status,
    predict_crash_sites,
    predict_known_crash_site,
    predict_ship_appearance_status,
)


def main():
    crash = predict_known_crash_site({
        "planet_base": "0x0123456789ABCDEF",
        "slot_index": 2,
    })
    assert crash["crashed_ship_seed_hex"] == "0xB1381E8C8B7F4068"
    assert crash["human_verification"]["crashed_ship_seed_predicted_for_known_slot"]
    assert not crash["human_verification"]["crash_site_position_predicted"]

    crash_sites = predict_crash_sites({
        "universe_address": "0x00002700FC164930",
        "include_ship_roster": False,
    })
    assert crash_sites["planet_attributes_captured"]
    assert crash_sites["known_site_catalog"]["record_count"] == 14
    assert crash_sites["known_site_catalog"]["positioned_count"] == 4
    assert crash_sites["known_site_catalog"]["model_counts"]["FIGHTER"] == 6
    assert [p["generated_building_count"] for p in crash_sites["planets"]] == [
        223, 224, 229, 223, 187, 223,
    ]
    assert [p["crash_site_count"] for p in crash_sites["planets"]] == [
        2, 4, 2, 2, 2, 2,
    ]

    fighter_sites = predict_crash_sites({
        "universe_address": "0x00002700FC164930",
        "include_ship_roster": False,
        "ship_model": "FIGHTER",
    })
    assert fighter_sites["known_site_catalog"]["filtered_count"] == 6
    assert fighter_sites["known_site_catalog"]["positioned_count"] == 2
    assert all(
        site["ship_model"] == "FIGHTER"
        for planet in fighter_sites["planets"]
        for site in planet["sites"]
    )

    first_wave = predict_first_wave_status({"context": "space_station_reload"})
    assert first_wave["predicted"] is False
    assert first_wave["known_static_path"]["seed_label"] == "SHIP_SEED"

    appearance = predict_ship_appearance_status({
        "ship_seed": "0x0123456789ABCDEF",
        "ship_type": 2,
    })
    assert appearance["predicted"] is False
    assert appearance["ship_seed_hex"] == "0x0123456789ABCDEF"
    assert appearance["catalog"]["files"] >= 160
    assert "_WINGS_B" in appearance["validated_core_live_ids"]

    print("expert crash-site known-slot endpoint: PASS")
    print("expert crash-site offline catalog/filter endpoint: PASS")
    print("expert first-wave boundary endpoint: PASS")
    print("expert ship-appearance boundary endpoint: PASS")


if __name__ == "__main__":
    main()

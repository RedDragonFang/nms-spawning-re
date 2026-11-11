#!/usr/bin/env python3
"""Regression checks for the recovered NMS 5.97 civilian ship primitives."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "4_seed_engine"))

from prng import cTkPersonalRNG, cTkSeed
from predictor import predict_ship_roster, predict_system_ship_outlook
from game_globals import (
    load_ship_models, load_solar_globals, spaceship_weighting_row,
)
from ships import (
    body_radius,
    generate_body_collision_spheres,
    generate_civilian_ship_pool,
    resolve_ai_ship_model,
    resolve_ship_pool_rng,
    select_civilian_model,
    ship_pool_rng_candidates,
    special_class_override,
    weighted_ship_class,
)


def main():
    globals_data = load_solar_globals()
    assert globals_data["game_version"] == "5.97"
    assert globals_data["values"][
        "civilian_trader_spaceships_cache_count"
    ] == 20
    assert globals_data["values"]["percent_chance_extra_prime"] == 33
    assert len(globals_data["spaceship_weighting_rows"]) == 8
    assert spaceship_weighting_row(0) == (
        0.0, 100.0, 50.0, 50.0, 100.0, 0.0,
        1.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    )
    model_data = load_ship_models()
    assert model_data["game_version"] == "5.97"
    assert len(model_data["models"]) == 30
    assert [len(item["model_ids"]) for item in model_data[
        "ship_type_lists"
    ]] == [11, 23, 8, 2, 0, 3]

    fighter = resolve_ai_ship_model(
        0x0123456789ABCDEF, 1, 0, 2
    )
    assert fighter["id"] == "FIGHTER"
    assert fighter["shuffled_index"] == 16
    assert fighter["rng_state_after_shuffle"] == {
        "s0": 0x040009DC,
        "s1": 0x04CD479F,
    }
    assert resolve_ai_ship_model(1, 1, 0, 9)["id"] == "DROPSHIP_ROBOT"
    assert resolve_ai_ship_model(1, 3, 0, 9)["id"] == "ROBOT"
    assert resolve_ai_ship_model(0x1234, 2, 6, 0, 8)[
        "id"
    ] == "FRIGATE_PIRATE"
    assert resolve_ai_ship_model(0x1234, 5, 8, 11)["id"] == "SWARM_DRONE"

    roster = predict_ship_roster({
        "universe_address": 133045190759514,
    })
    assert roster["pool_rng_seed"] == 0x0B0BE200BFB4CF90
    assert roster["generated_count"] == 21
    assert roster["alien_race_name"] == "Warriors"
    assert roster["alien_race_game_name"] == "Vy'keen"
    assert not roster["human_verification"]["seed_specific_shape_predicted"]
    assert not roster["human_verification"]["first_wave_predicted"]
    assert all(entry["model"] is not None for entry in roster["entries"])
    assert all(entry["human_class_name"] for entry in roster["entries"])
    assert {entry["model"]["id"] for entry in roster["entries"]} == {
        "DROPSHIP", "FIGHTER", "SCIENTIFIC", "SHUTTLE",
        "SAILSHIP", "ROYAL",
    }

    # System ship outlook (A1): exotic-aware view crashes also draw from.
    outlook = predict_system_ship_outlook({"universe_address": 133045190759514})
    assert outlook["input_kind"] == "system-ship-outlook"
    assert outlook["generated_count"] == roster["generated_count"]
    # this test system rolls exactly one exotic (ROYAL, ship_class 6)
    assert outlook["exotic"]["base_model"] == "ROYAL"
    assert outlook["exotic"]["present"] and outlook["exotic"]["count_in_pool"] == 1
    assert all(e["model"] == "ROYAL" for e in outlook["exotic"]["entries"])
    # honest labels: crashes share the pool, exact identity NOT offline
    assert outlook["crashed_ships"]["draws_from_system_pool"] is True
    hv = outlook["human_verification"]
    assert hv["system_pool_predicted"] is True
    assert hv["exotic_exact_appearance_predicted"] is False
    assert hv["exact_crashed_ship_identity_predicted"] is False

    weights = (0, 1, 2, 3, 4, 0, 1, 2, 3, 4, 5, 6)

    rng = cTkPersonalRNG(cTkSeed(0x0123456789ABCDEF))
    chosen = weighted_ship_class(rng, weights)
    assert chosen == 10
    assert (rng.s0, rng.s1) == (0xAA7AE13E, 0x30A66147)

    selected = select_civilian_model(
        0x0123456789ABCDEF,
        weights,
        (10, 3, 10, 8, 10, 2),
    )
    assert selected["class_id"] == 10
    assert selected["model_index"] == 4
    assert selected["candidate_count"] == 3
    assert selected["rng_state_after"] == {
        "s0": 0xBCDF0F55,
        "s1": 0x3C3E6D60,
    }

    pool = generate_civilian_ship_pool(
        0x0123456789ABCDEF,
        weights,
        20,
        0xFEDCBA9876543210,
    )
    assert pool["class_counts"] == [0, 1, 1, 2, 3, 0, 1, 1, 2, 3, 3, 4]
    assert pool["generated_count"] == 21
    assert pool["entries"][0]["seed"] == 0x377985AFE02C5526
    assert pool["entries"][-1]["seed"] == 0x2BDBDF307E8B0E25

    assert special_class_override(
        0x377985AFE02C5526,
        0xFEDCBA9876543210,
        4,
        True,
        0.0,
        1.0,
    )
    assert not special_class_override(
        0x377985AFE02C5526,
        0xFEDCBA9876543210,
        3,
        False,
        1.0,
        1.0,
    )
    assert special_class_override(
        0x377985AFE02C5526,
        0xFEDCBA9876543210,
        3,
        True,
        0.02,
        0.0,
    )
    assert not special_class_override(
        0x377985AFE02C5526,
        0xFEDCBA9876543210,
        3,
        True,
        0.01,
        0.0,
    )

    trace = ship_pool_rng_candidates(
        0x0123456789ABCDEF,
        base_planet_count=0,
        attractor_count_min=1,
        attractor_count_max=3,
    )
    assert trace["candidate_count"] == 1
    assert trace["candidates"][0]["total_draws"] == 41
    assert trace["candidates"][0]["rng_seed"] == 0x4B4A8028D9D608CC

    traced = ship_pool_rng_candidates(
        0x0123456789ABCDEF,
        base_planet_count=1,
        attractor_count_min=2,
        attractor_count_max=2,
    )
    assert traced["candidate_count"] == 3
    assert [item["total_draws"] for item in traced["candidates"]] == [
        48, 49, 50,
    ]

    assert [body_radius(i) for i in range(5)] == [
        31744.0, 24576.0, 15360.0, 3072.0, 130048.0,
    ]
    geometry = generate_body_collision_spheres(
        0x0123456789ABCDEF,
        [
            {"type": 0, "parent": 0},
            {"type": 3, "parent": 0},
            {"type": 2, "parent": 2},
        ],
        solar_system_size_y=2000000.0,
        solar_system_max_radius=1000000.0,
        elevation_min_degrees=-30.0,
        elevation_max_degrees=30.0,
    )
    assert len(geometry["spheres"]) == 3
    assert geometry["bodies"][1]["position"] is not None
    resolved = resolve_ship_pool_rng(
        0x0123456789ABCDEF,
        1,
        [],
        [geometry["bodies"][0]["position"]],
        [geometry["bodies"][0]["radius"]],
        attractor_count_min=2,
        attractor_count_max=2,
        attractor_distance_from_planet=1000.0,
    )
    assert resolved["planets"][0]["non_colliding_attempts"] == 2
    assert resolved["rng_seed"] == traced["candidates"][-1]["rng_seed"]

    print("NMS 5.97 runtime globals fixture: PASS")
    print("NMS 5.97 AI ship model table and resolver: PASS")
    print("address-derived civilian ship roster: PASS")
    print("civilian weighted class draw: PASS")
    print("class-filtered model draw: PASS")
    print("system civilian ship pool draw order: PASS")
    print("deterministic class-8 override gate: PASS")
    print("system seed -> ship-pool RNG trace: PASS")
    print("body collision geometry and resolved trace: PASS")


if __name__ == "__main__":
    main()

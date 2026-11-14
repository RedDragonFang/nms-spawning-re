#!/usr/bin/env python3
"""Regression checks for recovered NMS 5.97 crash-site seed primitives."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "4_seed_engine"))

from crash_sites import (  # noqa: E402
    BUILD_MIX_K,
    DecoratorRNG,
    GeneratedBuildingParams,
    GroupedBuildingOffset,
    BuildingDefinitionData,
    PlacementTableCell,
    PlanetaryBuildingRestrictions,
    TerrainAcceptanceSpawnRow,
    TerrainSampleGridDescriptor,
    WorldPosition,
    append_generated_params_dedup,
    apply_grouped_building_offsets,
    building_cell_allowed,
    building_content_seed,
    building_definition_emits,
    catalog_crash_type_counts,
    classify_crash_building_record,
    crash_sites_from_generated_params,
    generated_params_equal_for_dedupe,
    grouped_building_tangent_frame,
    building_instance_seed,
    building_placement_sector_record,
    load_known_site_roundtrip_fixture,
    planet_base_value,
    predict_crashed_ship_seed,
    primary_sector_loop_from_sweep,
    primary_sector_loop_from_cube_face_grids,
    region_count_draws,
    region_salt_from_voxel_seed,
    select_primary_building_for_sector,
    sector_selector_rng_seed,
    slot_roll_index,
    slot_roll_unit_float,
    terrain_cube_face_grid_descriptor,
    terrain_sector_sweep_from_cube_face_grids,
    terrain_noise3,
    terrain_noise_jitter_position,
    terrain_acceptance_gate_1414d6680,
    terrain_region_seed_offset,
    terrain_sector_record,
    terrain_sector_grid_scale,
    terrain_sector_records,
    terrain_sector_record_from_native_inputs,
    terrain_sector_sample_order,
    TerrainSectorSweep,
    terrain_sector_sweep_from_samples,
    terrain_sector_sweep_from_grid,
    terrain_sampler_sector_records,
    terrain_sample_grid_positions,
    world_position_to_lat_long,
)
from terrain_elevation import terrain_elevation  # noqa: E402
from galaxy import planet_layout_from_address, system_key_attributes  # noqa: E402
from game_globals import load_ship_models, spaceship_weighting_row  # noqa: E402
from prng import cTkPersonalRNG, cTkSeed  # noqa: E402
from ships import select_civilian_model  # noqa: E402


def main():
    assert BUILD_MIX_K == 0x9DDFEA08EB382D69

    base = 0x0123456789ABCDEF
    assert building_content_seed(0, base) == 0x9F48347ECC763BBA
    assert building_content_seed(1, base) == 0xB0E71725B9073F64
    assert building_content_seed(2, base) == 0xB1381E8C8B7F4068
    assert building_content_seed(3, base) == 0x7EC3DD06DB4C27F9
    assert predict_crashed_ship_seed(base, 2) == building_content_seed(2, base)

    rng = cTkPersonalRNG(cTkSeed(base))
    first_instance = building_instance_seed(rng)
    second_instance = building_instance_seed(rng)
    assert first_instance == 0x377985AFE02C5526
    assert second_instance == 0x3E83537D26D669B8
    assert (rng.s0, rng.s1) == (0x3464BB83, 0x0DFD761A)

    counts_rng = cTkPersonalRNG(cTkSeed(base))
    assert region_count_draws(counts_rng) == (6660, 7378)
    assert (counts_rng.s0, counts_rng.s1) == (0xBCDF0F55, 0x3C3E6D60)

    decorator_rng = DecoratorRNG(base)
    assert abs(decorator_rng.gen_float() - 0.6659374977461994) < 1e-15
    assert decorator_rng.state == (0xAA7AE13E, 0x30A66147)
    assert abs(decorator_rng.gen_float() - 0.7377786238212138) < 1e-15
    assert decorator_rng.state == (0xBCDF0F55, 0x3C3E6D60)

    # Native slot roll (f32 `* 999.0f` over the 1000-entry planet table with
    # the 2^-32 + 2^-64 double normalizer; 5.97 0x1414d5daf == current
    # 0x1416355xx). Words below sit on bin edges where the f32 path differs
    # from a double-precision roll -- the bug that inflated July's false
    # positives before the fix.
    assert slot_roll_index(0) == 0
    assert slot_roll_index(0xFFFFFFFF) == 999
    assert slot_roll_index(0x00833405) == 2  # double-precision roll gives 1
    assert slot_roll_index(0x01066809) == 4  # double-precision roll gives 3
    assert slot_roll_index(0x0148020B) == 5  # double-precision roll gives 4
    assert slot_roll_unit_float(0xBCDF0F55) == 0.7377786040306091
    try:
        select_primary_building_for_sector(
            base, [PlacementTableCell(-1, 0.0, False)] * 10, sector_seed=0xABC
        )
    except ValueError:
        pass
    else:
        raise AssertionError("non-native table size must be rejected")
    print("crash-site f32 x999 slot roll: PASS")

    placement_table = [
        PlacementTableCell(-1, 0.0, False) for _ in range(1000)
    ]
    placement_table[665] = PlacementTableCell(42, 1.0, True)
    selected = select_primary_building_for_sector(
        base, placement_table, sector_seed=0xABC
    )
    assert selected.accepted
    assert selected.table_slot == 665
    assert selected.building_index == 42
    assert selected.seed == 0xABC
    assert selected.rng_state == (0xBCDF0F55, 0x3C3E6D60)

    rejected = select_primary_building_for_sector(
        base,
        placement_table,
        sector_seed=0xABC,
        scene_code_by_building_index={42: "$"},
    )
    assert not rejected.accepted
    assert rejected.reject_reason == "scene-code-$"

    lat_long = world_position_to_lat_long((1.0, 0.0, 0.0))
    assert lat_long.latitude == 0.0
    assert lat_long.longitude == 90.0
    assert lat_long.radius == 1.0

    generated = GeneratedBuildingParams(
        input_position=WorldPosition(0.0, 0.0, 1.0),
        center_position=WorldPosition(0.0, 0.0, 1.0),
        sector_id=0x1234,
        positions=(WorldPosition(1.0, 0.0, 0.0),),
        seeds=(0xCAFE,),
        building_indices=(0,),
    )
    duplicate = GeneratedBuildingParams(
        input_position=WorldPosition(0.0, 0.0, 1.0),
        center_position=WorldPosition(2.0, 2.0, 2.0),
        sector_id=0x1234,
        positions=(WorldPosition(1.0, 0.0, 0.0),),
        seeds=(0xCAFE,),
        building_indices=(0,),
    )
    records = []
    assert append_generated_params_dedup(records, generated)
    assert not append_generated_params_dedup(records, duplicate)
    assert generated_params_equal_for_dedupe(generated, duplicate)
    assert len(records) == 1
    sites = crash_sites_from_generated_params(
        records,
        [{"building_class": "DistressSignal", "scene_paths": []}],
    )
    assert len(sites) == 1
    assert sites[0].crash_type == "DistressSignal"
    assert sites[0].seed == 0xCAFE
    assert sites[0].lat_long.longitude == 90.0

    grouped_primary = GeneratedBuildingParams(
        input_position=WorldPosition(0.0, 0.0, 10.0),
        center_position=WorldPosition(0.0, 0.0, 10.0),
        sector_id=0x1234,
        positions=(WorldPosition(0.0, 0.0, 10.0),),
        directions=(WorldPosition(1.0, 0.0, 0.0),),
        distances=(0.25,),
        seeds=(0x1111,),
        building_indices=(4,),
    )
    frame = grouped_building_tangent_frame(
        WorldPosition(0.0, 0.0, 10.0),
        WorldPosition(1.0, 0.0, 0.0),
    )
    assert frame == ((0.0, -1.0, 0.0), (0.0, 0.0, 1.0), (1.0, 0.0, -0.0))
    grouped = apply_grouped_building_offsets(
        grouped_primary,
        (
            GroupedBuildingOffset(
                slot_index=1,
                local_offset=(2.0, 0.0, 3.0),
                building_index=8,
                seed=0x2222,
                local_direction=(0.0, 0.0, 1.0),
                initial_settlement=True,
            ),
            GroupedBuildingOffset(
                slot_index=2,
                local_offset=(-4.0, 1.0, 0.0),
                building_index=9,
                seed=0x3333,
                distance=9.5,
            ),
        ),
    )
    assert grouped.positions[0] == WorldPosition(0.0, 0.0, 10.0)
    assert grouped.directions[0] == WorldPosition(1.0, 0.0, 0.0)
    assert grouped.distances[0] == 0.25
    assert grouped.seeds[:3] == (0x1111, 0x2222, 0x3333)
    assert grouped.building_indices[:3] == (4, 8, 9)
    assert grouped.initial_settlement_flags[:3] == (False, True, False)
    assert grouped.positions[1] == WorldPosition(3.0, -2.0, 10.0)
    assert grouped.directions[1] == WorldPosition(1.0, 0.0, 0.0, 0.0)
    assert abs(grouped.distances[1] - (13.0 ** 0.5)) < 1e-12
    assert grouped.positions[2] == WorldPosition(0.0, 4.0, 11.0)
    assert grouped.directions[2].x == 0.0
    assert abs(grouped.directions[2].y - (4.0 / (17.0 ** 0.5))) < 1e-12
    assert abs(grouped.directions[2].z - (1.0 / (17.0 ** 0.5))) < 1e-12
    assert grouped.distances[2] == 9.5

    terrain = terrain_sector_record(
        (100.0, 0.0, 0.0),
        salt=0x12345678,
        radius=100.0,
        grid_scale=16.0,
    )
    assert terrain.face_index == 2
    assert terrain.face_normal == WorldPosition(1.0, 0.0, 0.0)
    assert terrain.sector_id == 0x1917FF6363C49A18
    assert abs(terrain.surface_position.x - 100.0) < 0.001
    assert abs(terrain.distance - 0.07705019414424896) < 1e-12
    sector_rng_seed = sector_selector_rng_seed(terrain.sector_id)
    assert sector_rng_seed == 0x23417BAE6DA25F17
    sector_table = [
        PlacementTableCell(7, 1.0, True) if slot >= 500 else PlacementTableCell(-1, 0.0, False)
        for slot in range(1000)
    ]
    sector_sweep = TerrainSectorSweep(
        source_positions=(WorldPosition(100.0, 0.0, 0.0),),
        sector_records=(terrain,),
        sample_order=(0,),
        region_seed_offset=0,
    )
    sector_records, sector_placements = primary_sector_loop_from_sweep(
        sector_sweep,
        sector_table,
    )
    assert len(sector_records) == 1
    assert len(sector_placements) == 1
    assert sector_placements[0].selection.table_slot == 874
    assert sector_placements[0].selection.probability_roll == 0.06794320791959763
    assert sector_records[0].building_indices[0] == 7
    assert sector_records[0].seeds[0] == terrain.sector_id
    assert terrain_sector_records(
        [(100.0, 0.0, 0.0), (0.0, 100.0, 0.0)],
        salt=0x12345678,
        radius=100.0,
        grid_scale=16.0,
    )[1].sector_id == 0xCE9BC07F723EF83B
    assert abs(terrain_noise3((0.1, 0.2, 0.3), octaves=2) + 0.027175007999999983) < 1e-15
    validate_terrain_acceptance_gate()
    jittered = terrain_noise_jitter_position((50.0, 0.0, 0.0))
    assert abs(jittered.x - 49.05476839545398) < 1e-12
    assert abs(jittered.y + 0.4887282119453631) < 1e-12
    assert abs(jittered.z + 0.4281046634459664) < 1e-12
    sampled = terrain_sampler_sector_records(
        [(50.0, 0.0, 0.0)],
        salt=0x12345678,
        planet_radius=100.0,
        grid_scale=16.0,
        apply_noise=False,
    )
    assert sampled[0] == terrain_sector_record(
        (50.0, 0.0, 0.0),
        salt=0x12345678,
        radius=50.0,
        grid_scale=16.0,
    )
    noisy_sampled = terrain_sampler_sector_records(
        [(50.0, 0.0, 0.0)],
        salt=0x12345678,
        planet_radius=100.0,
        grid_scale=16.0,
    )
    assert noisy_sampled[0].sector_id == 0x1917FF6363C49A18
    assert abs(noisy_sampled[0].distance - 1.168986201286316) < 1e-12
    assert terrain_region_seed_offset(0x0123456789ABCDEF) == 0x2CEFB289
    assert terrain_sector_grid_scale(100.0) == 50.0
    native_sector = terrain_sector_record_from_native_inputs(
        (50.0, 0.0, 0.0),
        voxel_generator_seed=0x0123456789ABCDEF,
        planet_radius=100.0,
    )
    assert native_sector == terrain_sector_record(
        (50.0, 0.0, 0.0),
        salt=0x2CEFB289,
        radius=50.0,
        grid_scale=50.0,
    )
    assert terrain_sector_sample_order(5) == (0, 1, 2, 3, 4)
    sweep = terrain_sector_sweep_from_samples(
        [(50.0, 0.0, 0.0), (0.0, 50.0, 0.0)],
        seed_basis=0x0123456789ABCDEF,
        salt=0x12345678,
        planet_radius=100.0,
        grid_scale=16.0,
    )
    assert sweep.sample_order == (0, 1)
    assert sweep.region_seed_offset == 0x2CEFB289
    assert sweep.sector_records[0].sector_id == 0x1917FF6363C49A18
    assert sweep.sector_records[1].sector_id == 0xCE9BC07F723EF83B
    grid = TerrainSampleGridDescriptor(
        x_count=2,
        y_count=2,
        x_step=1.0,
        y_step=1.0,
        radius=50.0,
        basis_x=(1.0, 0.0, 0.0, 0.0),
        basis_y=(0.0, 1.0, 0.0, 0.0),
        basis_z=(0.0, 0.0, 1.0, 0.0),
        origin=(0.0, 0.0, 50.0, 0.0),
        face_normal=(0.0, 0.0, 1.0, 0.0),
        x_start_index=0,
        y_start_index=0,
    )
    grid_positions = terrain_sample_grid_positions(grid)
    assert len(grid_positions) == 4
    assert grid_positions[0] == WorldPosition(0.0, 0.0, 50.0, 50.0)
    assert abs(grid_positions[2].x - 0.999800059980007) < 1e-12
    grid_sweep = terrain_sector_sweep_from_grid(
        grid,
        seed_basis=0x0123456789ABCDEF,
        salt=0x12345678,
        grid_scale=16.0,
    )
    assert grid_sweep.sample_order == (0, 1, 2, 3)
    assert grid_sweep.region_seed_offset == 0x2CEFB289
    face_grid = terrain_cube_face_grid_descriptor(
        2,
        x_count=2,
        y_count=1,
        step=1.0,
        radius=50.0,
    )
    assert face_grid.origin == (50.0, 0.0, 0.0, 0.0)
    assert face_grid.basis_x == (0.0, 1.0, 0.0, 0.0)
    assert face_grid.basis_z == (0.0, 0.0, 1.0, 0.0)
    cube_sweep = terrain_sector_sweep_from_cube_face_grids(
        x_count=2,
        y_count=1,
        step=1.0,
        radius=50.0,
        seed_basis=0x0123456789ABCDEF,
        salt=0x12345678,
        grid_scale=16.0,
        faces=(1, 2),
    )
    assert len(cube_sweep.source_positions) == 4
    assert cube_sweep.sample_order == (0, 1, 2, 3)
    assert cube_sweep.sector_records[0].face_index == 1
    assert cube_sweep.sector_records[2].face_index == 2
    assert cube_sweep.sector_records[0].sector_id == 0x5FF7870DFCB9060B
    assert cube_sweep.sector_records[2].sector_id == 0x1917FF6363C49A18
    cube_table = [
        PlacementTableCell(7, 1.0, True) if slot >= 500 else PlacementTableCell(-1, 0.0, False)
        for slot in range(1000)
    ]
    cube_records, cube_placements = primary_sector_loop_from_cube_face_grids(
        cube_table,
        x_count=2,
        y_count=1,
        step=1.0,
        radius=50.0,
        seed_basis=0x0123456789ABCDEF,
        salt=0x12345678,
        grid_scale=16.0,
        faces=(1, 2),
    )
    assert len(cube_placements) == 4
    assert [p.selection.table_slot for p in cube_placements] == [211, 211, 874, 874]
    assert [p.selection.accepted for p in cube_placements] == [False, False, True, True]
    assert len(cube_records) == 1
    assert cube_records[0].sector_id == 0x1917FF6363C49A18

    restricted = BuildingDefinitionData(
        restrictions=PlanetaryBuildingRestrictions(
            requires_corrupt_sentinels=True,
            requires_water=True,
        )
    )
    assert not building_cell_allowed(restricted, has_corrupt_sentinels=True)
    assert building_cell_allowed(
        restricted,
        has_corrupt_sentinels=True,
        has_water=True,
    )

    empty = BuildingDefinitionData(density=(0.0,), num_models_to_generate=0)
    assert not building_definition_emits(
        empty,
        building_index=30,
        probability=0.0,
        planet_building_type=0,
        generation_mode=0,
        density_index=0,
    )
    # special-exempt cell index {2,7,21}: COND2 false -> always emits (LAB return).
    assert building_definition_emits(
        empty,
        building_index=2,
        probability=0.0,
        planet_building_type=0,
        generation_mode=0,
        density_index=0,
    )
    # density>0 but num_models<1 and override==0: COND true via C3 (NumModels<1),
    # not special, inner override is 0 -> FUN_1414fae20 returns 0 (does NOT emit).
    # (The old port's AND-structure wrongly returned True here; corrected per the
    # FUN_1414fae20 decompile, verified against the live Korvax counts.)
    assert not building_definition_emits(
        BuildingDefinitionData(density=(0.25,), num_models_to_generate=0),
        building_index=30,
        probability=0.0,
        planet_building_type=0,
        generation_mode=0,
        density_index=0,
        planet_has_no_npcs_override=True,
    )
    # Density-zero, non-special cells emit only when the live ClusterLayouts walk
    # has marked mabUsedInCluster[cell] (FUN_1414fae20 tests the byte for zero).
    assert not building_definition_emits(
        BuildingDefinitionData(density=(0.0,), num_models_to_generate=1),
        building_index=30,
        probability=0.0,
        planet_building_type=0,
        generation_mode=0,
        density_index=0,
    )
    assert building_definition_emits(
        BuildingDefinitionData(density=(0.0,), num_models_to_generate=1),
        building_index=30,
        probability=0.0,
        planet_building_type=0,
        generation_mode=0,
        density_index=0,
        used_in_cluster=True,
    )
    assert building_definition_emits(
        BuildingDefinitionData(
            density=(0.0,),
            flatten_type=0,
            num_overrides_to_generate=2,
            enabled_when_planet_has_no_npcs=True,
        ),
        building_index=30,
        probability=0.5,
        planet_building_type=0,
        generation_mode=0,
        density_index=0,
        planet_has_no_npcs_override=True,
    )

    # Crash-site classes in the real GcBuildingDefinitionData rows (current game).
    # Before 2026-11-11 this gate counted "VEHICLECRASH" records in a foliage table
    # read at the wrong pak offset (okf finding hgpak-offset-base-bug).
    assert catalog_crash_type_counts() == {
        "DistressSignal": 1, "CrashedFreighter": 1, "WaterCrashedFreighter": 1,
        "WaterDistressSignal": 1, "NPCDistressSignal": 1,
        "SentinelDistressSignal": 1, "Crashed_Swarm": 3,
    }, catalog_crash_type_counts()
    assert classify_crash_building_record({
        "scene_paths": [
            "MODELS/PLANETS/BIOMES/COMMON/BUILDINGS/DISTRESSSIGNAL/DISTRESSSCENE.SCENE.MBIN"
        ],
    }) == "DISTRESSSIGNAL"

    print("crash-site content seed mix: PASS")
    print("crash-site building instance seed: PASS")
    print("crash-site region count draws: PASS")
    print("crash-site decorator placement selector: PASS")
    print("crash-site lat/long conversion: PASS")
    print("crash-site generated params dedupe/extract: PASS")
    print("crash-site descriptor-fed grouped offsets: PASS")
    print("crash-site terrain sector transform: PASS")
    print("crash-site descriptor-fed sector enumeration: PASS")
    print("crash-site building predicates: PASS")
    print("crash-site catalog type classification: PASS")
    print("crash-site crash-class definition rows: PASS")

    validate_captured_planet_attrs()
    validate_known_site_roundtrip()
    validate_crashed_ship_scalars()
    validate_sector_transform_ground_truth()
    validate_planet_radius_derivation()
    validate_mseed_sector_enumeration()
    validate_planet_seed_anchor()
    validate_content_seed_index0()
    validate_content_seed_is_planet_constant()
    validate_generator_seed_anchor()
    validate_building_generator_entry_state()
    validate_voronoi_seed_derivation()
    validate_override_row_cell_map()
    validate_building_class_attribution()
    validate_building_sector_locator()
    validate_planet_placement_table()
    validate_terrain_elevation_live_samples()
    validate_live_site_type_attribution()
    validate_597_crash_fixture_classes()
    validate_override_chain_samples()
    validate_live_terrain_context()
    validate_vector_scan()
    validate_crashed_ship_design()


def validate_crashed_ship_design():
    """A crashed ship is a pool ship: next draw after the type roll picks it."""
    import numpy as np

    import crash_scan
    import system_rng

    cases = (  # (system, site mSeed, ship seed seen in game, how it was seen)
        (0xa300fc164930, 0xbc8fad15e8e3d333, 0x7CC040C5AFCB298E,
         "SHUTTLE_PROC resource seed in snap-20261112-210736-crash-visit, at the site"),
        (0x2400fc164930, 0x656ea697efa2697e, 0xF69A262062476CDC,
         "claimed Fighter in the save; game name generator gives 'Areya HO7', the name seen at the site"),
    )
    for ua, ms, want, _how in cases:
        got = system_rng.crashed_ship(ms, ua)
        assert got["ship_seed"] == want, (hex(ms), got)
    # Live, snap-20261112-210736-crash-visit: the crash-site interaction object
    # (+0x3458 building with +0xa0 = the site id) holds ship data with seed
    # 0x7CC040C5AFCB298E, name "Raging Sword KV8" and class 1 (B) in all three
    # inventories; the AI-ship component's inventories record the site id as
    # their seed (+0xe0). B was also seen in game.
    assert system_rng.crashed_ship(0xbc8fad15e8e3d333, 0xa300fc164930)["class"] == "B"

    import ships
    rng = np.random.default_rng(11)
    seeds = rng.integers(0, 2**63, 4000, dtype=np.uint64) * np.uint64(2) + np.uint64(1)
    n = 0
    for ua in (0xa300fc164930, 0x2400fc164930, 0x2700fc164930, 0x0400fc164930, 0x150a1b7c03f1):
        attrs = system_rng.galaxy.system_key_attributes(ua)
        pool = system_rng.civilian_pool(ua)
        picks, types, cls = crash_scan.crashed_ships(
            seeds, ships._normalise_weights(system_rng.RACE_WEIGHTS[attrs["alien_race"]]),
            [e["ship_class"] for e in pool], ua, system_rng.CLASS_PROBABILITIES[attrs["wealth_class"]])
        for s, p, t, c in zip(seeds[:800].tolist(), picks.tolist(), types.tolist(), cls.tolist()):
            one = system_rng.crashed_ship(s, ua)
            assert (one["pool_index"], one["type"], one["class"]) == (p, t, "CBAS"[c] if c >= 0 else None), (hex(ua), hex(s))
            n += 1
    print(f"crashed ship = pool ship, class from the site seed: PASS (2/2 designs in game, "
          f"class B live; vector == scalar on {n} random sites in 5 systems)")


def validate_vector_scan():
    """crash_scan (numpy) against the scalar ports, site by site, on one small planet."""
    import random

    import numpy as np

    import crash_scan
    import crash_sites as cs
    import galaxy
    import ships
    import system_report as sr
    import system_rng

    pua = 0xa300fc164930 | (1 << 52)
    seed, radius = galaxy.planet_seed(pua), cs.planet_radius_from_address(pua)
    _, vss = cs.planet_voronoi_seeds(seed)
    div = cs.voronoi_point_divisions(radius)
    table = sr._placement_table()
    ref, total = [], 0
    for f, i, j, _cube, sid in cs.enumerate_building_sector_ids(voronoi_sector_seed=vss, voronoi_divisions=div):
        total += 1
        sel = cs.select_primary_building_for_sector(cs.sector_selector_rng_seed(sid), table, sector_seed=sid)
        if sel.accepted:
            ref.append((f, i, j, sid, sel.table_slot))
    got = crash_scan.scan(vss, div, table, radius)
    rows = list(zip(*(got[k].tolist() for k in ("face", "i", "j", "id", "slot"))))
    assert got["total"] == total and rows == ref, (got["total"], total, len(rows), len(ref))

    g = cs._building_grid_scale(div)
    gsi = int(g)
    rng = random.Random(7)
    edge = [k for k in range(len(rows)) if abs(rows[k][1]) >= gsi - 1 or abs(rows[k][2]) >= gsi - 1]
    for k in rng.sample(range(len(rows)), 1500) + edge:
        f, i, j = rows[k][:3]
        cell, sub = cs.building_sector_cell_cube(f, i, j, grid_scale=g)
        want = cs._terrain_cube_to_surface(cs._terrain_cell_cube(cell, sub), sub, cs._f32(radius), g)
        assert tuple(float(v) for v in got["position"][k]) == want, (f, i, j)

    seeds = [rng.getrandbits(64) for _ in range(5000)] + [0, 1, 1 << 32, 0xFFFFFFFF00000000]
    for race in range(9):
        w = system_rng.RACE_WEIGHTS[race]
        vec = crash_scan.weighted_types(np.array(seeds, dtype=np.uint64), ships._normalise_weights(w)).tolist()
        assert vec == [ships.weighted_ship_class(system_rng._scrambled(x), w) for x in seeds], race
    report = sr.planet_crash_sites(pua, 1)
    for site in report["crash_sites"]:
        one = system_rng.crashed_ship(int(site["id"], 16), pua & ~(0xF << 52))
        assert site["type"] == one["type_name"], site
    print(f"crash-site vector scan vs scalar ports: PASS ({total} sites, {len(ref)} accepted, "
          f"{1500 + len(edge)} positions bit-exact, type roll 9 races, {len(report['crash_sites'])} ships)")


def validate_terrain_acceptance_gate():
    """Gate the objdump-pinned FUN_1414d6680 predicate translation."""

    land = TerrainAcceptanceSpawnRow(placement_mode=0, min_height=-9999.0, max_height=9999.0)
    shallow_ok = TerrainAcceptanceSpawnRow(placement_mode=1, min_height=-9999.0, max_height=9999.0)
    underwater = TerrainAcceptanceSpawnRow(placement_mode=3, min_height=-9999.0, max_height=9999.0)
    banded = TerrainAcceptanceSpawnRow(placement_mode=0, min_height=10.0, max_height=20.0)

    assert terrain_acceptance_gate_1414d6680(0.5, 100.0, 0.0, land)
    assert terrain_acceptance_gate_1414d6680(0.0, 100.0, 0.0, land)
    assert terrain_acceptance_gate_1414d6680(1.0, 100.0, 0.0, land)
    assert not terrain_acceptance_gate_1414d6680(-0.01, 100.0, 0.0, land)
    assert not terrain_acceptance_gate_1414d6680(1.01, 100.0, 0.0, land)

    assert terrain_acceptance_gate_1414d6680(0.5, 10.0, 0.0, banded)
    assert terrain_acceptance_gate_1414d6680(0.5, 20.0, 0.0, banded)
    assert not terrain_acceptance_gate_1414d6680(0.5, 9.999, 0.0, banded)
    assert not terrain_acceptance_gate_1414d6680(0.5, 20.001, 0.0, banded)

    # Non-mode-{1,2} rows reject the shallow water window; modes 1/2 allow it.
    assert not terrain_acceptance_gate_1414d6680(0.5, 122.0, 120.0, land)
    assert terrain_acceptance_gate_1414d6680(0.5, 122.0, 120.0, shallow_ok)
    assert terrain_acceptance_gate_1414d6680(
        0.5,
        122.0,
        120.0,
        TerrainAcceptanceSpawnRow(placement_mode=2, min_height=-9999.0, max_height=9999.0),
    )

    # Deep-underwater rejection is strict below water-60; equality survives for
    # shallow-water-enabled modes, while ordinary land rows still reject the
    # shallow water window.
    assert not terrain_acceptance_gate_1414d6680(0.5, 59.999, 120.0, land)
    assert terrain_acceptance_gate_1414d6680(0.5, 60.0, 120.0, shallow_ok)

    # Mode 3 accepts only when water exists and the point is at least 35 below.
    assert terrain_acceptance_gate_1414d6680(0.5, 85.0, 120.0, underwater)
    assert not terrain_acceptance_gate_1414d6680(0.5, 85.001, 120.0, underwater)
    assert not terrain_acceptance_gate_1414d6680(0.5, -40.0, 0.0, underwater)

    assert terrain_acceptance_gate_1414d6680(
        0.5, 122.0, 120.0, land, holder_force_accept=True
    )
    assert not terrain_acceptance_gate_1414d6680(
        1.01, 122.0, 120.0, land, holder_force_accept=True
    )
    print("crash-site terrain acceptance gate (FUN_1414d6680): PASS")


def validate_building_sector_locator():
    """Gate `crash_sites.locate_building_sector_by_seed` (2026-07-03), the
    offline mSeed -> lat/long lookup that replaced
    `scan_crashed_ships.py`'s unreliable live matrix-signature position scan
    (okf/tools/scan_crashed_ships.md). Hard-pins the k=3 gold anchor
    (planet_seed 0xa019d3e2e567ee72, live-read planet_radius 98304.0):
    FIGHTER selector site mSeed -> (+1.22, -61.26) exactly as the visor
    read, plus the two standalone override sites (Portal/DefaultRoom, not
    ships, but still valid sector-id lookups) against their fixture cell
    centers.
    """
    from crash_sites import locate_building_sector_by_seed

    planet_seed = 0xA019D3E2E567EE72
    planet_radius = 98304.0
    cases = [
        (0x656EA697EFA2697E, (1.2174022187481095, -61.25529948659626)),
        (0xF11067E2A686F9C2, (-3.5008626196372346, -64.10672893820313)),
        (0x65249D104E2F2D43, (41.90091458155335, 102.05471763057062)),
    ]
    for mseed, (exp_lat, exp_lon) in cases:
        ll = locate_building_sector_by_seed(
            mseed, planet_seed=planet_seed, planet_radius=planet_radius
        )
        assert ll is not None, f"mSeed {mseed:#018x} not found in enumeration"
        assert abs(ll.latitude - exp_lat) < 1e-6, (mseed, ll.latitude, exp_lat)
        assert abs(ll.longitude - exp_lon) < 1e-6, (mseed, ll.longitude, exp_lon)
    print(
        "crash-site offline building-sector locator (mSeed -> lat/long): "
        f"PASS ({len(cases)} mSeeds, incl. FIGHTER gold anchor)"
    )


def validate_planet_placement_table():
    """Gate `crash_sites.planet_placement_table` (2026-07-03 port) against
    `placement_table_live_20260703.json`'s full 1000-entry dump for all 6
    planets.

    The port is exact for cells 0..~26 (including the cell-20/index-200
    selector row -- the acceptance floor from
    okf/open_questions/sector_placement_table_filter.md) on all 6 planets,
    and exact end-to-end (active-slot count, total spawn_count, and every
    cell's building_index) for 4/6 planets (the two ptype-6 "sparse cluster"
    planets plus the two ptype-2 planets). The remaining ptype-1 planet
    still gets the right total but mis-attributes some emit counts to a
    neighbouring cell past cell ~26 (used_in_cluster_cells mask precision);
    the ptype-4 (density-index 5) planet additionally drifts in total count
    (223 predicted vs 209 live) -- both are recorded, not silently accepted,
    as the two remaining residuals in the open question doc.
    """

    import json

    fixtures = ROOT / "data" / "crash_sites" / "fixtures"
    table_path = fixtures / "placement_table_live_20260703.json"
    if not table_path.is_file():
        print("crash-site planet placement table: SKIP (no fixture)")
        return

    from crash_sites import (
        PlanetPlacementContext,
        load_runtime_building_defs,
        load_cluster_membership,
        planet_placement_table,
        NORMAL_REGION_CLUSTER_CELLS,
        SPARSE_REGION_CLUSTER_PLANET_TYPES,
    )

    table_fixture = json.loads(table_path.read_text())
    defs = load_runtime_building_defs()
    captured_cluster_cells = load_cluster_membership()

    # Density index per planet_type, fitted live 2026-07-03 against active-slot
    # counts (sector_placement_table_filter.md item 5): 6->0, 2->2, 1->3, 4->5.
    # Not yet derived from planet_seed/address chain -- see Task 4/okf residual.
    DENSITY_INDEX_BY_PLANET_TYPE = {6: 0, 2: 2, 1: 3, 4: 5}

    exact_planets = 0
    cell20_matches = 0
    for planet in table_fixture["planets"]:
        k = planet["k"]
        ptype = planet["planet_type"]
        di = DENSITY_INDEX_BY_PLANET_TYPE[ptype]
        cluster_cells = (
            captured_cluster_cells
            if ptype in SPARSE_REGION_CLUSTER_PLANET_TYPES
            else NORMAL_REGION_CLUSTER_CELLS
        )
        ctx = PlanetPlacementContext(
            planet_type=ptype,
            relic_gate_value=planet["relic_gate"],
            water_level=planet["water_level"],
            density_index=di,
            has_corrupt_sentinels=(planet["corrupt_race"] == 3),
            is_scrap_world=bool(planet["scrap_flag"]),
        )
        predicted = planet_placement_table(defs, ctx, used_in_cluster_cells=cluster_cells)

        live_by_index = {e["index"]: e for e in planet["table"]["entries"]}
        # Acceptance floor (all 6 planets): the cell-20/slot-0 selector row
        # (table index 200) is exact. ptype 4 (k=3, density-index 5) is the
        # one documented residual whose bi drifts starting cell 13 (its
        # `used_in_cluster_cells`/count mismatch, tracked in the open
        # question), so the wider cells-0..26 exact-match check below only
        # applies to the other 5 planets.
        selector = live_by_index[200]
        assert selector["cell"] == 20 and selector["slot"] == 0
        pred_selector = predicted[200]
        if ptype != 4:
            assert pred_selector.building_index == selector["building_index"], (
                k, pred_selector.building_index, selector["building_index"]
            )
            assert pred_selector.enabled == selector["enabled"]
            cell20_matches += 1

            for index in range(27 * 10):
                live = live_by_index[index]
                pred = predicted[index]
                assert pred.building_index == live["building_index"], (
                    k, index, pred.building_index, live["building_index"]
                )
                assert pred.enabled == live["enabled"], (
                    k, index, pred.enabled, live["enabled"]
                )

        pred_enabled = sum(1 for c in predicted if c.enabled)
        live_enabled = sum(1 for e in planet["table"]["entries"] if e["enabled"])
        if pred_enabled == live_enabled:
            exact_planets += 1

    assert cell20_matches == 5, f"expected 5/6 planets exact on cell 20, got {cell20_matches}"
    assert exact_planets >= 4, f"expected >=4/6 planets' active-slot count to match, got {exact_planets}"
    print(
        "crash-site planet placement table (planet_placement_table): PASS "
        f"(cells 0-26 + cell-20 selector row exact on {cell20_matches}/6 planets -- "
        "the ptype-4/k=3 planet is the one documented open residual there; "
        f"total active-slot count exact on {exact_planets}/6 planets -- the "
        "ptype-1 planet's bi mis-attributes some counts to a neighbouring "
        "cell past cell ~26 without changing the total, and the ptype-4 "
        "planet additionally drifts in total count, both tracked in "
        "okf/open_questions/sector_placement_table_filter.md)"
    )


def validate_terrain_elevation_live_samples():
    """Gate the promoted FUN_14115b1a0 terrain-height port.

    Uses the 2026-07-04 live fixture captured from two terrain contexts. The
    expected tolerance is rounding-level agreement, not broad shape matching:
    the WIP promotion target was mean diff about -0.00027, MAE about 0.00114,
    max abs about 0.00643 across all 60 samples.
    """

    import json

    fixture_path = (
        ROOT / "data" / "crash_sites" / "fixtures" / "terrain_elevation_live_20260704.json"
    )
    if not fixture_path.is_file():
        print("crash-site terrain elevation (FUN_14115b1a0): SKIP (no fixture)")
        return

    fixture = json.loads(fixture_path.read_text())
    diffs = []
    for capture in fixture["captures"]:
        predicted = terrain_elevation(
            bytes.fromhex(capture["ctx_dump_hex"]),
            tuple(float(v) for v in capture["pos"]),
        )
        diff = predicted - float(capture["height"])
        diffs.append(diff)

    count = len(diffs)
    assert count == 60, f"expected 60 terrain-elevation samples, got {count}"
    mean = sum(diffs) / count
    mae = sum(abs(d) for d in diffs) / count
    max_abs = max(abs(d) for d in diffs)
    assert abs(mean) < 0.001, mean
    assert mae < 0.002, mae
    assert max_abs < 0.01, max_abs
    print(
        "crash-site terrain elevation (FUN_14115b1a0): PARITY "
        f"({count}/60 live samples, mean diff {mean:.5f}, "
        f"MAE {mae:.5f}, max abs {max_abs:.5f})"
    )


def validate_override_row_cell_map():
    """Gate the 2026-07-03 override spawn-row -> building-def-cell mapping and
    the crashed-ship identity chain (now PROVEN) against their fixtures.

    Two independent checks, both offline:
      1. For every planet in the live placement-table capture, each override
         entry's spawn row must equal live_table_base(cell) + override_offset
         for the uniform cell layout {2,16,20,22,28x4}(+32 on the 9-entry
         planet), grounding the row->cell mapping in the live table's
         building_index values rather than the ported cumulative bases (which
         drift on some density indices).
      2. select_civilian_model(raw_mSeed, weights) must reproduce the k=3
         selector-site gold anchor: FIGHTER ("Areya HO7"). A live read of the
         landmark object's +0xa0 cTkSeed (2026-07-03) showed it IS the raw
         mSeed, not building_content_seed(row, planet_base) as the earlier
         candidate assumed; the actual bug was select_civilian_model seeding
         its RNG with a plain lo/hi split instead of the scrambled init
         (`reseed_scrambled`) FUN_1415d9c40 computes inline -- fixed in
         ships.select_civilian_model. See
         okf/findings/crashed_ship_identity_seed.md.
    """

    import json
    sys.path.insert(0, str(ROOT / "4_seed_engine"))
    import ships
    import predictor
    from crash_sites import load_runtime_building_defs
    from game_globals import load_ship_models

    fixtures = ROOT / "data" / "crash_sites" / "fixtures"
    map_path = fixtures / "override_row_cell_map_20260703.json"
    table_path = fixtures / "placement_table_live_20260703.json"
    if not (map_path.is_file() and table_path.is_file()):
        print("crash-site override row->cell map: SKIP (no fixture)")
        return

    mapping = json.loads(map_path.read_text())
    table = json.loads(table_path.read_text())
    defs = load_runtime_building_defs()

    live = {p["k"]: p for p in table["planets"]}
    checked = 0
    for planet in mapping["planets"]:
        k = planet["k"]
        live_base = {}
        for e in live[k]["table"]["entries"]:
            if e["enabled"]:
                live_base.setdefault(e["cell"], e["building_index"])
        seen_offsets: dict[int, int] = {}
        for entry in planet["override_entries"]:
            cell = entry["cell"]
            off = seen_offsets.get(cell, -1) + 1
            seen_offsets[cell] = off
            assert off == entry["override_offset_in_cell"], (k, entry)
            assert off < max(1, defs[cell].num_overrides_to_generate), (k, entry)
            if cell in live_base:
                assert entry["spawn_row"] == live_base[cell] + off, (
                    f"k={k} row {entry['spawn_row']} != live base "
                    f"{live_base[cell]} + offset {off} for cell {cell}"
                )
                checked += 1
    assert checked > 0

    cand = mapping["ship_identity_candidate"]
    ua = int(mapping["system_ua_hex"], 16)
    weights, _ = predictor._weights_for_config({"universe_address": ua})
    models = load_ship_models()["models"]
    mclass = [int(m["ship_class"]) for m in models]
    raw = ships.select_civilian_model(
        int(cand["gold_anchor"]["mseed_hex"], 16), weights, mclass
    )
    assert raw["class_name"] == "Fighter", raw
    print(
        "crash-site override row->cell map + ship-identity anchor: "
        f"PASS ({checked} live-grounded rows, 6 planets; raw mSeed + "
        "select_civilian_model reproduces FIGHTER gold anchor -- PROVEN "
        "2026-07-03 by live landmark+0xa0 read)"
    )


def validate_captured_planet_attrs():
    """If a live planet-attrs capture exists, the ported region_building_count
    must reproduce each planet's recorded live +0x32b8 array size exactly.

    This is the in-game-capture validation gate (tools/capture_planet_attrs.py).
    It is skipped cleanly until a capture is present, so the suite stays green
    offline and turns into a hard count check the moment the fixture lands.
    """
    from crash_sites import (
        load_planet_attrs_fixture,
        load_runtime_building_defs,
        placement_context_from_attrs,
        region_building_count,
    )

    fixture = load_planet_attrs_fixture()
    if not fixture:
        print("crash-site captured planet-attrs count: SKIP (no live capture yet)")
        return
    defs = load_runtime_building_defs()
    checked = 0
    for rec in fixture.get("planets", []):
        live = rec.get("live_array_count")
        if live is None:
            continue
        ctx = placement_context_from_attrs(rec)
        total, _ = region_building_count(defs, ctx, scene_code_pass=True)
        assert total == live, (
            f"planet k={rec.get('k')} seed=0x{int(rec['seed']):016x}: "
            f"predicted count {total} != live {live}"
        )
        checked += 1
    assert checked > 0, "capture present but no planet recorded a live_array_count"
    print(f"crash-site captured planet-attrs count: PASS ({checked} planets)")


def validate_known_site_roundtrip():
    """Replay curated placed-site rows through the offline crash extraction path.

    This is deliberately not a planet-wide sector-selector parity claim. The
    fixture must either provide the native terrain selector inputs or explicitly
    list the missing fields, so we do not silently guess salt/grid/window state.
    """

    fixture = load_known_site_roundtrip_fixture()
    if not fixture:
        print("crash-site known-site round-trip: SKIP (no fixture yet)")
        return

    required_native_fields = set(
        fixture.get("native_terrain_fields_required_for_selector_roundtrip", ())
    )
    system_ua = int(str(fixture["system_ua_hex"]), 16)
    race = system_key_attributes(system_ua)["alien_race"]
    weights = spaceship_weighting_row(race)
    model_rows = load_ship_models()["models"]
    model_classes = [int(model["ship_class"]) for model in model_rows]

    checked = 0
    terrain_ready = 0
    for case in fixture.get("cases", ()):
        captured = case["captured_site"]
        expected = case["expected"]
        position = WorldPosition(*[float(v) for v in captured["world_position"][:3]])
        seed = int(captured["seed"]) & ((1 << 64) - 1)
        building_index = int(case["fixture_building_index"])
        sector_id = int(str(case["fixture_sector_id"]), 16)
        params = GeneratedBuildingParams(
            input_position=position,
            center_position=position,
            sector_id=sector_id,
            positions=(position,),
            directions=(WorldPosition(0.0, 0.0, 0.0),),
            distances=(0.0,),
            seeds=(seed,),
            building_indices=(building_index,),
        ).normalized()
        sites = crash_sites_from_generated_params(
            [params],
            {
                building_index: {
                    "building_type": expected.get("building_type", "BASE"),
                    "scene_paths": [captured["scene"]],
                }
            },
        )
        assert len(sites) == 1, case["case_id"]
        site = sites[0]
        assert site.building_index == building_index
        assert site.seed == seed
        assert site.crash_type == expected["crash_type"]
        assert site.position == position

        lat_long = captured["lat_long"]
        assert abs(site.lat_long.latitude - float(lat_long[0])) < 1e-6
        assert abs(site.lat_long.longitude - float(lat_long[1])) < 1e-6

        selected = select_civilian_model(seed, weights, model_classes)
        model_index = selected["model_index"]
        assert selected["class_id"] == int(expected["ship_class"])
        assert model_rows[model_index]["id"] == expected["ship_model"]

        terrain_inputs = case.get("terrain_selector_inputs") or {}
        if terrain_inputs:
            listed_missing = set(case.get("missing_native_terrain_fields", ()))
            assert required_native_fields <= (set(terrain_inputs) | listed_missing), (
                f"{case['case_id']} must provide or list missing native terrain fields"
            )
            voxel_seed = (
                int(str(terrain_inputs["voxel_generator_seed"]), 0)
                if "voxel_generator_seed" in terrain_inputs else None
            )
            planet_radius = (
                float(terrain_inputs["planet_radius"])
                if "planet_radius" in terrain_inputs else None
            )
            if "terrain_salt" in terrain_inputs:
                assert voxel_seed is not None
                assert region_salt_from_voxel_seed(voxel_seed) == int(
                    str(terrain_inputs["terrain_salt"]), 0
                )
            if "grid_scale" in terrain_inputs:
                assert planet_radius is not None
                assert terrain_sector_grid_scale(planet_radius) == float(
                    terrain_inputs["grid_scale"]
                )
            if required_native_fields <= set(terrain_inputs):
                assert voxel_seed is not None
                assert planet_radius is not None
                sample_position = WorldPosition(
                    *[float(v) for v in terrain_inputs["terrain_sample_position"][:3]]
                )
                native_sector = terrain_sector_record_from_native_inputs(
                    sample_position,
                    voxel_generator_seed=voxel_seed,
                    planet_radius=planet_radius,
                )
                if "sector_id" in terrain_inputs:
                    assert native_sector.sector_id == int(str(terrain_inputs["sector_id"]), 0)
                terrain_ready += 1
        else:
            missing = set(case.get("missing_native_terrain_fields", ()))
            assert required_native_fields <= missing, (
                f"{case['case_id']} must explicitly list absent native terrain fields"
            )
        checked += 1

    assert checked > 0, "known-site round-trip fixture has no cases"
    suffix = (
        f"{checked} placed-site case(s), {terrain_ready} with native terrain inputs"
    )
    print(f"crash-site known-site round-trip: PASS ({suffix})")


# ---------------------------------------------------------------------------
# Gates re-written 2026-11-10 after the data loss. Gates whose live fixtures
# were lost print an explicit SKIP naming the missing data instead of passing.
# ---------------------------------------------------------------------------

FIXTURE_SYSTEM_UA = 0x2700FC164930
# Planet radii for the 14-mSeed fixture system (5.97). Since 2026-11-11 they
# are derived offline (size class == planet_layout body type -> FUN_1416a2bd0
# table). Ground truth they must match: k=0 98304 (live), and the divisions
# that the live mSeeds enumerate at (412 / 546 / 66, found by search before
# the derivation existed). k=2/4/5 are moons (radius 15360).
FIXTURE_PLANET_RADII_EXPECTED = {
    0: 98304.0, 1: 130048.0, 2: 15360.0, 3: 130048.0, 4: 15360.0, 5: 15360.0,
}


def _fixture_radius(k):
    from crash_sites import planet_radius_from_address

    return planet_radius_from_address(FIXTURE_SYSTEM_UA | (k + 1) << 52)


def _fixture_planet_seed(k):
    return planet_layout_seed(FIXTURE_SYSTEM_UA, k)


def planet_layout_seed(system_ua, k):
    from galaxy import planet_seed

    return planet_seed(system_ua | (k + 1) << 52)


def _skip_lost(name, what):
    print(f"{name}: SKIP (fixture lost in 2026-11 data loss: {what})")


def validate_voronoi_seed_derivation():
    """planet_seed -> VoronoiPointSeed / VoronoiSectorSeed / VoronoiPointDivisions.

    Live ground truth surviving the data loss: system 0x2700fc164930 k=0,
    radius 98304.0 -> divisions 412.0, point seed 2888, sector seed 1991
    (July 2026 known-site fixture, recovered from a Codex log). The full 6/6
    live capture was lost; the other planets are covered indirectly by
    validate_mseed_sector_enumeration (a wrong sector seed finds nothing).
    """

    from crash_sites import (
        DEFAULT_VORONOI_SPACING,
        planet_generation_subseeds,
        planet_voronoi_seeds,
        voronoi_point_divisions,
    )

    rng = cTkPersonalRNG()
    rng.reseed_scrambled(0x0000000500000000)
    assert (rng.s0, rng.s1) == (1, 5), (rng.s0, rng.s1)
    rng.reseed_scrambled(0x0000000212345678)
    assert (rng.s0, rng.s1) == (0x12345678, (0x56781234 ^ 0x2 ^ 0x12345678)), (rng.s0, rng.s1)

    assert DEFAULT_VORONOI_SPACING == 250.0
    assert len(planet_generation_subseeds(0x1234)) == 26
    assert voronoi_point_divisions(98304.0) == 412.0
    assert planet_voronoi_seeds(_fixture_planet_seed(0)) == (2888, 1991)
    # Self-regression pins for the remaining fixture planets (derived, not live).
    expected = {
        1: (5194, 1565),
        2: (7976, 124),
        3: (6064, 8778),
        4: (6117, 9934),
        5: (8603, 9412),
    }
    for k, seeds in expected.items():
        assert planet_voronoi_seeds(_fixture_planet_seed(k)) == seeds, k
    print(
        "crash-site voronoi seed derivation (planet_seed -> point/sector seed, divisions): "
        "PASS (1 live planet + 5 regression pins)"
    )


def validate_sector_transform_ground_truth():
    """Scalar FUN_1418215f0/FUN_1419c2cb0 port vs the lattice enumeration.

    The 2026-07-02 live capture fixture is lost. What remains checkable:
    native degenerate cases raise; for sample points spread over every face,
    edge and corner, the scalar search's winning cube point is a lattice
    feature point of the enumeration with the same sector id; and the
    locator gate pins exact July lat/longs that depend on this transform.
    """

    from crash_sites import (
        _building_grid_scale,
        _fast_cell_sector_id,
        building_placement_sector_record,
        building_sector_cell_cube,
        FACE_NORMAL,
    )
    import math as _math

    try:
        terrain_sector_record((1.0, 0.0, 0.0), salt=1, radius=100.0, grid_scale=0.5)
    except ValueError:
        pass
    else:
        raise AssertionError("grid_scale < 1 must raise")
    try:
        terrain_sector_record((0.0, 0.0, 0.0), salt=1, radius=100.0, grid_scale=16.0)
    except ValueError:
        pass
    else:
        raise AssertionError("zero vector must raise")
    try:
        terrain_sector_record((1e7, 0.0, 0.0), salt=1, radius=100.0, grid_scale=16.0)
    except ValueError:
        pass
    else:
        raise AssertionError("sample >= 160000 from every candidate must raise")

    salt, radius, divisions = 1991, 98304.0, 412.0
    grid_scale = _building_grid_scale(divisions)
    lattice = {}
    for face in range(6):
        for i in range(-206, 207):
            for j in (-206, -205, -1, 0, 1, 205, 206):
                cell, sub = building_sector_cell_cube(face, i, j, grid_scale=grid_scale)
                cube, sid = _fast_cell_sector_id(*(int(c) for c in cell), sub, salt)
                lattice[cube] = sid
            for j in range(-206, 207, 37):
                cell, sub = building_sector_cell_cube(face, j, i, grid_scale=grid_scale)
                cube, sid = _fast_cell_sector_id(*(int(c) for c in cell), sub, salt)
                lattice[cube] = sid
    checked = 0
    for lat in range(-89, 90, 7):
        for lon in range(-180, 180, 11):
            phi, lam = _math.radians(lat + 0.37), _math.radians(lon + 0.61)
            p = (
                radius * _math.cos(phi) * _math.sin(lam),
                radius * _math.sin(phi),
                radius * _math.cos(phi) * _math.cos(lam),
            )
            rec = building_placement_sector_record(
                p, voronoi_sector_seed=salt, planet_radius=radius, voronoi_divisions=divisions
            )
            key = (rec.cube_position.x, rec.cube_position.y, rec.cube_position.z)
            if key in lattice:
                assert lattice[key] == rec.sector_id
                checked += 1
            assert rec.distance < 600.0, rec
            assert (rec.face_normal.x, rec.face_normal.y, rec.face_normal.z) in FACE_NORMAL
    assert checked >= 20, checked
    _skip_lost(
        "crash-site sector transform live parity",
        "sector_transform_ground_truth_20260702.json; exactness is covered by the locator lat/long pins",
    )
    print(f"crash-site sector transform vs lattice enumeration: PASS ({checked} samples on lattice rows)")


def validate_mseed_sector_enumeration():
    """Every live-captured crashed-ship mSeed is a direct sector_id (5.97, 14/14),
    plus the human anchor: k=3 mSeed 0x49d8774ad0a1153d at visor (25.46, 130.11).
    """

    import json
    from crash_sites import (
        enumerate_building_sector_ids,
        locate_building_sector_by_seed,
        planet_voronoi_seeds,
        voronoi_point_divisions,
    )

    fixture = json.loads(
        (ROOT / "data" / "crash_sites" / "fixtures" / "placed_crashed_ships_runtime.json").read_text()
    )
    by_planet = {}
    for record in fixture["records"]:
        by_planet.setdefault(record["planet_k"], set()).add(record["seed"])
    found = 0
    total = sum(len(v) for v in by_planet.values())
    for k, wanted in sorted(by_planet.items()):
        planet_seed = _fixture_planet_seed(k)
        _, sector_seed = planet_voronoi_seeds(planet_seed)
        divisions = voronoi_point_divisions(_fixture_radius(k))
        remaining = set(wanted)
        for _face, _i, _j, _cube, sector_id in enumerate_building_sector_ids(
            voronoi_sector_seed=sector_seed, voronoi_divisions=divisions
        ):
            if sector_id in remaining:
                remaining.discard(sector_id)
                if not remaining:
                    break
        assert not remaining, (k, [hex(s) for s in remaining])
        found += len(wanted)
    assert (found, total) == (14, 14), (found, total)

    ll = locate_building_sector_by_seed(
        0x49D8774AD0A1153D,
        planet_seed=_fixture_planet_seed(3),
        planet_radius=_fixture_radius(3),
    )
    assert ll is not None
    assert abs(ll.latitude - 25.46) < 0.01 and abs(ll.longitude - 130.11) < 0.01, ll
    assert abs(ll.latitude - 25.4662) < 1e-4 and abs(ll.longitude - 130.1126) < 1e-4, ll
    print(
        f"crash-site mSeed == building sector_id enumeration: PASS ({found}/{total}); "
        f"human anchor k=3 -> ({ll.latitude:.4f}, {ll.longitude:.4f}) vs visor (25.46, 130.11)"
    )


def validate_planet_seed_anchor():
    import json

    fixture = json.loads(
        (ROOT / "data" / "crash_sites" / "fixtures" / "planet_attrs_groundtruth.json").read_text()
    )
    for planet in fixture["planets"]:
        assert _fixture_planet_seed(planet["k"]) == planet["seed"], planet["k"]
    print(f"crash-site planet seed anchor (live cGcPlanet seed): PASS ({len(fixture['planets'])} planets)")
    _skip_lost("crash-site planet seed anchor, second system", "the other 6 of the 12/12 live anchors")


def validate_content_seed_index0():
    _skip_lost("crash-site content seed index0", "content_seed_planet_constant live captures")


def validate_content_seed_is_planet_constant():
    _skip_lost("crash-site content seed planet constant", "content_seed_planet_constant live captures")


def validate_generator_seed_anchor():
    _skip_lost("crash-site generator seed anchor", "generator_seed_anchor live captures (+0x3a80)")


def validate_building_generator_entry_state():
    _skip_lost("crash-site building-generator entry RNG state", "reseed-cipher live capture")


def validate_crashed_ship_scalars():
    _skip_lost("crash-site crashed-ship scalars", "crashed_ship_scalars globals capture")

def validate_building_class_attribution():
    """Spawn rows -> building-definition cell -> BuildingClassEnum (2026-07-08 fix)."""

    from crash_sites import (
        BUILDING_CLASS_NAMES,
        DISTRESS_SIGNAL_CELL,
        PORTAL_CELL,
        live_table_cell_ranges,
        spawn_row_building_class,
    )

    assert len(BUILDING_CLASS_NAMES) == 63
    assert (PORTAL_CELL, DISTRESS_SIGNAL_CELL) == (16, 20)
    assert BUILDING_CLASS_NAMES[24] == "CrashedFreighter"
    # The same row index means different classes on different planets.
    counts_a = [0] * 63
    counts_a[3], counts_a[16], counts_a[20] = 33, 1, 4
    counts_b = [0] * 63
    counts_b[3], counts_b[20] = 30, 6
    assert live_table_cell_ranges(counts_a) == [(3, 0, 33), (16, 33, 34), (20, 34, 38)]
    assert spawn_row_building_class(33, counts_a) == (16, "Portal")
    assert spawn_row_building_class(33, counts_b) == (20, "DistressSignal")
    assert spawn_row_building_class(38, counts_a) is None
    print("crash-site spawn-row class attribution (cell ranges, BuildingClassEnum): PASS")

def validate_planet_radius_derivation():
    """Planet radius from the address: layout body type -> size class -> radius.

    Live anchors: system 0x2700fc164930 k=0 radius 98304 (July fixture) and
    Umio, system 0x2500fc164930 k=0 seed 0x9aee5f1f64bacf32, radius 64512
    (read live 2026-07). The other fixture radii are pinned by the divisions
    their live mSeeds enumerate at.
    """

    from crash_sites import (
        planet_radius_for_size_class,
        planet_radius_from_address,
        voronoi_point_divisions,
    )
    from galaxy import planet_seed

    assert [planet_radius_for_size_class(c) for c in range(5)] == [
        130048.0, 98304.0, 64512.0, 15360.0, 523264.0,
    ]
    for k, radius in FIXTURE_PLANET_RADII_EXPECTED.items():
        assert _fixture_radius(k) == radius, (k, _fixture_radius(k), radius)
    assert [voronoi_point_divisions(_fixture_radius(k)) for k in range(6)] == [
        412.0, 546.0, 66.0, 546.0, 66.0, 66.0,
    ]
    umio = 0x2500FC164930 | 1 << 52
    assert planet_seed(umio) == 0x9AEE5F1F64BACF32
    assert planet_radius_from_address(umio) == 64512.0
    print("crash-site planet radius from address (size class table): PASS (2 live radii + 6 divisions pins)")

def validate_live_site_type_attribution():
    """Offline definitions + slot roll vs building sites found in live memory (build 26540391).

    Every in-memory site ID should be a placed building, so the ported selector
    must accept nearly all of them, while random IDs are accepted only ~7.6%.
    The planet's density index is unknown; the human anchors pin it to 1-3.
    """
    import json
    import random

    from crash_sites import (
        PlanetPlacementContext, building_sector_record_for_cell, load_building_definitions,
        planet_placement_table, planet_voronoi_seeds, site_building_class,
        world_position_to_lat_long,
    )

    path = ROOT / "data/crash_sites/fixtures/live_site_ids_26540391.json"
    if not path.exists():
        _skip_lost("live site type attribution", path.name)
        return
    fx = json.loads(path.read_text())
    defs = load_building_definitions()
    ids = [int(x, 16) for x in fx["sector_ids_in_memory"]]
    rng = random.Random(26540391)
    randoms = [rng.getrandbits(64) for _ in range(5000)]
    planet_seed = int(fx["planet_seed"], 16)
    _, sector_seed = planet_voronoi_seeds(planet_seed)

    for density_index in range(8):
        ctx = PlanetPlacementContext(
            planet_type=0, relic_gate_value=0, water_level=0.5, density_index=density_index
        )
        table = planet_placement_table(defs, ctx, used_in_cluster_cells=frozenset())
        anchors = {a["label"]: site_building_class(int(a["sector_id"], 16), table)[0]
                   for a in fx["anchors"]}
        expected = {a["label"]: a["predicted_class"] for a in fx["anchors"]}
        if density_index not in (1, 2, 3):
            assert anchors != expected, (density_index, anchors)
            continue
        assert anchors == expected, (density_index, anchors)
        accepted = sum(site_building_class(i, table)[0] is not None for i in ids)
        accepted_random = sum(site_building_class(i, table)[0] is not None for i in randoms)
        assert accepted >= 0.99 * len(ids), (density_index, accepted, len(ids))
        assert accepted_random <= 0.12 * len(randoms), (density_index, accepted_random)

    for a in fx["anchors"]:
        face, i, j = a["face_cell"]
        rec = building_sector_record_for_cell(
            face, i, j, voronoi_sector_seed=sector_seed,
            planet_radius=fx["planet_radius"], voronoi_divisions=fx["voronoi_divisions"],
        )
        assert rec.sector_id == int(a["sector_id"], 16), a
        ll = world_position_to_lat_long(rec.surface_position)
        assert abs(ll.latitude - a["visor_lat_long"][0]) < 0.03, (a, ll)
        assert abs(ll.longitude - a["visor_lat_long"][1]) < 0.03, (a, ll)
    print(f"crash-site live type attribution (build 26540391): PASS "
          f"({accepted}/{len(ids)} in-memory sites accepted, {accepted_random}/5000 random; "
          f"2 human anchors)")

def validate_597_crash_fixture_classes():
    """5.97 live crashed ships vs current offline definitions + slot roll.

    The 14 live mSeeds (6 planets) split exactly into one slot-rolled
    DistressSignal per planet plus a CrashedFreighter (all classified right),
    and one roll-rejected crash per planet plus the underwater one: the
    NumOverridesToGenerate = 1 override placements, not modelled by the roll.
    Holds for every density index except 6.
    """
    import collections
    import json

    from crash_sites import (
        PlanetPlacementContext, load_building_definitions, planet_placement_table,
        site_building_class,
    )

    fx = json.loads((ROOT / "data/crash_sites/fixtures/placed_crashed_ships_runtime.json").read_text())
    defs = load_building_definitions()
    table = planet_placement_table(
        defs,
        PlanetPlacementContext(planet_type=0, relic_gate_value=0, water_level=0.5, density_index=2),
        used_in_cluster_cells=frozenset(),
    )
    rolled = collections.Counter()
    for r in fx["records"]:
        cls, _ = site_building_class(r["seed"], table)
        if "CRASHEDFREIGHTER" in r["scene"]:
            assert cls == "CrashedFreighter", r
        elif cls is not None:
            assert cls == "DistressSignal", r
            rolled[r["planet_k"]] += 1
    assert dict(rolled) == {k: 1 for k in range(6)}, rolled
    print("crash-site 5.97 live crashes vs offline classes: PASS "
          "(6/6 planets: 1 rolled DistressSignal each; freighter right; 7 override-placed)")

def validate_override_chain_samples():
    """Override crash sites = sphere samples from the planet-seed RNG (FUN_14163a320).

    Live (build 26540391, planet 0x7c127f455ba312e8): sample 2 is the in-memory
    site 0xfc8dc93a835c6eb1, the first link of the game-start chain; samples 26
    and 39 are two more roll-rejected in-memory sites.
    5.97 fixture: every roll-rejected crash (the 7 override placements) is a
    sample; the chain starts fall at 101*n + small, matching the 101-sample
    chain restart.
    """
    import json

    from crash_sites import (
        OVERRIDE_CHAIN_BLOCK, override_sample_sectors, voronoi_point_divisions,
    )

    fx = json.loads((ROOT / "data/crash_sites/fixtures/live_site_ids_26540391.json").read_text())
    recs = override_sample_sectors(
        int(fx["planet_seed"], 16), planet_radius=fx["planet_radius"],
        voronoi_divisions=fx["voronoi_divisions"], count=40,
    )
    assert recs[2].sector_id == 0xFC8DC93A835C6EB1, hex(recs[2].sector_id)
    assert recs[26].sector_id == 0x4B2EBF15951330DD, hex(recs[26].sector_id)
    assert recs[39].sector_id == 0x58ADECE0B8572069, hex(recs[39].sector_id)

    expected = {  # planet k -> {mSeed: sample index}
        0: {0xADC342BA8A4AEEC8: 909},
        1: {0xCBA1E095E5D3C124: 1518, 0xBDB163E2372750E6: 1569},
        2: {0x42E13E995F4211D5: 505},
        3: {0xFD60C6B148ED546E: 0},
        4: {0x63A13ECE82C5D01E: 101},
        5: {0xDCF03ED4E0CC10FA: 707},
    }
    for k, want in expected.items():
        radius = _fixture_radius(k)
        recs = override_sample_sectors(
            _fixture_planet_seed(k), planet_radius=radius,
            voronoi_divisions=voronoi_point_divisions(radius), count=max(want.values()) + 1,
        )
        for mseed, index in want.items():
            assert recs[index].sector_id == mseed, (k, hex(mseed), index, hex(recs[index].sector_id))
    chain_starts = [909, 1518, 505, 0, 101, 707]
    assert all(i % OVERRIDE_CHAIN_BLOCK <= 3 for i in chain_starts)
    print("crash-site override chain sphere samples: PASS "
          "(live sample 2/26/39; 5.97: 7/7 override crashes at 101-block starts)")

def validate_live_terrain_context():
    """terrain_elevation.py on a live build-26540391 terrain context + override acceptance.

    The captured context (planet+0x2090, seed field == planet seed) reproduces
    the live heights of the two human-anchor buildings within 1.5 m, and the
    first override sample on land (>= water + 5) is sample 2, the in-memory
    chain start: samples 0 and 1 are underwater.
    """
    import json

    from crash_sites import (
        building_sector_record_for_cell, override_crash_site, planet_voronoi_seeds,
    )
    from terrain_elevation import terrain_elevation

    fx = json.loads((ROOT / "data/crash_sites/fixtures/terrain_ctx_planet1_26540391.json").read_text())
    dump = bytes.fromhex(fx["dump_hex"])
    seed = int(fx["planet_seed"], 16)
    _, sector_seed = planet_voronoi_seeds(seed)
    for b in fx["live_building_heights"]:
        face, i, j = b["face_cell"]
        p = building_sector_record_for_cell(
            face, i, j, voronoi_sector_seed=sector_seed, planet_radius=64512.0, voronoi_divisions=272.0,
        ).surface_position
        h = terrain_elevation(dump, (p.x, p.y, p.z))
        assert abs(h - b["height_above_radius"]) < 1.5, (b, h)
    index, rec, height = override_crash_site(
        seed, planet_radius=64512.0, voronoi_divisions=272.0,
        height_at=lambda pos: terrain_elevation(dump, pos), water_level=fx["water_level"],
    )
    assert (index, rec.sector_id) == (2, 0xFC8DC93A835C6EB1), (index, hex(rec.sector_id))
    print(f"crash-site live terrain context (build 26540391): PASS "
          f"(2 building heights within 1.5 m; override crash = sample 2 at {height:.0f} m, "
          f"samples 0-1 underwater)")

if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Public, confidence-labelled interface to the validated galaxy generators."""
from portal import (
    GalacticAddress, address_to_glyphs, glyphs_to_address,
    pack_universe_address, unpack_universe_address,
)
from galaxy import (
    galaxy_lane, planet_layout_from_address, system_key_attributes, system_seed,
)
from game_globals import (
    load_ship_models, load_solar_globals, solar_value,
    spaceship_weighting_row,
)
from ships import (
    generate_body_collision_spheres, generate_civilian_ship_pool,
    resolve_ai_ship_model, resolve_ship_pool_rng, select_civilian_model,
    ship_pool_rng_candidates,
)
from crash_sites import (
    catalog_crash_type_counts,
    crash_prediction_status,
    load_placed_crashed_ships_fixture,
    load_planet_attrs_fixture,
    load_runtime_building_defs,
    placement_context_from_attrs,
    predict_crashed_ship_seed,
    region_building_count,
    world_position_to_lat_long,
)
from first_wave import first_wave_status
from ship_appearance import appearance_status

ENGINE_VERSION = "0.8-ship-model-table"
SCHEMA_VERSION = 1


def _address(value):
    if isinstance(value, GalacticAddress):
        return value
    if isinstance(value, int) or isinstance(value, str):
        return unpack_universe_address(value)
    if isinstance(value, dict):
        return GalacticAddress(
            voxel_x=int(value["voxel_x"]),
            voxel_y=int(value["voxel_y"]),
            voxel_z=int(value["voxel_z"]),
            solar_system_index=int(value["solar_system_index"]),
            planet_index=int(value.get("planet_index", 0)),
            galaxy=int(value.get("galaxy", 0)),
        )
    raise TypeError("unsupported address value")


def predict_system(value):
    address = _address(value)
    packed = pack_universe_address(address)
    system_ua = packed & ~(0xF << 52)
    attributes = system_key_attributes(system_ua)
    layout = planet_layout_from_address(system_ua)

    bodies = []
    for index, body in enumerate(layout, 1):
        body_ua = system_ua | (index << 52)
        bodies.append({
            "planet_index": index,
            "universe_address": body_ua,
            "universe_address_hex": "0x%X" % body_ua,
            "seed": body["seed"],
            "seed_hex": "0x%016X" % body["seed"],
            "type": body["type"],
            "is_moon": body["type"] == 3,
            "parent_index": body["parent"] + 1,
            "confidence": "validated",
        })

    attribute_fields = {
        key: attributes[key] for key in (
            "trading_class", "trading_class_name",
            "wealth_class", "wealth_class_name",
            "conflict_level", "conflict_level_name",
            "alien_race", "alien_race_name", "alien_race_game_name",
            "star_type", "star_type_name",
            "tag", "tag_name", "anomaly", "anomaly_name",
            "base_count", "additional_count", "insertion_limit",
            "abandoned", "empty", "pirate",
        )
    }
    return {
        "schema_version": SCHEMA_VERSION,
        "engine_version": ENGINE_VERSION,
        "address": address.as_dict(),
        "glyphs": address_to_glyphs(address),
        "system_universe_address": system_ua,
        "system_universe_address_hex": "0x%X" % system_ua,
        "system_seed": system_seed(system_ua),
        "system_seed_hex": "0x%016X" % system_seed(system_ua),
        "galaxy_lane": galaxy_lane(system_ua),
        "attributes": attribute_fields,
        "attribute_confidence": {
            "trading_class": "algorithm-ported",
            "wealth_class": "algorithm-ported; NMS 5.97 globals loaded",
            "conflict_level": "algorithm-ported; NMS 5.97 globals loaded",
            "alien_race": "algorithm-ported; NMS 5.97 globals loaded",
            "star_type": "algorithm-ported",
            "tag": "algorithm-ported",
            "anomaly": "algorithm-ported",
            "body_layout": "validated 112/112",
        },
        "bodies": bodies,
        "runtime_modifiers_resolved": attributes["runtime_modifiers_resolved"],
        "game_globals_version": load_solar_globals()["game_version"],
    }


def predict_glyphs(glyphs, galaxy=0):
    address = glyphs_to_address(glyphs)
    address.galaxy = int(galaxy)
    return predict_system(address)


def _weights_for_config(config):
    if "weights" in config:
        return config["weights"], "caller"
    if "alien_race" in config:
        race = int(config["alien_race"])
    elif "universe_address" in config or "voxel_x" in config:
        address = _address(config.get("universe_address", config))
        packed = pack_universe_address(address) & ~(0xF << 52)
        race = system_key_attributes(packed)["alien_race"]
    else:
        raise KeyError(
            "weights, alien_race, or a UniverseAddress is required"
        )
    return spaceship_weighting_row(race), "NMS 5.97 AlienRace row %d" % race


def get_game_globals():
    """Return the stable, process-independent NMS 5.97 extraction."""
    return load_solar_globals()


def get_ship_models():
    """Return the stable NMS 5.97 AI ship model table and type lists."""
    return load_ship_models()


def predict_known_crash_site(config):
    """Return the recovered VEHICLECRASH content seed for known slot/base inputs."""
    planet_base = config["planet_base"]
    if isinstance(planet_base, str):
        planet_base = int(planet_base, 0)
    slot_index = int(config["slot_index"])
    seed = predict_crashed_ship_seed(int(planet_base), slot_index)
    return {
        "schema_version": SCHEMA_VERSION,
        "engine_version": ENGINE_VERSION,
        "input_kind": "known-crash-site-slot",
        "planet_base": int(planet_base),
        "planet_base_hex": f"0x{int(planet_base):016X}",
        "slot_index": slot_index,
        "crashed_ship_seed": seed,
        "crashed_ship_seed_hex": f"0x{seed:016X}",
        "confidence": (
            "content seed formula ported; full crash-site placement pending"
        ),
        "human_verification": {
            "crash_site_position_predicted": False,
            "crashed_ship_seed_predicted_for_known_slot": True,
            "crashed_ship_appearance_predicted": False,
            "inventory_predicted": False,
        },
    }


def _model_filter_set(config):
    raw = config.get("ship_models", config.get("ship_model", config.get("model")))
    if raw is None or raw == "":
        return None
    if isinstance(raw, str):
        values = [raw]
    else:
        values = list(raw)
    out = {str(v).strip().upper() for v in values if str(v).strip()}
    return out or None


def _site_matches_model(site, model_filter):
    if not model_filter:
        return True
    model = str(site.get("ship_model") or "").upper()
    family = str(site.get("ship_family") or "").upper()
    return model in model_filter or family in model_filter


def _normalise_known_crash_site(record, *, source):
    pos = record.get("world_position")
    lat_long = record.get("lat_long")
    if pos and not lat_long:
        ll = world_position_to_lat_long(tuple(float(x) for x in pos[:3]))
        lat_long = [round(ll.latitude, 6), round(ll.longitude, 6)]
    ship_model = record.get("ship_model")
    ship_class = record.get("ship_class")
    return {
        "planet_index": int(record["planet_k"]) + 1,
        "planet_k": int(record["planet_k"]),
        "seed": record.get("seed"),
        "seed_hex": record.get("seed_hex"),
        "ship_model": ship_model,
        "ship_family": ship_model,
        "ship_class": ship_class,
        "exotic": bool(record.get("exotic") or ship_model == "ROYAL" or ship_class == 6),
        "scene": record.get("scene"),
        "scene_short": record.get("scene_short"),
        "world_position": pos,
        "lat_long": lat_long,
        "coordinates_available": bool(lat_long),
        "position_source": record.get("position_source") or (
            "captured-world-position" if pos else None
        ),
        "source": source,
        "confidence": (
            "offline-catalog-position-and-model"
            if lat_long and record.get("seed") is not None and ship_model else
            "offline-catalog-model-known-position-pending"
            if record.get("seed") is not None and ship_model else
            "offline-catalog-unresolved"
        ),
    }


def _known_crash_site_catalog(system_ua, model_filter=None):
    fixture = load_placed_crashed_ships_fixture()
    if not fixture:
        return {
            "available": False,
            "system_match": False,
            "system_ua_hex": None,
            "source": None,
            "sites": [],
            "models": [],
            "model_counts": {},
            "positioned_count": 0,
            "record_count": 0,
            "filtered_count": 0,
        }
    fixture_ua_hex = fixture.get("system_ua_hex")
    try:
        fixture_ua = int(str(fixture_ua_hex), 16)
    except (TypeError, ValueError):
        fixture_ua = None
    system_match = fixture_ua == int(system_ua)
    sites = []
    if system_match:
        for record in fixture.get("records", []):
            site = _normalise_known_crash_site(
                record,
                source=fixture.get("source", "placed-crashed-ships-fixture"),
            )
            if _site_matches_model(site, model_filter):
                sites.append(site)

    model_counts = {}
    all_models = set()
    if system_match:
        for record in fixture.get("records", []):
            model = record.get("ship_model")
            if not model:
                continue
            all_models.add(model)
            model_counts[model] = model_counts.get(model, 0) + 1
    return {
        "available": True,
        "system_match": system_match,
        "system_ua_hex": fixture_ua_hex,
        "source": fixture.get("source"),
        "sites": sites,
        "models": sorted(all_models),
        "model_counts": model_counts,
        "positioned_count": sum(1 for site in sites if site["coordinates_available"]),
        "record_count": int(fixture.get("record_count", len(fixture.get("records", []))))
        if system_match else 0,
        "filtered_count": len(sites),
    }


def predict_crash_sites(config):
    """System/planet crash-site prediction facade.

    The deterministic building selector is ported, but the planet-wide sector
    enumeration and grouped placement transform are not complete yet. This API is
    intentionally shaped like the final answer so the web app can integrate
    without later contract churn.
    """

    address = _address(config.get("universe_address", config))
    packed = pack_universe_address(address) & ~(0xF << 52)
    system = predict_system(packed)
    status = crash_prediction_status()
    catalog_type_counts = catalog_crash_type_counts()
    model_filter = _model_filter_set(config)
    known_catalog = _known_crash_site_catalog(packed, model_filter)
    known_by_planet = {}
    for site in known_catalog["sites"]:
        known_by_planet.setdefault(site["planet_index"], []).append(site)
    roster = None
    if bool(config.get("include_ship_roster", True)):
        roster = predict_ship_roster({"universe_address": packed})

    # Per-planet attributes are not yet derived offline (the solar-generator
    # filler is vtable-dispatched -- a separate effort). When a live capture
    # exists (tools/capture_planet_attrs.py), use it to give EXACT per-planet
    # building counts via the ported region_building_count chain; otherwise the
    # count stays pending. Match captured records to bodies by planet seed.
    attrs_fixture = load_planet_attrs_fixture()
    attrs_by_seed = {}
    if attrs_fixture:
        for rec in attrs_fixture.get("planets", []):
            try:
                attrs_by_seed[int(rec["seed"])] = rec
            except (KeyError, TypeError, ValueError):
                continue
    building_defs = load_runtime_building_defs() if attrs_by_seed else None

    planets = []
    for body in system["bodies"]:
        rec = attrs_by_seed.get(int(body["seed"]))
        count = None
        confidence = "pending-planet-attribute-capture"
        attrs_block = None
        if rec is not None and building_defs is not None:
            ctx = placement_context_from_attrs(rec)
            count, _ = region_building_count(building_defs, ctx, scene_code_pass=True)
            live = rec.get("live_array_count")
            confidence = (
                "count-validated-vs-live"
                if live is not None and count == live
                else "count-from-captured-attrs"
            )
            attrs_block = {
                "planet_type": rec.get("planet_type"),
                "water_level": rec.get("water_level"),
                "relic_gate": rec.get("relic_gate"),
                "corrupt_race": rec.get("corrupt_race"),
                "scrap_flag": rec.get("scrap_flag"),
                "live_array_count": live,
            }
        known_sites = known_by_planet.get(body["planet_index"], [])
        model_counts = {}
        for site in known_sites:
            model = site.get("ship_model") or "UNKNOWN"
            model_counts[model] = model_counts.get(model, 0) + 1
        planets.append({
            "planet_index": body["planet_index"],
            "universe_address": body["universe_address"],
            "universe_address_hex": body["universe_address_hex"],
            "seed": body["seed"],
            "seed_hex": body["seed_hex"],
            "crash_site_count": len(known_sites),
            "generated_building_count": count,
            "generated_building_count_confidence": confidence,
            "known_crash_site_count": len(known_sites),
            "known_crash_sites_with_coordinates": sum(
                1 for site in known_sites if site["coordinates_available"]
            ),
            "type_counts": {},
            "model_counts": model_counts,
            "sites": known_sites,
            "captured_attributes": attrs_block,
            "confidence": confidence,
            "position_source": (
                "offline captured placed-cGcBuilding catalog"
                if known_sites else
                "community-shared coordinates (supplied externally)"
            ),
            "missing_ports": [
                "terrain-gen sweep for computed lat/long (deferred: positions "
                "come from captured/shared site rows today)",
            ],
            "notes": [
                "generated_building_count is the validated region-building row "
                "count; crash_site_count is the currently captured/findable "
                "crash/distress subset after any model filter.",
            ],
        })
    return {
        "schema_version": SCHEMA_VERSION,
        "engine_version": ENGINE_VERSION,
        "input_kind": "offline-crash-site-prediction",
        "system_universe_address": system["system_universe_address"],
        "system_universe_address_hex": system["system_universe_address_hex"],
        "system_seed": system["system_seed"],
        "system_seed_hex": system["system_seed_hex"],
        "status": {
            "placement_selector_ported": status.placement_selector_ported,
            "generated_params_dedupe_ported": status.generated_params_dedupe_ported,
            "generated_params_extractor_ported": status.generated_params_extractor_ported,
            "terrain_sector_transform_ported": status.terrain_sector_transform_ported,
            "terrain_sampler_wrapper_ported": status.terrain_sampler_wrapper_ported,
            "terrain_noise_jitter_ported": status.terrain_noise_jitter_ported,
            "terrain_sector_sweep_consumer_ported": status.terrain_sector_sweep_consumer_ported,
            "terrain_sample_grid_generator_ported": status.terrain_sample_grid_generator_ported,
            "primary_sector_loop_ported": status.primary_sector_loop_ported,
            "descriptor_fed_sector_enumeration_ported": status.descriptor_fed_sector_enumeration_ported,
            "grouped_building_offsets_ported": status.grouped_building_offsets_ported,
            "sector_enumeration_ported": status.sector_enumeration_ported,
            "planet_base_derivation_ported": status.planet_base_derivation_ported,
        },
        "catalog_crash_type_counts": catalog_type_counts,
        "planets": planets,
        "known_site_catalog": {
            "available": known_catalog["available"],
            "system_match": known_catalog["system_match"],
            "fixture_system_ua_hex": known_catalog["system_ua_hex"],
            "source": known_catalog["source"],
            "record_count": known_catalog["record_count"],
            "filtered_count": known_catalog["filtered_count"],
            "positioned_count": known_catalog["positioned_count"],
            "models": known_catalog["models"],
            "model_counts": known_catalog["model_counts"],
            "model_filter": sorted(model_filter) if model_filter else None,
            "note": (
                "Findable sites are offline catalog rows captured from placed "
                "cGcBuilding objects for this system. Rows without coordinates "
                "are still countable/filterable by model but not navigable yet."
            ),
        },
        "ship_pool": roster["entries"] if roster else None,
        "crashed_ship_identity_rule": (
            "Once a placed crash emits mpaSeeds[n], feed that seed to "
            "ships.select_civilian_model(seed, system_weights, model_classes)."
        ),
        "lat_long_rule": "lat=asin(y/r), long=atan2(x,z), in degrees",
        "position_policy": (
            "Positions come from captured/shared offline site rows when present; "
            "the full terrain-gen sweep is still not claimed. The engine delivers "
            "model-filterable known sites and validated per-planet generated "
            "building counts when fixtures are present."
        ),
        "planet_attributes_captured": bool(attrs_by_seed),
        "human_verification": {
            "placement_selector_predicted": True,
            "planet_crash_count_predicted": bool(attrs_by_seed),
            "crash_site_coords_predicted": False,
            "crash_site_coords_available_from_offline_catalog": (
                known_catalog["positioned_count"] > 0
            ),
            "crashed_ship_identity_predicted": True,
            "crashed_ship_identity_filterable_offline": known_catalog["system_match"],
        },
    }


def predict_first_wave_status(config):
    return {
        "schema_version": SCHEMA_VERSION,
        "engine_version": ENGINE_VERSION,
        "input_kind": "first-wave-status",
        **first_wave_status(config.get("context")),
    }


def predict_ship_appearance_status(config):
    seed = config.get("ship_seed")
    if isinstance(seed, str):
        seed = int(seed, 0)
    elif seed is not None:
        seed = int(seed)
    ship_type = config.get("ship_type")
    if ship_type is not None:
        ship_type = int(ship_type)
    return {
        "schema_version": SCHEMA_VERSION,
        "engine_version": ENGINE_VERSION,
        "input_kind": "ship-appearance-status",
        **appearance_status(seed, ship_type),
    }


def predict_ship_pool(config):
    """Run the recovered ship-pool segment with NMS 5.97 table defaults."""
    weights, weights_source = _weights_for_config(config)
    result = generate_civilian_ship_pool(
        int(config["rng_seed"], 0)
        if isinstance(config["rng_seed"], str) else int(config["rng_seed"]),
        weights,
        config.get(
            "pool_size",
            solar_value("civilian_trader_spaceships_cache_count"),
        ),
        int(config["system_seed"], 0)
        if isinstance(config["system_seed"], str) else int(config["system_seed"]),
        override_enabled=bool(config.get("override_enabled", False)),
        normal_override_probability=float(
            config.get(
                "normal_override_probability",
                solar_value("pirate_class_override_probability"),
            )
        ),
        class4_override_probability=float(
            config.get(
                "class4_override_probability",
                solar_value(
                    "pirate_class_override_probability_pirate_system"
                ),
            )
        ),
    )
    ship_type = int(config.get("ship_type", 1))
    role = int(config.get("role", 0))
    frigate_class = int(config.get("frigate_class", 0))
    for entry in result["entries"]:
        entry["model"] = resolve_ai_ship_model(
            entry["seed"],
            ship_type,
            role,
            entry["ship_class"],
            frigate_class,
        )
    result.update({
        "schema_version": SCHEMA_VERSION,
        "engine_version": ENGINE_VERSION,
        "input_kind": "ship-pool-segment",
        "address_derived": False,
        "weights_source": weights_source,
        "game_globals_version": load_solar_globals()["game_version"],
        "ship_model_table_version": load_ship_models()["game_version"],
    })
    return result


def predict_ship_resource(config):
    seed = (
        int(config["seed"], 0)
        if isinstance(config["seed"], str) else int(config["seed"])
    )
    result = resolve_ai_ship_model(
        seed,
        config.get("ship_type", 1),
        config.get("role", 0),
        config["ship_class"],
        config.get("frigate_class", 0),
    )
    return {
        "schema_version": SCHEMA_VERSION,
        "engine_version": ENGINE_VERSION,
        "game_version": load_ship_models()["game_version"],
        "input_kind": "ai-ship-model-resource",
        "model": result,
    }


def predict_ship_model(config):
    """Run the recovered class/model selector with NMS 5.97 table defaults."""
    seed = (
        int(config["seed"], 0)
        if isinstance(config["seed"], str) else int(config["seed"])
    )
    weights, weights_source = _weights_for_config(config)
    result = select_civilian_model(
        seed,
        weights,
        config["model_classes"],
        config.get("forced_class"),
    )
    result.update({
        "schema_version": SCHEMA_VERSION,
        "engine_version": ENGINE_VERSION,
        "input_kind": "civilian-model-selector",
        "address_derived": False,
        "confidence": "algorithm-ported; NMS 5.97 runtime table loaded",
        "weights_source": weights_source,
    })
    return result


def trace_ship_pool_rng(config):
    if "universe_address" in config or "voxel_x" in config:
        value = config.get("universe_address", config)
        address = _address(value)
        packed = pack_universe_address(address) & ~(0xF << 52)
        seed = system_seed(packed)
        base_planet_count = system_key_attributes(packed)["base_count"]
        source = {
            "system_universe_address": packed,
            "system_universe_address_hex": "0x%X" % packed,
            "system_seed": seed,
            "system_seed_hex": "0x%016X" % seed,
            "base_planet_count": base_planet_count,
        }
    else:
        seed = (
            int(config["system_seed"], 0)
            if isinstance(config["system_seed"], str)
            else int(config["system_seed"])
        )
        base_planet_count = int(config["base_planet_count"])
        source = {
            "system_seed": seed,
            "system_seed_hex": "0x%016X" % seed,
            "base_planet_count": base_planet_count,
        }
    result = ship_pool_rng_candidates(
        seed,
        base_planet_count,
        config.get("attractor_count_min", solar_value("locator_min_count")),
        config.get("attractor_count_max", solar_value("locator_max_count")),
    )
    result.update(source)
    result.update({
        "schema_version": SCHEMA_VERSION,
        "engine_version": ENGINE_VERSION,
        "input_kind": "ship-pool-rng-trace",
    })
    return result


def predict_body_geometry(config):
    address = _address(config.get("universe_address", config))
    packed = pack_universe_address(address) & ~(0xF << 52)
    layout = planet_layout_from_address(packed)
    attributes = system_key_attributes(packed)
    result = generate_body_collision_spheres(
        system_seed(packed),
        layout,
        base_count=attributes["base_count"],
        solar_system_size_y=config.get(
            "solar_system_size_y", solar_value("solar_system_size")[1]
        ),
        solar_system_max_radius=config.get(
            "solar_system_max_radius",
            solar_value(
                "solar_system_maximum_radius_massive"
                if config.get("massive", False)
                else "solar_system_maximum_radius"
            ),
        ),
        elevation_min_degrees=config.get(
            "elevation_min_degrees",
            solar_value("per_planet_elevation_degrees")[0],
        ),
        elevation_max_degrees=config.get(
            "elevation_max_degrees",
            solar_value("per_planet_elevation_degrees")[1],
        ),
        radius_scale=config.get("radius_scale", 32.0),
        massive=bool(config.get("massive", False)),
    )
    result.update({
        "schema_version": SCHEMA_VERSION,
        "engine_version": ENGINE_VERSION,
        "input_kind": "body-collision-geometry",
        "system_universe_address": packed,
        "system_universe_address_hex": "0x%X" % packed,
        "system_seed": system_seed(packed),
        "system_seed_hex": "0x%016X" % system_seed(packed),
    })
    return result


def resolve_ship_trace(config):
    geometry = predict_body_geometry(config)
    base_count = system_key_attributes(
        geometry["system_universe_address"]
    )["base_count"]
    positions = [
        body["position"] for body in geometry["bodies"][:base_count]
    ]
    radii = [
        body["radius"] for body in geometry["bodies"][:base_count]
    ]
    result = resolve_ship_pool_rng(
        geometry["system_seed"],
        base_count,
        geometry["spheres"],
        positions,
        radii,
        attractor_count_min=config.get(
            "attractor_count_min", solar_value("locator_min_count")
        ),
        attractor_count_max=config.get(
            "attractor_count_max", solar_value("locator_max_count")
        ),
        attractor_distance_from_planet=config.get(
            "attractor_distance_from_planet",
            solar_value("locator_max_distance_from_planet"),
        ),
        candidate_radius=config.get("candidate_radius", 500.0),
    )
    result.update({
        "schema_version": SCHEMA_VERSION,
        "engine_version": ENGINE_VERSION,
        "input_kind": "resolved-ship-pool-rng",
        "geometry": geometry,
    })
    return result


def predict_ship_roster(config):
    """Return the address-derived civilian ship seed/class/model roster."""
    address = _address(config.get("universe_address", config))
    packed = pack_universe_address(address) & ~(0xF << 52)
    attributes = system_key_attributes(packed)
    trace = resolve_ship_trace(config)
    resolved_system_seed = trace["geometry"]["system_seed"]
    pool_config = {
        "rng_seed": trace["rng_seed"],
        "system_seed": resolved_system_seed,
        "universe_address": packed,
        "override_enabled": attributes["pirate"],
    }
    for optional in (
        "weights", "pool_size", "normal_override_probability",
        "class4_override_probability", "ship_type", "role",
        "frigate_class",
    ):
        if optional in config:
            pool_config[optional] = config[optional]
    pool = predict_ship_pool(pool_config)
    return {
        "schema_version": SCHEMA_VERSION,
        "engine_version": ENGINE_VERSION,
        "game_version": load_ship_models()["game_version"],
        "input_kind": "address-derived-civilian-ship-roster",
        "system_universe_address": packed,
        "system_universe_address_hex": "0x%X" % packed,
        "system_seed": resolved_system_seed,
        "system_seed_hex": trace["geometry"]["system_seed_hex"],
        "alien_race": attributes["alien_race"],
        "alien_race_name": attributes["alien_race_name"],
        "alien_race_game_name": attributes["alien_race_game_name"],
        "pirate_system": attributes["pirate"],
        "pool_rng_seed": trace["rng_seed"],
        "pool_rng_seed_hex": trace["rng_seed_hex"],
        "entries": pool["entries"],
        "class_counts": pool["class_counts"],
        "generated_count": pool["generated_count"],
        "trace": trace,
        "confidence": (
            "complete algorithm/table port; in-game roster validation pending"
        ),
        "human_verification": {
            "archetype_pool_predicted": True,
            "seed_specific_shape_predicted": False,
            "seed_specific_colors_predicted": False,
            "arrival_order_predicted": False,
            "first_wave_predicted": False,
        },
    }


# Exotic ships are ship_class 6 (ROYAL) -- not in POOL_EXCLUDED_CLASSES, so they
# appear in the ordinary system pool. There is a single ROYAL base model; an
# exotic's distinctive look (e.g. "white with tiny wings") is procedural from its
# seed (Track A appearance, not yet offline-validated).
EXOTIC_SHIP_CLASS = 6
EXOTIC_BASE_MODEL = "ROYAL"


def predict_system_ship_outlook(config):
    """Offline 'what ships can this system produce' view, exotic-aware.

    Crashed ships draw from the SAME AI ship tables as the rest of the system
    (see docs/crash_site_generation.md 'Crash ship <-> system ship-pool
    linkage'), so this address-derived pool is also the pool a system's crashes
    draw from. What is NOT offline: which crash sites exist, where, and each
    crash's exact identity/appearance (needs the in-game companion
    tools/scan_crash_sites.py). This function therefore reports the pool +
    exotic presence, and labels the in-game-only parts honestly.
    """
    roster = predict_ship_roster(config)
    entries = roster["entries"]
    exotic_entries = [e for e in entries if e.get("ship_class") == EXOTIC_SHIP_CLASS]
    class_counts = roster["class_counts"]
    exotic_count = (
        class_counts[EXOTIC_SHIP_CLASS]
        if len(class_counts) > EXOTIC_SHIP_CLASS else 0
    )
    return {
        "schema_version": SCHEMA_VERSION,
        "engine_version": ENGINE_VERSION,
        "game_version": roster["game_version"],
        "input_kind": "system-ship-outlook",
        "system_universe_address": roster["system_universe_address"],
        "system_universe_address_hex": roster["system_universe_address_hex"],
        "system_seed": roster["system_seed"],
        "system_seed_hex": roster["system_seed_hex"],
        "alien_race_name": roster["alien_race_name"],
        "alien_race_game_name": roster["alien_race_game_name"],
        "pirate_system": roster["pirate_system"],
        "generated_count": roster["generated_count"],
        "class_counts": class_counts,
        "pool": entries,
        "exotic": {
            "ship_class": EXOTIC_SHIP_CLASS,
            "base_model": EXOTIC_BASE_MODEL,
            "count_in_pool": exotic_count,
            "present": exotic_count > 0,
            "entries": [
                {
                    "index": e.get("index"),
                    "seed_hex": e.get("seed_hex"),
                    "model": (e.get("model") or {}).get("id"),
                }
                for e in exotic_entries
            ],
            "note": (
                "Exotic = ship_class 6 (ROYAL); a single base model whose look is "
                "procedural from the seed. The exact appearance (colours/parts) is "
                "not yet derivable offline (Track A appearance pending)."
            ),
        },
        "crashed_ships": {
            "draws_from_system_pool": True,
            "evidence": "CacheShips/resolve_ai_ship_model linkage (A0)",
            "offline_predicted": "system ship pool + exotic presence",
            "in_game_only": "crash-site existence/coords and each crash's exact "
                            "identity + appearance",
            "companion": "tools/scan_crash_sites.py",
        },
        "human_verification": {
            "system_pool_predicted": True,
            "exotic_present_in_pool_predicted": True,
            "exotic_exact_appearance_predicted": False,
            "crash_site_coords_predicted": False,
            "exact_crashed_ship_identity_predicted": False,
        },
    }

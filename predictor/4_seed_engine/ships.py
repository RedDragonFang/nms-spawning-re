#!/usr/bin/env python3
"""NMS 5.97 civilian spaceship pool and model-selection primitives.

These are faithful, table-driven ports of the ship-related portions of:

- FUN_1415137f0: build the per-system civilian ship seed/class pool.
- FUN_1415d9c40: select a weighted civilian class, then a model of that class.
- FUN_14151c030: deterministic class-8 override test.

The algorithms and RNG draw order are recovered. NMS 5.97's runtime
GcSolarGenerationGlobals values are stored separately in game_globals.py; this
low-level module remains table-driven while predictor.py supplies those
versioned defaults. The ship-pool RNG state occurs after earlier solar-system
generation draws.
"""
from dataclasses import dataclass
import math
import struct

from game_globals import load_ship_models
from prng import cTkPersonalRNG, cTkSeed, u32, u64


SHIP_TYPE_COUNT = 12
SHIP_TYPE_NAMES = (
    "Freighter",
    "Dropship",
    "Fighter",
    "Scientific",
    "Shuttle",
    "PlayerFreighter",
    "Royal",
    "Alien",
    "Sail",
    "Robot",
    "Corvette",
    "Swarm",
)
SHIP_TYPE_HUMAN_NAMES = (
    "Freighter",
    "Hauler",
    "Fighter",
    "Explorer",
    "Shuttle",
    "Player Freighter",
    "Exotic",
    "Living Ship",
    "Solar Ship",
    "Sentinel Interceptor",
    "Corvette",
    "Swarm Ship",
)
SHIP_TYPE_DESCRIPTIONS = (
    "Large industrial capital ship.",
    "Bulky cargo ship with a heavy hull and large wings or containers.",
    "Compact combat ship, commonly built around a pointed or snub nose.",
    "Scientific ship with pod-like, asymmetric, or articulated components.",
    "Small modular utility ship assembled from compact body and wing parts.",
    "Player-owned freighter archetype.",
    "Ornate compact exotic, commonly using a spherical cockpit and fins.",
    "Organic spacecraft with grown hull, limbs, and engine structures.",
    "Mechanical ship with deployable solar sails.",
    "Angular Sentinel craft with folding or articulated wings.",
    "Large buildable corvette-class craft.",
    "Biomechanical swarm craft.",
)

# FUN_1415137f0 explicitly excludes these weighted classes from the ordinary
# pool. Class 8 can still be assigned by the deterministic override.
POOL_EXCLUDED_CLASSES = frozenset((0, 5))
SPECIAL_OVERRIDE_CLASS = 8
SYSTEM_HASH_MUL = (-0x622015F714C7D297) & ((1 << 64) - 1)

# FUN_1415137f0 reseeds the object RNG in FUN_141516cb0 immediately before the
# late-space generation prefix. The fixed object-RNG consumption after that is:
#   FUN_1415188f0: 6 shuffles
#   FUN_141519610: 4 shuffles
#   FUN_14151b090 before per-planet attractors: 28 shuffles
#   FUN_1415137f0 after FUN_14151b090: 3 shuffles
SHIP_POOL_FIXED_PREFIX_DRAWS = 38
SHIP_POOL_FIXED_SUFFIX_DRAWS = 3


def _f32(value):
    """Round a Python number to the binary32 precision used by the game."""
    return struct.unpack("<f", struct.pack("<f", float(value)))[0]


DEG_TO_RAD = _f32(0.01745329238474369)


def _normalise_weights(weights):
    values = tuple(_f32(value) for value in weights)
    if len(values) != SHIP_TYPE_COUNT:
        raise ValueError("civilian ship weights must contain exactly 12 values")
    if any(value < 0.0 for value in values):
        raise ValueError("civilian ship weights cannot be negative")
    return values


def _rng(seed):
    if isinstance(seed, cTkPersonalRNG):
        copy = cTkPersonalRNG()
        copy.s0, copy.s1 = seed.s0, seed.s1
        return copy
    return cTkPersonalRNG(seed if isinstance(seed, cTkSeed) else cTkSeed(seed))


def _clone_rng(rng):
    clone = cTkPersonalRNG()
    clone.s0, clone.s1 = rng.s0, rng.s1
    return clone


def _advance(rng, count):
    for _ in range(int(count)):
        rng._shuffle()
    return rng


def _unit_float(rng):
    rng._shuffle()
    return _f32(rng.s0 / 4294967296.0)


def resolve_ai_ship_model(
    seed,
    ship_type,
    role,
    ship_class,
    frigate_class=0,
    model_data=None,
):
    """Port FUN_1415d99a0's preload-record -> model-resource resolver.

    The selected ship-type ID list is Fisher-Yates shuffled with a
    PersonalRNG seeded from the preload record's cTkSeed. The game returns the
    first referenced model whose role and ship class match; frigate class is
    additionally checked only for role 6.
    """
    data = load_ship_models() if model_data is None else model_data
    ship_type = int(ship_type)
    role = int(role)
    ship_class = int(ship_class)
    frigate_class = int(frigate_class)
    lists = data["ship_type_lists"]
    if not 0 <= ship_type < len(lists):
        raise ValueError("ship_type is outside the extracted 0..5 range")

    model_ids = lists[ship_type]["model_ids"]
    order = list(range(len(model_ids)))
    rng = _rng(seed)
    for upper in range(len(order) - 1, 0, -1):
        rng._shuffle()
        selected = (rng.s0 * (upper + 1)) >> 32
        order[upper], order[selected] = order[selected], order[upper]

    models = {model["id"]: model for model in data["models"]}
    for shuffled_index, source_index in enumerate(order):
        model = models[model_ids[source_index]]
        if (
            int(model["role"]) == role
            and int(model["ship_class"]) == ship_class
            and (
                role != 6
                or int(model["frigate_class"]) == frigate_class
            )
        ):
            result = dict(model)
            result.update({
                "source_list_index": source_index,
                "shuffled_index": shuffled_index,
                "ship_type": ship_type,
                "rng_state_after_shuffle": {
                    "s0": rng.s0,
                    "s1": rng.s1,
                },
                "confidence": "algorithm-ported; NMS 5.97 table extracted",
            })
            return result
    return None


def body_radius(body_type, radius_scale=32.0, massive=False):
    """Return FUN_141516d10's collision radius for a body type."""
    normal = (32, 24, 16, 4, 128)
    massive_values = (128, 96, 64, 16, 512)
    values = massive_values if massive else normal
    body_type = int(body_type)
    base = values[body_type] if 0 <= body_type < len(values) else 8
    power = 1 << int(math.ceil(math.log2(base)))
    reduction = max(1, power - base)
    return _f32(_f32(power - reduction) * _f32(radius_scale) ** 2)


def _fibonacci_sphere(count, rotation):
    """FUN_140519140's deterministic unit-vector list."""
    count = int(count)
    if count <= 0:
        return []
    step = _f32(2.0 / count)
    golden = _f32((3.0 - math.sqrt(5.0)) * math.pi)
    vectors = []
    for index in range(count):
        y = _f32(1.0 - (_f32(index * step - 1.0) + _f32(step * 0.5)) ** 2)
        radial = _f32(math.sqrt(max(0.0, y)))
        angle = _f32(((index + int(rotation)) % count) * golden)
        vectors.append((
            _f32(math.cos(angle) * radial),
            _f32(index * step - 1.0 + step * 0.5),
            _f32(math.sin(angle) * radial),
        ))
    return vectors


def generate_body_collision_spheres(
    system_seed,
    bodies,
    *,
    base_count=None,
    solar_system_size_y,
    solar_system_max_radius,
    elevation_min_degrees,
    elevation_max_degrees,
    radius_scale=32.0,
    massive=False,
):
    """Port the body-center/radius core of FUN_141516d10.

    `bodies` must be in generated slot order and contain `type` plus a
    zero-based `parent` index. Non-moon records may use their own index as the
    parent, as returned by galaxy.py. Runtime values are explicit because
    GcSolarGenerationGlobals is loaded dynamically.
    """
    records = [dict(body) for body in bodies]
    if not records:
        return {"bodies": [], "spheres": [], "confidence": "algorithm-ported"}

    base_count = len(records) if base_count is None else int(base_count)
    base_count = max(0, min(base_count, len(records)))
    rng = _rng(system_seed)
    radii = [
        body_radius(body["type"], radius_scale, massive)
        for body in records
    ]
    non_moons = [i for i, body in enumerate(records) if int(body["type"]) != 3]
    base_non_moons = [i for i in non_moons if i < base_count]
    additional_non_moons = [i for i in non_moons if i >= base_count]
    moon_children = {i: [] for i in range(len(records))}
    for index, body in enumerate(records):
        if int(body["type"]) == 3:
            parent = int(body["parent"])
            if 0 <= parent < len(records):
                moon_children[parent].append(index)

    azimuth = _f32(_unit_float(rng) * 360.0 - 180.0)
    radial_distance = _f32(radii[0] * 2.0)
    angular_step = _f32(360.0 / max(1, len(non_moons) - 1))
    positions = [None] * len(records)

    def place_non_moons(indices, active_rng):
        nonlocal azimuth, radial_distance
        for index in indices:
            azimuth = _f32(
                azimuth
                + _unit_float(active_rng) * angular_step
                + angular_step * 0.5
            )
            available = _f32(
                _f32(solar_system_size_y) * 0.5 - radii[index] * 2.0
            )
            ratio = max(-1.0, min(
                1.0, available / max(radial_distance, 1e-30)
            ))
            latitude_limit = _f32(math.degrees(math.asin(ratio)))
            low = max(-latitude_limit, _f32(elevation_min_degrees))
            high = min(latitude_limit, _f32(elevation_max_degrees))
            elevation = _f32(
                -(_unit_float(active_rng) * _f32(high - low) + low)
            )

            elevation_radians = _f32(elevation * DEG_TO_RAD)
            azimuth_radians = _f32(azimuth * DEG_TO_RAD)
            sin_elevation = _f32(math.sin(elevation_radians))
            positions[index] = (
                _f32(math.floor(
                    math.cos(azimuth_radians)
                    * sin_elevation * radial_distance
                )),
                _f32(math.floor(
                    math.cos(elevation_radians) * radial_distance
                )),
                _f32(math.floor(
                    math.sin(azimuth_radians)
                    * sin_elevation * radial_distance
                )),
            )

            spacing = _f32(radii[index] * 3.0)
            radial_distance = _f32(
                radial_distance
                + (
                    (_f32(solar_system_max_radius) - radial_distance)
                    / max(1, len(non_moons))
                    - spacing
                ) * _unit_float(active_rng)
                + spacing * 2.0
            )

    place_non_moons(base_non_moons, rng)

    vectors_by_parent = {}
    for parent, children in moon_children.items():
        if parent >= base_count or not children:
            continue
        rotation = int(_unit_float(rng) * len(children))
        vectors_by_parent[parent] = list(reversed(
            _fibonacci_sphere(len(children), rotation)
        ))

    # One selection draw follows base-body placement whenever a non-moon exists.
    if base_non_moons:
        rng._shuffle()

    # Additional bodies advance a local copy of the state in the game.
    additional_rng = _clone_rng(rng)
    place_non_moons(additional_non_moons, additional_rng)
    for parent, children in moon_children.items():
        if parent < base_count or not children:
            continue
        rotation = int(_unit_float(additional_rng) * len(children))
        vectors_by_parent[parent] = list(reversed(
            _fibonacci_sphere(len(children), rotation)
        ))

    for parent, children in moon_children.items():
        if not children or positions[parent] is None:
            continue
        vectors = vectors_by_parent.get(parent)
        if vectors is None:
            vectors = list(reversed(_fibonacci_sphere(len(children), 0)))
        parent_position = positions[parent]
        for child, vector in zip(children, vectors):
            distance = _f32(radii[parent] * 1.5 + radii[child] * 2.0)
            positions[child] = tuple(
                _f32(math.floor(parent_position[axis] + vector[axis] * distance))
                for axis in range(3)
            )

    generated = []
    for index, body in enumerate(records):
        generated.append({
            "index": index,
            "type": int(body["type"]),
            "parent": int(body["parent"]),
            "position": positions[index],
            "radius": radii[index],
        })
    return {
        "bodies": generated,
        "spheres": [
            {
                "center": body["position"],
                "radius": _f32(body["radius"] * 1.5),
            }
            for body in generated if body["position"] is not None
        ],
        "rng_state_after_base_geometry": {"s0": rng.s0, "s1": rng.s1},
        "rng_state_after_additional_geometry": {
            "s0": additional_rng.s0, "s1": additional_rng.s1,
        },
        "confidence": (
            "algorithm-ported; runtime solar globals required; "
            "special mode-4 selection draw pending"
        ),
    }


def resolve_ship_pool_rng(
    system_seed,
    base_planet_count,
    spheres,
    planet_positions,
    planet_radii,
    *,
    attractor_count_min,
    attractor_count_max,
    attractor_distance_from_planet,
    candidate_radius=500.0,
):
    """Resolve FUN_14151b090's locator collisions and return one pool RNG."""
    rng = _advance(_rng(system_seed), SHIP_POOL_FIXED_PREFIX_DRAWS)
    span = int(attractor_count_max) - int(attractor_count_min) + 1
    planets = []
    for planet_index in range(int(base_planet_count)):
        rng._shuffle()
        attempts = int(attractor_count_min) + ((rng.s0 * span) >> 32)
        survived = 0
        for _ in range(attempts):
            z = _f32(1.0 - 2.0 * _unit_float(rng))
            radial = _f32(math.sqrt(max(0.0, 1.0 - z * z)))
            angle = _f32(_unit_float(rng) * math.tau)
            direction = (
                _f32(math.cos(angle) * radial),
                z,
                _f32(math.sin(angle) * radial),
            )
            minimum_distance = _f32(planet_radii[planet_index] * 1.5)
            distance = _f32(
                _unit_float(rng)
                * _f32(attractor_distance_from_planet)
                + minimum_distance
            )
            center = tuple(
                _f32(planet_positions[planet_index][axis]
                     + direction[axis] * distance)
                for axis in range(3)
            )
            collision = any(
                sum(
                    (center[axis] - sphere["center"][axis]) ** 2
                    for axis in range(3)
                ) <= (_f32(candidate_radius) + sphere["radius"]) ** 2
                for sphere in spheres
            )
            if not collision:
                survived += 1
                rng._shuffle()
        planets.append({
            "planet_index": planet_index + 1,
            "attempt_count": attempts,
            "non_colliding_attempts": survived,
            "colliding_attempts": attempts - survived,
        })
    _advance(rng, SHIP_POOL_FIXED_SUFFIX_DRAWS)
    return {
        "rng_seed": (rng.s1 << 32) | rng.s0,
        "rng_seed_hex": "0x%016X" % ((rng.s1 << 32) | rng.s0),
        "rng_state": {"s0": rng.s0, "s1": rng.s1},
        "planets": planets,
        "confidence": "algorithm-ported; caller-supplied runtime globals",
    }


def ship_pool_rng_candidates(
    system_seed,
    base_planet_count,
    attractor_count_min,
    attractor_count_max,
):
    """Enumerate exact RNG states at FUN_1415137f0's ship-pool boundary.

    The late-space prefix is fully traced except for collision outcomes in
    FUN_14151b090's per-planet attractor placement. Each planet first consumes
    one draw for an inclusive [min,max] attempt count. Every attempt consumes
    three draws; attempts that do not collide consume a fourth probability draw.

    Only the number of non-colliding attempts matters to the resulting state,
    so this function branches over 0..attempt_count survivors per planet and
    deduplicates equal states. Once the locator geometry is ported, the correct
    branch can be selected instead of enumerated.
    """
    base_planet_count = int(base_planet_count)
    minimum = int(attractor_count_min)
    maximum = int(attractor_count_max)
    if base_planet_count < 0:
        raise ValueError("base_planet_count cannot be negative")
    if minimum < 0 or maximum < minimum:
        raise ValueError("invalid attractor count range")

    start = _advance(_rng(system_seed), SHIP_POOL_FIXED_PREFIX_DRAWS)
    candidates = {
        (start.s0, start.s1): {
            "rng": start,
            "planets": [],
            "dynamic_draws": 0,
        }
    }
    span = maximum - minimum + 1

    for planet_index in range(base_planet_count):
        next_candidates = {}
        for candidate in candidates.values():
            count_rng = _clone_rng(candidate["rng"])
            count_rng._shuffle()
            attempt_count = minimum + ((count_rng.s0 * span) >> 32)
            for non_colliding in range(attempt_count + 1):
                branch = _clone_rng(count_rng)
                _advance(branch, 3 * attempt_count + non_colliding)
                key = (branch.s0, branch.s1)
                if key not in next_candidates:
                    next_candidates[key] = {
                        "rng": branch,
                        "planets": candidate["planets"] + [{
                            "planet_index": planet_index + 1,
                            "attempt_count": attempt_count,
                            "non_colliding_attempts": non_colliding,
                            "colliding_attempts": attempt_count - non_colliding,
                        }],
                        "dynamic_draws": (
                            candidate["dynamic_draws"]
                            + 1 + 3 * attempt_count + non_colliding
                        ),
                    }
        candidates = next_candidates

    results = []
    for candidate in candidates.values():
        rng = _advance(
            _clone_rng(candidate["rng"]),
            SHIP_POOL_FIXED_SUFFIX_DRAWS,
        )
        results.append({
            "rng_seed": (rng.s1 << 32) | rng.s0,
            "rng_seed_hex": "0x%016X" % ((rng.s1 << 32) | rng.s0),
            "rng_state": {"s0": rng.s0, "s1": rng.s1},
            "fixed_draws": (
                SHIP_POOL_FIXED_PREFIX_DRAWS
                + SHIP_POOL_FIXED_SUFFIX_DRAWS
            ),
            "dynamic_draws": candidate["dynamic_draws"],
            "total_draws": (
                SHIP_POOL_FIXED_PREFIX_DRAWS
                + candidate["dynamic_draws"]
                + SHIP_POOL_FIXED_SUFFIX_DRAWS
            ),
            "planets": candidate["planets"],
        })
    results.sort(key=lambda item: (
        item["total_draws"],
        item["rng_seed"],
    ))
    return {
        "candidates": results,
        "candidate_count": len(results),
        "trace_complete_except_locator_collisions": True,
        "confidence": "exact RNG trace; collision branch unresolved",
    }


def weighted_ship_class(rng, weights):
    """Choose a class exactly as FUN_1415d9c40's weighted subtraction loop.

    One base PersonalRNG shuffle is consumed. Boundary comparison is `<=`, as
    emitted by the decompiler. Returns the final class when floating-point
    rounding leaves the threshold past the last bucket.
    """
    weights = _normalise_weights(weights)
    total = _f32(0.0)
    for weight in weights:
        total = _f32(total + weight)
    if total <= 0.0:
        raise ValueError("at least one civilian ship weight must be positive")

    rng._shuffle()
    threshold = _f32(_f32(rng.s0 / 4294967296.0) * total)
    for class_id, weight in enumerate(weights):
        if threshold <= weight:
            return class_id
        threshold = _f32(threshold - weight)
    return SHIP_TYPE_COUNT - 1


def select_class_model(rng, class_id, model_classes):
    """Uniformly select one model index whose class field equals `class_id`.

    FUN_1415d9c40 consumes one shuffle even when no matching candidates exist;
    in that case its fallback multiply-high resolves against the full table.
    The returned metadata makes that unusual fallback visible to callers.
    """
    candidates = [
        index for index, candidate_class in enumerate(model_classes)
        if int(candidate_class) == int(class_id)
    ]
    rng._shuffle()
    if candidates:
        choice = (rng.s0 * len(candidates)) >> 32
        return {
            "model_index": candidates[choice],
            "candidate_count": len(candidates),
            "used_fallback": False,
        }
    if not model_classes:
        return {
            "model_index": None,
            "candidate_count": 0,
            "used_fallback": True,
        }
    choice = (rng.s0 * len(model_classes)) >> 32
    return {
        "model_index": choice,
        "candidate_count": 0,
        "used_fallback": True,
    }


def select_civilian_model(seed, weights, model_classes, forced_class=None):
    """Run the recovered two-draw class/model selector.

    With no override, draw 1 chooses one of 12 weighted classes and draw 2
    chooses uniformly among matching model records. A forced class models the
    class-8 branch after its separate deterministic gate.
    """
    rng = _rng(seed)
    class_id = (
        weighted_ship_class(rng, weights)
        if forced_class is None else int(forced_class)
    )
    selected = select_class_model(rng, class_id, model_classes)
    selected.update({
        "class_id": class_id,
        "class_name": SHIP_TYPE_NAMES[class_id],
        "rng_state_after": {"s0": rng.s0, "s1": rng.s1},
    })
    return selected


def special_class_override(
    candidate_seed,
    system_seed,
    candidate_class,
    enabled,
    normal_probability,
    class4_probability,
):
    """Port FUN_14151c030's deterministic class-8 override predicate."""
    candidate_class = int(candidate_class)
    if not enabled and candidate_class != 4:
        return False
    probability = (
        float(class4_probability)
        if enabled and candidate_class == 4
        else float(normal_probability)
    )
    if probability <= 0.0:
        return False
    if probability >= 1.0:
        return True

    value = u64(int(candidate_seed) ^ int(system_seed))
    value = u64(value * SYSTEM_HASH_MUL)
    value = u64(((value >> 47) ^ value ^ int(system_seed)) * SYSTEM_HASH_MUL)
    value = u64(((value >> 47) ^ value) * SYSTEM_HASH_MUL)
    low = u32(value)
    s0 = low or 1
    s1 = ((low >> 16) | (low << 16)) & 0xFFFFFFFF
    s1 ^= (value >> 32) & 0xFFFFFFFF
    s1 ^= low
    draw = u32(s0 * 0x5A76F899 + s1)
    return (draw / 4294967296.0) < probability


@dataclass(frozen=True)
class ShipPoolEntry:
    index: int
    seed: int
    base_class: int
    ship_class: int
    special_override: bool

    def as_dict(self):
        return {
            "index": self.index,
            "seed": self.seed,
            "seed_hex": "0x%016X" % self.seed,
            "base_class": self.base_class,
            "ship_class": self.ship_class,
            "class_name": SHIP_TYPE_NAMES[self.ship_class],
            "human_class_name": SHIP_TYPE_HUMAN_NAMES[self.ship_class],
            "class_description": SHIP_TYPE_DESCRIPTIONS[self.ship_class],
            "appearance_status": "not-decoded",
            "special_override": self.special_override,
        }


def generate_civilian_ship_pool(
    rng_seed,
    weights,
    pool_size,
    system_seed,
    *,
    override_enabled=False,
    normal_override_probability=0.0,
    class4_override_probability=0.0,
):
    """Build FUN_1415137f0's weighted per-system civilian ship seed pool.

    `rng_seed` is the cTkSeed/state at the start of this recovered segment, not
    yet the packed galactic address. For each positive, non-excluded class:

        count = max(1, trunc(pool_size * weight / sum(weights) + 0.5))

    Each entry consumes one GenSeed. Class 6 is exempt from the class-8
    override test, matching the game.
    """
    weights = _normalise_weights(weights)
    pool_size = int(pool_size)
    if pool_size < 0:
        raise ValueError("pool_size cannot be negative")
    total = _f32(0.0)
    for weight in weights:
        total = _f32(total + weight)
    if total <= 0.0:
        raise ValueError("at least one civilian ship weight must be positive")

    rng = _rng(rng_seed)
    entries = []
    counts = [0] * SHIP_TYPE_COUNT
    for class_id, weight in enumerate(weights):
        if weight <= 0.0 or class_id in POOL_EXCLUDED_CLASSES:
            continue
        count = int(_f32(_f32(pool_size * weight) / total) + _f32(0.5))
        count = max(1, count)
        counts[class_id] = count
        for _ in range(count):
            seed = rng.gen_seed().value
            overridden = (
                class_id != 6
                and special_class_override(
                    seed,
                    system_seed,
                    class_id,
                    override_enabled,
                    normal_override_probability,
                    class4_override_probability,
                )
            )
            entries.append(ShipPoolEntry(
                index=len(entries),
                seed=seed,
                base_class=class_id,
                ship_class=SPECIAL_OVERRIDE_CLASS if overridden else class_id,
                special_override=overridden,
            ))
    return {
        "entries": [entry.as_dict() for entry in entries],
        "class_counts": counts,
        "generated_count": len(entries),
        "requested_pool_size": pool_size,
        "rng_state_after": {"s0": rng.s0, "s1": rng.s1},
        "confidence": "algorithm-ported; caller-selected table and RNG state",
    }

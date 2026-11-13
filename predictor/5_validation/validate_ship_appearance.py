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
    forest = descriptors.parse_root_file(fighter_path)
    lib = descriptors.DescriptorLibrary()
    sel_a = descriptors.select(forest, 0x0123456789ABCDEF, lib)
    sel_b = descriptors.select(forest, 0xFEDCBA9876543210, lib)
    sel_c = descriptors.select(forest, 0xF1766BCDCF6D73FE, lib)
    # Self-regression pins for the build-26540391 walk (FUN_142ddd8f0 port with
    # ReferencePaths, LOD normalisation and the group-skip rules). The walk itself
    # is checked against live memory in validate_live_part_windows below.
    assert sel_a == ["_ENGINE_D", "_WINGS_D", "_COCKPIT_A", "_ANOSE_B", "_NOSEB_BASE",
                     "_LOGO1_A2", "_NUMBER4_A4", "_NUMBER3_A3", "_LOGO2_A3",
                     "_NUMBER2_A3", "_NUMBER1_A2"], sel_a
    assert sel_b == ["_ENGINE_D", "_WINGS_A", "_ACC_NONE", "_COCKPIT_D", "_LOGOR_A2",
                     "_LOGOL_A1"], sel_b
    assert sel_c[:5] == ["_ENGINE_B", "_WINGS_J", "_ACC_A6", "_WINGSJ_MID", "_COCKPIT_A"], sel_c
    assert len(sel_c) == 13

    print("ship proc descriptor selection determinism: PASS")
    validate_live_part_windows()
    validate_live_palette_set()
    validate_texture_option_choice()
    validate_ship_colour_pipeline()
    validate_system_rng_sentinel_seed()
    validate_system_rng_attractor_ledger()
    validate_crashed_ship_observations()
    validate_planet_biomes()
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


def validate_live_part_windows():
    """Predicted part lists vs live memory (build 26540391).

    For three owned ships (seeds from the save), memory held 6 consecutive part
    ids next to the ship's texture paths; each must be the exact slice [11:17]
    of the walk's output. The windows mix main-tree and ReferencePath-descriptor
    ids, so they only line up if the whole RNG path is right.
    """
    path = ROOT / "data/ship_descriptors/live_part_windows_26540391.json"
    fx = json.loads(path.read_text())
    lib = descriptors.DescriptorLibrary()
    for ship in fx["ships"]:
        raw = ROOT / "data/ship_descriptors/raw" / ship["descriptor"].replace("/", "__")
        parts = descriptors.select(descriptors.parse_root_file(raw), int(ship["seed"], 16), lib)
        start = ship["window_start"]
        assert parts[start:start + len(ship["live_window"])] == ship["live_window"], (ship, parts)
    print(f"ship part walk vs live memory windows: PASS ({len(fx['ships'])} ships, 6/6 in order each)")

def validate_live_palette_set():
    """System palette set (FUN_14063a460 port) vs live memory (build 26540391).

    66 palettes x 5 colours drawn from basecolourpalettes.mbin with the
    solar-system cTkSeed (the packed universe address). Compares every index
    and, via SHA-256, every RGBA float of the 66 in-memory records. AI ships of
    classes 2..6 pass this set to their procedural textures (CacheShips).
    """
    import hashlib
    import palettes

    if not palettes.BASE_PALETTES.exists():
        print("system palette set vs live memory: SKIP (data/palettes/basecolourpalettes.mbin "
              "not extracted)")
        return
    fx = json.loads((ROOT / "data/palettes/live_palette_set_26540391.json").read_text())
    pset = palettes.palette_set(palettes.cTkSeed(int(fx["seed"], 16), bool(fx["seed_valid"])))
    assert [idx for _, idx in pset] == fx["indices"]
    packed = palettes.pack_palette_set(pset)
    digest = hashlib.sha256(b"".join(packed[p * 0x70:p * 0x70 + 0x64] for p in range(66)))
    assert digest.hexdigest() == fx["sha256_records"]
    print("system palette set vs live memory: PASS (66/66 palettes, indices and RGBA bit-exact)")


def validate_texture_option_choice():
    """TkProceduralTextureList parser + FUN_14063f2f0 port: self-consistency only.

    Every spacecraft texture list must parse to sane fields (layouts from the
    game's reflection tables). The chooser output for a fixed list order and seed
    is pinned so refactors can't change it silently. NOT live-verified: the
    texture-list order inside the game's cache is still unknown.
    """
    import palettes
    import procedural_textures as pt

    tex_dir = ROOT / "data/procedural_textures"
    files = sorted(tex_dir.glob("*.texture.mbin"))
    if not files or not palettes.BASE_PALETTES.exists():
        print("ship texture option choice: SKIP (run 1_extraction/extract_ship_textures.py)")
        return
    n = 0
    for f in files:
        for layer in pt.load_texture_list(f).layers:
            for t in layer.textures:
                assert t.texture_name.startswith("TEXTURES/"), (f, t)
                assert 0 <= t.palette < 0x42 and 0 <= t.colour_alt <= 7 and t.gameplay_use in (0, 1, 2), (f, t)
                n += 1
    assert len(files) == 96 and n == 460, (len(files), n)

    prefix = "textures__common__spacecraft__fighters__shared__"
    lists = [pt.load_texture_list(tex_dir / f"{prefix}{name}.texture.mbin")
             for name in ("primary", "secondary", "trims", "tertiary",
                          "hqtrim_primary", "hqtrim_secondary")]
    pset = palettes.palette_set(0xA300FC164930)
    got = [(c.layer, c.option, c.colour_alt, c.palette)
           for c in pt.choose_options(lists, 0x9C8DF93388C4D180, pset)]
    assert got == [("BASE", "PAINTED", 4, 10), ("OVERLAYS", "", 0, 4),
                   ("BASE", "PAINTED", 0, 10), ("BASE", "", 4, 20)], got
    print(f"ship texture option choice: PASS (96 lists / {n} textures parse; chooser "
          "self-regression pinned; NOT live-verified, cache list order unknown)")


def validate_ship_colour_pipeline():
    """Seed -> parts -> materials -> texture lists -> options, end to end (offline).

    Self-regression only. Step 2 (material order = depth-first over the selected
    scene, unique materials) is a HYPOTHESIS for the model resource's material
    list; see okf/findings/ship-texture-option-choice-26540391.md.
    """
    import palettes
    import ship_colours

    try:
        seed = 0x1821B5E45320E751   # owned ship #8 (scientific), Resource.Seed from the save
        r = ship_colours.ship_colours(
            "models/common/spacecraft/scientific/scientific_proc.descriptor.mbin",
            seed, palettes.palette_set(seed))
    except FileNotFoundError as exc:
        print(f"ship colour pipeline: SKIP (game files unavailable: {exc})")
        return
    assert (len(r.parts), len(r.materials), [len(x) for x in r.lists]) == (18, 53, [23, 0]), r
    got = [(c.layer, c.group, c.option, c.colour_alt, c.palette) for c in r.options[0]]
    assert got[:5] == [("PAINTALT", "", "", 1, 10), ("PAINT1", "", "SHINY", 0, 9),
                       ("BASE", "", "PANELS", 0, 20), ("OVERLAY", "DECALSMALLSIGN", "", 0, 4),
                       ("BASE", "DECALSMALLSIGN", "A", 3, 10)], got
    assert len(got) == 12
    print("ship colour pipeline: PASS (scientific #8: 53 materials, 23 lists, 12 options; "
          "self-regression, material order is a hypothesis)")


def validate_system_rng_sentinel_seed():
    """System RNG = reseed_scrambled(packed UA); solar+0x2490 = GenSeed after 1080 shuffles.

    solar+0x2490 seeds the per-system CRASHSITE_SENTINEL ship that
    cGcAISpaceshipManager::CacheShips preloads. The draw count is specific to
    this system (it follows planets and the pool); the seeding is general.
    """
    from prng import cTkPersonalRNG

    fx = json.loads((ROOT / "data/ship_descriptors/live_system_rng_26540391.json").read_text())
    rng = cTkPersonalRNG()
    rng.reseed_scrambled(int(fx["packed_ua"], 16))
    for _ in range(fx["crashsite_sentinel_seed_draw"]):
        rng._shuffle()
    assert rng.gen_uint64() == int(fx["fields"]["solar+0x2490"], 16)
    print("system RNG vs live solar+0x2490: PASS (scrambled(UA), GenSeed after 1080 shuffles)")


def validate_system_rng_attractor_ledger():
    """Address -> bodies -> attractors -> civilian pool -> sentinel seed, 2 live systems.

    Everything is computed from the packed UA alone (system_rng) and compared
    with live memory: 10 body positions (<=1.5 units), 348 accepted attractor
    positions (<=1.5 units) and type flags, pool starts 996/898, 42 pool seeds and
    ship types, and solar+0x2490.
    """
    import math
    sys.path.insert(0, str(ROOT / "4_seed_engine"))
    import system_rng

    fx = json.loads((ROOT / "data/ship_descriptors/live_system_rng_26540391.json").read_text())
    n_att = 0
    for ua_hex, s in fx["systems"].items():
        ua = int(ua_hex, 16)
        bodies = system_rng.body_layout(ua)
        for b, live in zip(bodies, s["body_positions"]):
            assert math.dist(b["position"], live) <= 1.5, (ua_hex, b, live)
        _, att = system_rng.attractors(ua, bodies)
        for a in att[:len(s["accepted_attractors"])]:
            live = s["attractors"][f"ATTRACT_{a['body']}"]
            assert len(a["accepted"]) == len(live), (ua_hex, a["body"])
            for m, l in zip(a["accepted"], live):
                assert math.dist(m["position"], l[:3]) <= 1.5 and m["type"] == l[3]  # game sin/cos are custom (FUN_1402014e0)
                n_att += 1
        assert [a["rolled"] for a in att] == s["rolled_attractors"]
        assert system_rng.pool_start(ua) == s["pool_start"]
        pool = system_rng.civilian_pool(ua)
        assert [(int(e["seed_hex"], 16), e["ship_class"]) for e in pool] == \
            [(int(x, 16), c) for x, c in s["pool"]], ua_hex
        assert system_rng.sentinel_seed(ua) == int(s["solar+0x2490"], 16)
    print(f"system generator offline vs live: PASS ({len(fx['systems'])} systems; "
          f"bodies, {n_att} attractors, pool starts, 42 pool seeds+types, sentinel seeds)")


def validate_crashed_ship_observations():
    """Crashed ship type and C/B/A/S class from the site mSeed vs in-game sightings."""
    sys.path.insert(0, str(ROOT / "4_seed_engine"))
    import system_rng

    fx = json.loads((ROOT / "data/crash_sites/fixtures/crashed_ship_observations.json").read_text())
    n_type = n_class = 0
    for o in fx["observations"]:
        p = system_rng.crashed_ship(int(o["mseed"], 16), int(o["system_ua"], 16))
        assert p["type_name"] == o["seen_type"], (o["mseed"], p)
        n_type += 1
        if o["seen_class"]:
            assert p["class"] == o["seen_class"], (o["mseed"], p)
            n_class += 1
    print(f"crashed ship type/class vs in-game sightings: PASS ({n_type} types, {n_class} classes)")


def validate_planet_biomes():
    """Biome, subtype and class of every body from the address vs live and 5.97 data."""
    sys.path.insert(0, str(ROOT / "4_seed_engine"))
    import planets

    fx = json.loads((ROOT / "data/ship_descriptors/live_system_rng_26540391.json").read_text())
    n = 0
    for ua_hex, s in fx["systems"].items():
        got = [[p["biome"], p["subtype"], p["class"]] for p in planets.planet_biomes(int(ua_hex, 16))]
        assert got == s["planets"], (ua_hex, got)
        n += len(got)
    old = json.loads((ROOT / "data/crash_sites/fixtures/planet_attrs_groundtruth.json").read_text())
    got = [(p["biome"], p["subtype"]) for p in planets.planet_biomes(int(old["system_ua_hex"], 16))]
    assert got == [(q["planet_type"], q["relic_gate"]) for q in old["planets"]], got
    n += len(got)
    print(f"planet biome/subtype/class from the address: PASS ({n} planets, 3 systems incl. one 5.97 capture)")


if __name__ == "__main__":
    main()

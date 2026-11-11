#!/usr/bin/env python3
"""Confidence-labelled ship appearance helpers for NMS 5.97."""
from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "data/ship_descriptors/nms_5_97_ship_scene_catalog.json"


def appearance_status(ship_seed: int | None = None, ship_type: int | None = None) -> dict:
    catalog = json.loads(CATALOG.read_text())
    primary = {item["id"] for item in catalog["files"].values()}
    aliases = set(catalog["aliases"])
    return {
        "predicted": False,
        "ship_seed": ship_seed,
        "ship_seed_hex": None if ship_seed is None else f"0x{ship_seed:016X}",
        "ship_type": ship_type,
        "confidence": "data recovered; seed-to-visible-module parity pending",
        "catalog": {
            "format": catalog["format"],
            "files": len(catalog["files"]),
            "aliases": len(catalog["aliases"]),
            "groups": {key: len(value) for key, value in catalog["groups"].items()},
        },
        "validated_core_live_ids": sorted(
            item for item in primary | aliases
            if item in {
                "_COCKPIT_A", "_COCKPIT_D", "_CANOPY_B", "_CACC_A",
                "_CACC_NONE", "_CONTAINER_C", "_CARGO_A", "_CARGO_CONTC",
                "_CARGOSMALL_C", "_WINGS_B", "_SUBWINGS_B3",
                "_SUBWINGS_NULL27", "_THRUSTERS_A1", "_ENGINES_A",
            }
        ),
        "blocking_inputs": [
            "scene-node descriptor root/order",
            "scene-node filter/null/exclusion rules",
            "paired live ship seed and selected visible-module vector",
            "color/decal/procedural texture selection",
        ],
    }

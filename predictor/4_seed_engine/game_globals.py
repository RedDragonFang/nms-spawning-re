#!/usr/bin/env python3
"""Versioned NMS runtime-global data used by the generator ports."""
from functools import lru_cache
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOLAR_GLOBALS_PATH = (
    ROOT / "data" / "game_globals" / "nms_5_97_solar.json"
)
DEFAULT_SHIP_MODELS_PATH = (
    ROOT / "data" / "game_globals" / "nms_5_97_ship_models.json"
)


@lru_cache(maxsize=None)
def load_solar_globals(path=None):
    source = Path(path) if path is not None else DEFAULT_SOLAR_GLOBALS_PATH
    with source.open(encoding="utf-8") as handle:
        data = json.load(handle)
    rows = data.get("spaceship_weighting_rows", ())
    if len(rows) != 8:
        raise ValueError("NMS 5.97 solar globals must contain 8 ship rows")
    if any(len(row.get("weights", ())) != 12 for row in rows):
        raise ValueError("every ship weighting row must contain 12 floats")
    return data


def solar_values():
    return load_solar_globals()["values"]


def solar_value(name):
    try:
        return solar_values()[name]
    except KeyError as error:
        raise KeyError("unknown solar global: %s" % name) from error


def spaceship_weighting_row(alien_race):
    index = int(alien_race)
    rows = load_solar_globals()["spaceship_weighting_rows"]
    if not 0 <= index < len(rows):
        raise ValueError(
            "NMS 5.97 has ship weighting rows for AlienRace 0..7"
        )
    return tuple(rows[index]["weights"])


@lru_cache(maxsize=None)
def load_ship_models(path=None):
    source = Path(path) if path is not None else DEFAULT_SHIP_MODELS_PATH
    with source.open(encoding="utf-8") as handle:
        data = json.load(handle)
    lists = data.get("ship_type_lists", ())
    models = data.get("models", ())
    if len(lists) != 6:
        raise ValueError("NMS 5.97 ship data must contain 6 type lists")
    if len(models) != 30:
        raise ValueError("NMS 5.97 ship data must contain 30 model records")
    known_ids = {model["id"] for model in models}
    if any(
        model_id not in known_ids
        for type_list in lists
        for model_id in type_list["model_ids"]
    ):
        raise ValueError("ship type list references an unknown model ID")
    return data

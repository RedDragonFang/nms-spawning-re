#!/usr/bin/env python3
"""Regression checks for first-wave prediction support boundaries."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "4_seed_engine"))

from first_wave import (  # noqa: E402
    SUPPORTED_CONTEXTS,
    assert_first_wave_supported,
    first_wave_status,
)


def main():
    assert "space_station_reload" in SUPPORTED_CONTEXTS
    status = first_wave_status("space_station_reload")
    assert status["predicted"] is False
    assert status["known_static_path"]["ambient_scheduler"] == "FUN_1415d3e60"
    assert status["known_static_path"]["ship_selector"] == "FUN_1415d9c40"
    assert status["known_static_path"]["seed_label"] == "SHIP_SEED"
    assert "scheduler RNG/reset state" in status["blocking_inputs"]

    try:
        assert_first_wave_supported("space_station_reload")
    except NotImplementedError as exc:
        assert "scheduler/reset state" in str(exc)
    else:
        raise AssertionError("first-wave prediction must not claim support")

    print("first-wave support boundary: PASS")
    print("first-wave address-only refusal: PASS")


if __name__ == "__main__":
    main()

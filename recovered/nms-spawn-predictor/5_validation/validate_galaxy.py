#!/usr/bin/env python3
"""One-command validation for the address -> system/planet seed cascade."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "4_seed_engine"))
from galaxy import _threefry4x64
from validate_planet_layout import main as validate_planets
from validate_system_attributes import main as validate_attributes
from validate_systems import main as validate_systems

THREEFRY_ZERO_VECTOR = (
    0x09218EBDE6C85537,
    0x55941F5266D86105,
    0x4BD25E16282434DC,
    0xEE29EC846BD2E40B,
)


def main():
    threefry_ok = tuple(_threefry4x64((0, 0, 0, 0), (0, 0, 0, 0))) == \
        THREEFRY_ZERO_VECTOR
    print("Threefry4x64-20 reference vector:",
          "PASS" if threefry_ok else "FAIL")
    systems_ok = validate_systems()
    attributes_ok = validate_attributes()
    planets_ok = validate_planets()
    return threefry_ok and systems_ok and attributes_ok and planets_ok


if __name__ == "__main__":
    ok = main()
    print("FULL GALAXY VALIDATION", "PASS" if ok else "FAIL")

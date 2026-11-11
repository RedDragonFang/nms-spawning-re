#!/usr/bin/env python3
"""Validate packed UniverseAddress -> SolarSystem discovery seed."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "4_seed_engine"))
from galaxy import system_seed

DATA = os.path.join(os.path.dirname(__file__), "..", "data", "known_spawns",
                    "validation_set.json")


def main():
    records = json.load(open(DATA))["solarsystem_discoveries"]
    hits = sum(
        system_seed(record["ua"]) == int(record["vp"][0], 16)
        for record in records
    )
    print("system seeds reproduced from address: %d/%d" % (hits, len(records)))
    return hits == len(records)


if __name__ == "__main__":
    ok = main()
    print("VALIDATION", "PASS" if ok else "FAIL")

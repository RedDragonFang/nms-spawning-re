#!/usr/bin/env python3
"""Regression checks for the ported StarSystemKeyAttributes core."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "4_seed_engine"))
from galaxy import system_key_attributes

DATA = os.path.join(os.path.dirname(__file__), "..", "data", "known_spawns",
                    "validation_set.json")


def main():
    records = json.load(open(DATA))["solarsystem_discoveries"]
    valid = 0
    for record in records:
        attributes = system_key_attributes(record["ua"])
        ok = (
            0 <= attributes["trading_class"] <= 6
            and 0 <= attributes["wealth_class"] <= 3
            and 0 <= attributes["conflict_level"] <= 3
            and (
                0 <= attributes["alien_race"] <= 2
                or attributes["alien_race"] == 7
            )
            and 0 <= attributes["star_type"] <= 4
            and 1 <= attributes["base_count"] <= 6
            and 0 <= attributes["additional_count"] <= 2
            and attributes["runtime_modifiers_resolved"]
            and not (
                attributes["abandoned"]
                and (attributes["empty"] or attributes["pirate"])
            )
            and not (attributes["empty"] and attributes["pirate"])
        )
        valid += ok
    print("system attribute draw-order regressions: %d/%d" %
          (valid, len(records)))
    return valid == len(records)


if __name__ == "__main__":
    ok = main()
    print("VALIDATION", "PASS" if ok else "FAIL")

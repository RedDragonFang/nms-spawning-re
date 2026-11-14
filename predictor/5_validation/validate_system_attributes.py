#!/usr/bin/env python3
"""Regression checks for the ported StarSystemKeyAttributes core."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "4_seed_engine"))
from galaxy import planet_layout_from_address, system_key_attributes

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
    return valid == len(records) and emulated()


KEYS = ("trading_class", "wealth_class", "conflict_level", "alien_race", "star_type", "tag",
        "anomaly", "base_count", "insertion_limit", "additional_count", "abandoned", "pirate",
        "giant_planet", "gas_giant")


def emulated():
    """Every field and body against the game's own FUN_1413545b0 / FUN_141355660
    run in the emulator (1500 random systems, 500 purple)."""
    fx = json.load(open(os.path.join(os.path.dirname(DATA), "..", "galaxy",
                                     "key_attributes_emulated_26540391.json")))
    bad = 0
    for row in fx["systems"]:
        ua = int(row["ua"], 16)
        a = system_key_attributes(ua)
        got = [int(a[k]) for k in KEYS]
        bodies = [[b["type"], "%016x" % b["seed"]] for b in planet_layout_from_address(ua)]
        if got != row["attrs"] or bodies != row["bodies"]:
            bad += 1
            if bad <= 3:
                print("  mismatch", row["ua"], got, row["attrs"])
    n = len(fx["systems"])
    giants = sum(r["attrs"][12] for r in fx["systems"])
    print("key attributes + body layout vs emulated game: %d/%d (%d purple, %d giant-planet systems)"
          % (n - bad, n, sum(r["attrs"][4] == 4 for r in fx["systems"]), giants))
    return bad == 0


if __name__ == "__main__":
    ok = main()
    print("VALIDATION", "PASS" if ok else "FAIL")

#!/usr/bin/env python3
"""Validate address-only planet layout generation at saved planet slots."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "4_seed_engine"))
from galaxy import planet_seed

SAVE = os.path.join(os.path.dirname(__file__), "..", "data", "known_spawns",
                    "save_deobf.json")


def main():
    data = json.load(open(SAVE))
    records = data["DiscoveryManagerData"]["DiscoveryData-v1"]["Store"]["Record"]
    planets = []
    for record in records:
        dd = record.get("DD", {})
        if dd.get("DT") != "Planet":
            continue
        ua = dd["UA"] if isinstance(dd["UA"], int) else int(dd["UA"], 16)
        planets.append((ua, int(dd["VP"][0], 16)))

    matched = sum(planet_seed(ua) == expected for ua, expected in planets)
    print("address-only planet seeds at exact P slots: %d/%d" %
          (matched, len(planets)))
    return matched == len(planets)


if __name__ == "__main__":
    ok = main()
    print("VALIDATION", "PASS" if ok else "FAIL")

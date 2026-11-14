#!/usr/bin/env python3
"""Web app API gate: address parsing and the human-verified crashed ship.

Runs the Flask app in-process. Checks that every accepted address form resolves
to the home system, that the crash-site list for its planet 1 contains the
pre-predicted site where a crashed B-class Shuttle was found (2026-11-12), and
that the search endpoint only returns existing systems.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "6_ui" / "backend"))

from app import app  # noqa: E402

HOME = "0xa300fc164930"


def main():
    c = app.test_client()
    for body in ({"address": "00A3FC164930"}, {"address": "10A3FC164930"},
                 {"address": HOME}, {"address": "012F:007B:0963:00A3"},
                 {"x": -1744, "y": -4, "z": 356, "system": 163}):
        d = c.post("/api/system", json=body).get_json()
        assert d.get("ua") == HOME, (body, d)
    assert d["exists"] and d["region_system_count"] == 220, d
    assert len(d["pool"]) == 21 and sum(p["type_id"] == 6 for p in d["pool"]) == 1
    print("web api address forms: PASS (glyphs, booster coords, packed UA, x/y/z)")

    d = c.post("/api/crash-sites", json={"address": HOME, "planet": 1}).get_json()
    site = next(s for s in d["crash_sites"] if s["id"] == "0xbc8fad15e8e3d333")
    assert (site["lat"], site["long"], site["type"]) == (-32.83, 102.84, "Shuttle") and site["class"] == "B", site   # B seen in game and in memory
    home = c.post("/api/system", json={"address": HOME}).get_json()
    assert site["pool"] == 14 and home["pool"][14]["seed"] == "0x7CC040C5AFCB298E", site   # live resource seed
    assert d["class_odds"] == {"C": 49.0, "B": 35.0, "A": 15.0, "S": 1.0}, d["class_odds"]
    assert len(d["crash_sites"]) == 422, len(d["crash_sites"])
    print("web api crash sites: PASS (422 on home planet 1, incl. the verified B-class Shuttle; class odds by wealth)")

    assert d["building_counts"]["DistressSignal"] == 422 and d["sites_rolled"] == 443910, d["sites_rolled"]
    b = c.post("/api/buildings", json={"address": HOME, "planet": 1, "classes": ["Monolith"]}).get_json()
    assert len(b["buildings"]["Monolith"]) == d["building_counts"]["Monolith"], b.keys()
    assert c.post("/api/buildings", json={"address": HOME, "planet": 1, "classes": ["Nope"]}).status_code == 400
    assert c.post("/api/crash-sites", json={"address": HOME, "planet": 9}).status_code == 400
    summary = c.post("/api/system-crashes", json={"address": HOME}).get_json()
    assert [p["crash_sites"] for p in summary["planets"]][0] == 422 and len(summary["planets"]) == 5
    print("web api buildings and system crash summary: PASS")

    r = c.post("/api/region", json={"x": -1744, "y": -4, "z": 356}).get_json()
    assert r["count"] == 220 and [s["system"] for s in r["systems"]] == list(range(1, 221))
    row = r["systems"][162]
    assert row["glyphs"] == "00A3FC164930" and row["exotic_parts"][0] == "_SCLASSSHIP_ROY", row
    assert c.post("/api/region", json={"x": 5000, "y": 0, "z": 0}).status_code == 400
    purple = c.post("/api/system", json={"x": -1744, "y": -4, "z": 356, "system": 1001}).get_json()
    assert purple["kind"] == "purple" and purple["exists"] and purple["star"] == "Purple", purple["kind"]
    assert c.post("/api/system", json={"address": "30A3FC164930"}).get_json()["requested_planet"] == 3
    for name in ("", "static/app.js", "static/app.css"):
        assert c.get("/" + name).status_code == 200, name
    print("web api region listing, purple range, static files: PASS")

    d = c.post("/api/search", json={"x": -1744, "y": -4, "z": 356, "systems": [1, 4095]}).get_json()
    assert d["count"] == 220 and all(h["exists"] for h in d["hits"]), d["count"]
    print("web api search: PASS (220/220 existing systems in the home region)")


if __name__ == "__main__":
    main()

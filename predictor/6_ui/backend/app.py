#!/usr/bin/env python3
"""Flask backend for the NMS Spawn Predictor (build 26540391 engine).

Every endpoint computes from the address alone through 4_seed_engine/system_report.py:

  POST /api/system          address -> system report (existence, attributes, planets, ship pool)
  POST /api/crash-sites     address + planet -> rolled crashed-ship sites, building counts
  POST /api/buildings       address + planet + classes -> site coordinates per building class
  POST /api/system-crashes  address -> crashed ships per planet by type and class
  POST /api/region          region x,y,z -> every existing system, one row each (disk-cached)
  POST /api/search          region + filters -> full reports (same as tools/search_systems.py)
"""
import os
import sys
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "4_seed_engine"))
import system_report as sr  # noqa: E402

FRONTEND = ROOT / "6_ui" / "frontend"
MAX_SEARCH_REGIONS = 27          # radius 1
MAX_SEARCH_HITS = 300
MAX_BUILDING_CLASSES = 8
app = Flask(__name__, static_folder=None)


def _ua(d):
    g = int(d.get("galaxy", 0))
    if d.get("address"):
        return sr.parse_address(d["address"], g)
    return sr.address_from_coords(int(d["x"]), int(d["y"]), int(d["z"]), int(d["system"]), g)


def _route(fn):
    def wrapper():
        try:
            return jsonify(fn(request.get_json(force=True) or {}))
        except KeyError as e:
            return jsonify({"error": f"missing field {e}"}), 400
        except (TypeError, ValueError) as e:
            return jsonify({"error": str(e) or type(e).__name__}), 400
    wrapper.__name__ = fn.__name__
    return wrapper


@app.route("/")
def index():
    return send_from_directory(str(FRONTEND), "index.html")


@app.route("/static/<path:name>")
def static_file(name):
    return send_from_directory(str(FRONTEND), name)


@app.route("/api/health")
def health():
    return jsonify({"status": "ok", "engine_version": sr.ENGINE_VERSION})


@app.route("/api/system", methods=["POST"])
@_route
def api_system(d):
    """{address | x,y,z,system} [+ galaxy] -> system report.

    `requested_planet` echoes the planet digit of a glyph address (1..), if any.
    """
    rep = dict(sr.system_report(_ua(d)))
    planet = sr.address_planet(d["address"]) if d.get("address") else 0
    if 1 <= planet <= len(rep["planets"]):
        rep["requested_planet"] = planet
    return rep


@app.route("/api/crash-sites", methods=["POST"])
@_route
def api_crash_sites(d):
    """{address | x,y,z,system, planet} -> rolled crashed-ship sites on that planet,
    plus the number of rolled sites of every building class."""
    return sr.planet_crash_sites(_ua(d), int(d["planet"]))


@app.route("/api/buildings", methods=["POST"])
@_route
def api_buildings(d):
    """{address, planet, classes: [BuildingClass, ...]} -> {class: [[lat, long], ...]}."""
    classes = list(d.get("classes", []))[:MAX_BUILDING_CLASSES]
    return sr.planet_buildings(_ua(d), int(d["planet"]), classes)


@app.route("/api/system-crashes", methods=["POST"])
@_route
def api_system_crashes(d):
    """{address} -> crashed ships on every planet, counted by type and class."""
    return sr.system_crash_summary(_ua(d))


@app.route("/api/region", methods=["POST"])
@_route
def api_region(d):
    """{x,y,z, galaxy} -> every existing system of the region, one summary row each."""
    return sr.region_systems(int(d["x"]), int(d["y"]), int(d["z"]), int(d.get("galaxy", 0)))


@app.route("/api/search", methods=["POST"])
@_route
def api_search(d):
    """{x,y,z, radius, systems:[lo,hi], race, wealth, exotic_parts, biomes, galaxy}."""
    radius = int(d.get("radius", 0))
    if (2 * radius + 1) ** 2 * min(2 * radius + 1, 3) > MAX_SEARCH_REGIONS:
        raise ValueError("radius must be 0 or 1 in the web app; use tools/search_systems.py for more")
    lo, hi = (int(v) for v in d.get("systems", (1, 120)))
    opt = lambda k: None if d.get(k) in (None, "") else int(d[k])
    hits = sr.search((int(d["x"]), int(d["y"]), int(d["z"])), radius, (lo, hi), int(d.get("galaxy", 0)),
                     opt("race"), opt("wealth"), [p for p in d.get("exotic_parts", []) if p],
                     [b for b in d.get("biomes", []) if b], limit=MAX_SEARCH_HITS)
    return {"count": len(hits), "truncated": len(hits) >= MAX_SEARCH_HITS, "hits": hits}


if __name__ == "__main__":
    host = os.environ.get("NMS_PREDICTOR_HOST", "127.0.0.1")
    port = int(os.environ.get("NMS_PREDICTOR_PORT", "5000"))
    print("NMS Spawn Predictor -> http://%s:%d  (engine %s)" % (host, port, sr.ENGINE_VERSION))
    app.run(host=host, port=port, debug=False)

#!/usr/bin/env python3
"""Flask backend for the NMS Spawn Predictor (build 26540391 engine).

Every endpoint computes from the address alone through 4_seed_engine/system_report.py.
The recovered NMS 5.97 endpoints (roster, crash-site catalog, appearance and
first-wave stubs) were removed on 2026-11-13: they ran stale 5.97 code paths.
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
        except (KeyError, TypeError, ValueError) as e:
            return jsonify({"error": f"{type(e).__name__}: {e}"}), 400
    wrapper.__name__ = fn.__name__
    return wrapper


@app.route("/")
def index():
    return send_from_directory(str(FRONTEND), "index.html")


@app.route("/api/health")
def health():
    return jsonify({"status": "ok", "engine_version": sr.ENGINE_VERSION})


@app.route("/api/system", methods=["POST"])
@_route
def api_system(d):
    """{address | x,y,z,system} [+ galaxy] -> system report."""
    return sr.system_report(_ua(d))


@app.route("/api/crash-sites", methods=["POST"])
@_route
def api_crash_sites(d):
    """{address | x,y,z,system, planet} -> rolled crashed-ship sites on that planet."""
    return sr.planet_crash_sites(_ua(d), int(d["planet"]))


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

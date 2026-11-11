#!/usr/bin/env python3
"""
Flask backend for the NMS Spawn Predictor.

Serves the static frontend and exposes the prediction engine over JSON.
Deliberately dependency-light (Flask only) — see docs/research_log.md Phase 6
for why the UI is a single static page rather than a create-react-app build
(npm install is RAM-heavy and was implicated in an OOM; the API is React-ready).
"""
import sys
import os
from pathlib import Path

from flask import Flask, request, jsonify, send_from_directory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "4_seed_engine"))
from predictor import (
    ENGINE_VERSION, get_game_globals, get_ship_models,
    predict_body_geometry, predict_glyphs, predict_ship_model,
    predict_ship_pool, predict_ship_resource, predict_ship_roster,
    predict_system, predict_first_wave_status, predict_known_crash_site,
    predict_crash_sites, predict_ship_appearance_status,
    predict_system_ship_outlook,
    resolve_ship_trace, trace_ship_pool_rng,
)

FRONTEND = ROOT / "6_ui" / "frontend"
app = Flask(__name__, static_folder=None)


@app.route("/")
def index():
    return send_from_directory(str(FRONTEND), "index.html")


@app.route("/health")
@app.route("/api/health")
def health():
    return jsonify({"status": "ok", "engine_version": ENGINE_VERSION})


@app.route("/api/game-globals")
def api_game_globals():
    return jsonify(get_game_globals())


@app.route("/api/ship-models")
def api_ship_models():
    return jsonify(get_ship_models())


@app.route("/predict/coords", methods=["POST"])
def predict_coords():
    d = request.get_json(force=True)
    try:
        addr = {
            "voxel_x": int(d["voxel_x"]), "voxel_y": int(d["voxel_y"]),
            "voxel_z": int(d["voxel_z"]), "solar_system_index": int(d["solar_system_index"]),
            "planet_index": int(d.get("planet_index", 0)), "galaxy": int(d.get("galaxy", 0)),
        }
        return jsonify(predict_system(addr))
    except (KeyError, ValueError) as e:
        return jsonify({"error": str(e)}), 400


@app.route("/predict/glyphs", methods=["POST"])
def predict_glyphs_route():
    d = request.get_json(force=True)
    try:
        return jsonify(predict_glyphs(
            d.get("glyphs", ""), int(d.get("galaxy", 0))))
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/predict", methods=["POST"])
def api_predict():
    d = request.get_json(force=True)
    try:
        if d.get("glyphs"):
            return jsonify(predict_glyphs(d["glyphs"], d.get("galaxy", 0)))
        if "universe_address" in d:
            return jsonify(predict_system(d["universe_address"]))
        return jsonify(predict_system(d))
    except (KeyError, TypeError, ValueError) as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/ships/pool", methods=["POST"])
def api_ship_pool():
    try:
        return jsonify(predict_ship_pool(request.get_json(force=True)))
    except (KeyError, TypeError, ValueError) as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/ships/select", methods=["POST"])
def api_ship_select():
    try:
        return jsonify(predict_ship_model(request.get_json(force=True)))
    except (KeyError, TypeError, ValueError) as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/ships/model-resource", methods=["POST"])
def api_ship_model_resource():
    try:
        return jsonify(
            predict_ship_resource(request.get_json(force=True))
        )
    except (KeyError, TypeError, ValueError) as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/ships/trace", methods=["POST"])
def api_ship_trace():
    try:
        return jsonify(trace_ship_pool_rng(request.get_json(force=True)))
    except (KeyError, TypeError, ValueError) as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/ships/geometry", methods=["POST"])
def api_ship_geometry():
    try:
        return jsonify(predict_body_geometry(request.get_json(force=True)))
    except (KeyError, TypeError, ValueError) as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/ships/resolve", methods=["POST"])
def api_ship_resolve():
    try:
        return jsonify(resolve_ship_trace(request.get_json(force=True)))
    except (KeyError, TypeError, ValueError) as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/ships/roster", methods=["POST"])
def api_ship_roster():
    try:
        return jsonify(predict_ship_roster(request.get_json(force=True)))
    except (KeyError, TypeError, ValueError) as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/system/outlook", methods=["POST"])
def api_system_outlook():
    """Offline 'ships this system can produce' incl. exotic presence; crashes
    draw from the same pool (exact site/identity needs the in-game companion)."""
    try:
        return jsonify(predict_system_ship_outlook(request.get_json(force=True)))
    except (KeyError, TypeError, ValueError) as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/crash-sites/known-site", methods=["POST"])
def api_known_crash_site():
    try:
        return jsonify(predict_known_crash_site(request.get_json(force=True)))
    except (KeyError, TypeError, ValueError) as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/crash-sites/predict", methods=["POST"])
def api_crash_sites_predict():
    try:
        return jsonify(predict_crash_sites(request.get_json(force=True)))
    except (KeyError, TypeError, ValueError) as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/traffic/first-wave", methods=["POST"])
def api_first_wave():
    try:
        return jsonify(predict_first_wave_status(request.get_json(force=True)))
    except (KeyError, TypeError, ValueError) as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/ships/appearance", methods=["POST"])
def api_ship_appearance():
    try:
        return jsonify(predict_ship_appearance_status(request.get_json(force=True)))
    except (KeyError, TypeError, ValueError) as e:
        return jsonify({"error": str(e)}), 400


if __name__ == "__main__":
    host = os.environ.get("NMS_PREDICTOR_HOST", "127.0.0.1")
    port = int(os.environ.get("NMS_PREDICTOR_PORT", "5000"))
    print(
        "NMS Spawn Predictor -> http://%s:%d  (engine %s)"
        % (host, port, ENGINE_VERSION)
    )
    app.run(host=host, port=port, debug=False)

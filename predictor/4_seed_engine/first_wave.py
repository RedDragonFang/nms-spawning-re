#!/usr/bin/env python3
"""First-wave / ambient traffic prediction boundary for NMS 5.97.

The system ship pool is deterministic, but station/trading-post arrival order is
not currently an address-only value. The ambient caller recovered at
FUN_1415d3e60 derives a per-spawn `SHIP_SEED` from scheduler/spread-point state
before calling the already-ported ship selector. This module makes that boundary
explicit so UI/API code can refuse unsupported first-wave claims instead of
presenting pool order as arrival order.
"""
from __future__ import annotations

SUPPORTED_CONTEXTS = (
    "space_station_reload",
    "trading_post_reload",
    "warp_arrival",
    "pulse_arrival",
)


def first_wave_status(context: str | None = None) -> dict:
    """Return the current support status for first-wave prediction."""
    requested = context or "unspecified"
    return {
        "predicted": False,
        "context": requested,
        "supported_contexts": list(SUPPORTED_CONTEXTS),
        "confidence": "unavailable; scheduler state not ported",
        "blocking_inputs": [
            "scheduler RNG/reset state",
            "spread-point seed stream",
            "docking/landing slot availability",
            "elapsed-time and local-session interference",
        ],
        "known_static_path": {
            "ambient_scheduler": "FUN_1415d3e60",
            "ship_selector": "FUN_1415d9c40",
            "seed_label": "SHIP_SEED",
            "selector_status": "ported in 4_seed_engine/ships.py",
        },
        # B1 research (docs/first_wave_research.md): two layers.
        "understanding": {
            "pool_layer": (
                "deterministic, address-derived: which ship types/models a "
                "station can show (predict_ship_roster / CacheShips); offline-known"
            ),
            "scheduler_layer": (
                "stateful cTkPersonalRNG in the live AI manager at +0x5c92c/"
                "+0x5c930 (advanced by FUN_1415d6050) drives arrival "
                "selection/order; per-load counters at +0x5c934/8/c"
            ),
            "b2_result": (
                "live 2-reload test (2026-06): AI manager ~99.95% identical "
                "across reloads; manager+0x5c92c and +0x68 seeds IDENTICAL; only "
                "transient float timers/positions differ -> COMPOSITION is "
                "deterministic, arrival ORDER/timing is session-jittered"
            ),
            "offline_status": (
                "composition predictor feasible IF +0x5c92c proves "
                "address-derivable (open); order is not offline (timer jitter)"
            ),
        },
    }


def assert_first_wave_supported(context: str | None = None) -> None:
    status = first_wave_status(context)
    raise NotImplementedError(
        "first-wave prediction requires live scheduler/reset state; "
        f"requested context={status['context']!r}"
    )

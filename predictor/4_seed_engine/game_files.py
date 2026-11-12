#!/usr/bin/env python3
"""Lazy access to game files, cached under data/game_files/ (gitignored *.mbin).

Looks a game path up in the local cache first and otherwise reads it from the
paks that hold scenes, materials, texture lists and palettes, then caches it.
Paths are normalised to lower case with '/' (the pak manifest form).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "1_extraction"))

CACHE = ROOT / "data" / "game_files"
GAME_DIR = Path(os.environ.get(
    "NMS_GAME_DIR", Path.home() / ".local/share/Steam/steamapps/common/No Man's Sky"))
PAKS = ("NMSARC.Precache.pak", "NMSARC.EntitySceneMBIN.pak", "NMSARC.MetadataEtc.pak")

_paks = None


def norm(game_path: str) -> str:
    return game_path.replace("\\", "/").lower().lstrip("/")


def cache_file(game_path: str) -> Path:
    return CACHE / norm(game_path).replace("/", "__")


def _open_paks():
    global _paks
    if _paks is None:
        from hgpak import HGPAK
        _paks = []
        for name in PAKS:
            pak = HGPAK(GAME_DIR / "GAMEDATA" / "PCBANKS" / name)
            _paks.append((pak, set(pak.manifest_names())))
    return _paks


def read(game_path: str) -> bytes | None:
    """File bytes, or None if no pak in PAKS has it."""
    f = cache_file(game_path)
    if f.exists():
        return f.read_bytes()
    missing = f.with_suffix(f.suffix + ".missing")
    if missing.exists():
        return None
    key = norm(game_path)
    CACHE.mkdir(parents=True, exist_ok=True)
    for pak, names in _open_paks():
        if key in names:
            data = pak.read(key)
            f.write_bytes(data)
            return data
    missing.write_bytes(b"")
    return None

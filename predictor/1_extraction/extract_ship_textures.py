#!/usr/bin/env python3
"""Extract ship colour inputs from NMSARC.Precache.pak (game build 26540391).

Writes (all gitignored *.mbin):
  data/palettes/basecolourpalettes.mbin            base palette table (palettes.py)
  data/procedural_textures/<path with / -> __>     every textures/common/spacecraft
                                                   *.texture.mbin (procedural_textures.py)
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from hgpak import HGPAK  # noqa: E402

GAME_DIR = Path(os.environ.get(
    "NMS_GAME_DIR", Path.home() / ".local/share/Steam/steamapps/common/No Man's Sky"))
PRECACHE = GAME_DIR / "GAMEDATA" / "PCBANKS" / "NMSARC.Precache.pak"
PROJECT_DIR = Path(__file__).resolve().parents[1]
PALETTE = "metadata/simulation/solarsystem/colours/basecolourpalettes.mbin"


def main():
    pak = HGPAK(PRECACHE)
    pal_dir = PROJECT_DIR / "data" / "palettes"
    tex_dir = PROJECT_DIR / "data" / "procedural_textures"
    pal_dir.mkdir(parents=True, exist_ok=True)
    tex_dir.mkdir(parents=True, exist_ok=True)
    (pal_dir / "basecolourpalettes.mbin").write_bytes(pak.read(PALETTE))
    n = 0
    for name in pak.list_files():
        if name.startswith("textures/common/spacecraft/") and name.endswith(".texture.mbin"):
            (tex_dir / name.replace("/", "__")).write_bytes(pak.read(name))
            n += 1
    print(f"palette table + {n} spacecraft texture lists extracted")


if __name__ == "__main__":
    main()

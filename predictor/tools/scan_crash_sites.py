#!/usr/bin/env python3
"""Live crashed-ship / crashed-exotic finder for NMS 5.97 (Track B, A2).

Read-only. Lists the current planet's crash-site instances and resolves each
crashed ship's class (flagging EXOTIC / ROYAL). Crashed ships are ordinary AI
ships drawn from the same generator as civilian traffic (docs/crash_site_
generation.md, A0), so a crash content seed -> ships.select_civilian_model gives
its class; exotic = ship_class 6.

DETERMINISTIC chain (Ghidra-traced 2026-06-27, no scanning):
  P          = *(0x146b44dd8)
  M          = *(P + 0x7008b0)                       region manager
  region[k]  = M + 0x2630 + k*0xD9070   (k=0..5)     the 6 planets in-system
  regen_task = *(region[k] + 0x3ab8)                 (FUN_141540250)
  cGcPlanet  = *(regen_task + 0x818)                 (FUN_141547f90)
  array hdr  = cGcPlanet + 0x32b8   (cTkDynamicArray {ptr@+0x32b8, u32 size@+0x32c0})
  entry stride 0xe0; building scene path is a POINTER in the entry (deref to read).

CAVEAT (verified live): +0x32b8 is the per-planet BIOME BUILDING-DEFINITION list,
not placed crash instances. It tells you which crash/distress TYPES the biome can
spawn (DISTRESSSIGNAL/NPCDISTRESS = crashed-ship sites; CRASHEDFREIGHTER) plus a
per-planet base seed at entry+0x68 (shared across entries). It does NOT give placed
crash world positions or per-crash unique ship seeds - those (for nav points and a
true exotic ID) live elsewhere (the 63-cell placement output / lazily on approach).
resolve_models() is therefore best-effort and UNVERIFIED. Needs game ON A PLANET.

Usage:
  python tools/scan_crash_sites.py [--pid N] [--ua 0xADDR] [--max-planets K]
  --ua: packed UniverseAddress for class resolution weights; if omitted the tool
        dumps content seeds without class labels.
"""
import argparse
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "4_seed_engine"))
from dump_runtime_globals import ProcessMemory, find_nms_pid, find_image_base  # noqa: E402

PREFERRED_BASE = 0x140000000
DAT_146B44DD8 = 0x146B44DD8
OFF_MANAGER = 0x7008B0       # M = *(P + 0x7008b0)              (region manager)
OFF_PLANET_ARRAY = 0x2630    # M + 0x2630 = planet/region array (FUN_141502740)
REGION_STRIDE = 0xD9070      # per-planet region stride (loop +0xd9070, < 6)
REGION_COUNT = 6             # 6 planets/region slots per system
OFF_REGEN_TASK = 0x3AB8      # regen_task = *(region + 0x3ab8)  (FUN_141540250)
OFF_PLANET = 0x818           # cGcPlanet  = *(regen_task + 0x818) (FUN_141547f90)
CRASH_ARRAY_OFF = 0x32B8     # cGcPlanet + 0x32b8 (cTkDynamicArray, FUN_1414db6d0)
ENTRY_STRIDE = 0xE0
CONTENT_SEED_OFF = 0x68      # cGcBuildingSpawnData + 0x68
HEAP_LO, HEAP_HI = 0x10000, 0x7FFFFFFFFFFF
MAX_ENTRIES = 100000


def _u64(mem, a):
    return struct.unpack("<Q", mem.read(a, 8))[0]


def _u32(mem, a):
    return struct.unpack("<I", mem.read(a, 4))[0]


def _heap(p):
    return HEAP_LO < p < HEAP_HI


def _rebase(image_base, va):
    return image_base + (va - PREFERRED_BASE)


def resolve_manager(mem, image_base):
    """P=*(DAT) ; M=*(P+0x7008b0). Returns (P, M) or (P, None)."""
    dat = _rebase(image_base, DAT_146B44DD8)
    try:
        P = _u64(mem, dat)
        M = _u64(mem, P + OFF_MANAGER) if _heap(P) else None
        return P, (M if M and _heap(M) else None)
    except Exception:
        return None, None


def resolve_planets(mem, M):
    """Walk the 6-planet region array: region[k]=M+0x2630+k*0xd9070,
    regen=*(region+0x3ab8), cGcPlanet=*(regen+0x818). Returns list of dicts."""
    out = []
    for k in range(REGION_COUNT):
        region = M + OFF_PLANET_ARRAY + k * REGION_STRIDE
        rec = {"k": k, "region": region, "regen": None, "planet": None}
        try:
            regen = _u64(mem, region + OFF_REGEN_TASK)
            rec["regen"] = regen
            if _heap(regen):
                planet = _u64(mem, regen + OFF_PLANET)
                rec["planet"] = planet if _heap(planet) else None
        except Exception:
            pass
        out.append(rec)
    return out


def read_crash_array(mem, planet):
    """Read cGcPlanet+0x32b8 cTkDynamicArray. Probe header layout (ptr/count).
    Returns (ptr, count, layout_str, raw_entries_bytes) or None."""
    for ptr_off, cnt_off, layout in (
        (CRASH_ARRAY_OFF, CRASH_ARRAY_OFF + 8, "ptr@0x32b8,size@0x32c0"),
        (CRASH_ARRAY_OFF + 8, CRASH_ARRAY_OFF, "size@0x32b8,ptr@0x32c0"),
    ):
        try:
            ptr = _u64(mem, planet + ptr_off)
            cnt = _u32(mem, planet + cnt_off)
        except Exception:
            continue
        if _heap(ptr) and 0 < cnt <= MAX_ENTRIES:
            n = min(cnt, 256)
            try:
                blk = mem.read(ptr, n * ENTRY_STRIDE)
            except Exception:
                continue
            if len(blk) >= n * ENTRY_STRIDE:
                return ptr, cnt, layout, blk
    return None


import re as _re
_ASCII = _re.compile(rb"[ -~]{4,}")
_CRASH_KW = _re.compile(r"CRASH|DISTRESS|WRECK|FREIGHTER|NPCDISTRES", _re.I)


def entry_scene_path(mem, ent):
    """Return the building scene path for an entry by dereferencing its pointer
    fields (paths are stored relocated, as pointers to strings)."""
    best = ""
    for o in range(0, ENTRY_STRIDE, 8):
        p = struct.unpack_from("<Q", ent, o)[0]
        if not _heap(p):
            continue
        try:
            s = mem.read(p, 96)
        except Exception:
            continue
        m = _ASCII.match(s)
        if m:
            t = m.group().decode("latin1")
            if ("MODELS/" in t or "BUILDINGS/" in t) and len(t) > len(best):
                best = t
    return best


def _seed_plausible(v):
    """A real cGc content/identity seed is a full-entropy 64-bit value: both
    halves nonzero, high bits set, not a pointer, and NOT ASCII text (which is how
    the first false positive - a string/metadata struct - slipped through)."""
    if v == 0 or v < (1 << 32) or (v >> 48) == 0:
        return False
    if _heap(v):
        return False
    lo, hi = v & 0xFFFFFFFF, (v >> 32) & 0xFFFFFFFF
    if lo == 0 or hi == 0:
        return False
    b = v.to_bytes(8, "little")
    if sum(1 for c in b if 0x20 <= c <= 0x7E) >= 6:   # looks like ASCII text
        return False
    if _floatish(lo) or _floatish(hi):               # float/matrix data, not a seed
        return False
    return True


def _floatish(w):
    """True if the 32-bit word looks like a 'normal' float (transform/matrix data
    such as 0x3f800000=1.0) - used to reject float arrays masquerading as seeds."""
    f = struct.unpack("<f", struct.pack("<I", w))[0]
    a = abs(f)
    return f == f and (a == 0.0 or 1e-4 < a < 1e6)   # finite, human-scale magnitude



def resolve_models(seeds, ua):
    """Best-effort: content seed -> ship MODEL via the ambient selector
    (FUN_1415d9c40 / ships.select_civilian_model: seed -> weighted class -> model).
    Exotic == model id 'ROYAL' (ship_class 6). UNVERIFIED for crashes until
    checked against an observed crash site (docs A2). Returns list of dicts."""
    import predictor
    import ships
    from game_globals import load_ship_models
    weights, _ = predictor._weights_for_config({"universe_address": ua})
    models = load_ship_models()["models"]
    model_classes = [int(m["ship_class"]) for m in models]
    out = []
    for s in seeds:
        try:
            sel = ships.select_civilian_model(s, weights, model_classes)
            idx = sel.get("model_index")
            mid = models[idx]["id"] if idx is not None and idx < len(models) else None
            out.append({"class_id": sel.get("class_id"), "model": mid,
                        "exotic": (mid == "ROYAL" or sel.get("class_id") == 6)})
        except Exception as e:
            out.append({"class_id": None, "model": None, "exotic": False,
                        "err": str(e)})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pid", type=int, default=None)
    ap.add_argument("--ua", help="packed UniverseAddress hex for class resolution")
    ap.add_argument("--raw", action="store_true",
                    help="hex-dump the first crash entry (to locate position fields)")
    args = ap.parse_args()

    pid = args.pid or find_nms_pid()
    if not pid:
        sys.exit("NMS process not found (is the game running?)")
    image_base, _ = find_image_base(pid)
    mem = ProcessMemory(pid)
    try:
        P, M = resolve_manager(mem, image_base)
        print(f"image_base={hex(image_base)}  P={_h(P)}  M={_h(M)}")
        if not M:
            sys.exit("region manager M not resolved (game in-game/loaded?)")
        planets = resolve_planets(mem, M)
        loaded = [p for p in planets if p["planet"]]
        print(f"planet regions: {sum(1 for p in planets if p['regen'])}/6 with "
              f"regen_task, {len(loaded)}/6 with a cGcPlanet")
        if not loaded:
            print("\nNo cGcPlanet resolved in the 6 region slots. If you are on a "
                  "planet and this is empty, param_1 of FUN_141502740 may not be M "
                  "(or stride differs) - share this output. regen_task values:")
            for p in planets:
                print(f"   k={p['k']} region={hex(p['region'])} regen={_h(p['regen'])}")
            return
        total_crash = 0
        for p in loaded:
            arr = read_crash_array(mem, p["planet"])
            label = f"planet k={p['k']} cGcPlanet={hex(p['planet'])}"
            if not arr:
                print(f"\n{label}: +0x32b8 array empty/invalid")
                continue
            ptr, cnt, layout, blk = arr
            n = min(cnt, 256)
            # classify each placed building by its scene path; keep crash/distress
            crashes = []
            for i in range(n):
                ent = blk[i * ENTRY_STRIDE:(i + 1) * ENTRY_STRIDE]
                path = entry_scene_path(mem, ent)
                if path and _CRASH_KW.search(path):
                    seed = struct.unpack_from("<Q", ent, CONTENT_SEED_OFF)[0]
                    crashes.append((i, path, seed, ent))
            print(f"\n{label}: array@{hex(ptr)} count={cnt} ({layout}); "
                  f"{len(crashes)} crash/distress site(s)")
            seeds = [c[2] for c in crashes]
            rows = resolve_models(seeds, int(args.ua, 16)) if (args.ua and seeds) else None
            for j, (i, path, seed, ent) in enumerate(crashes):
                total_crash += 1
                kind = ("CRASHED-SHIP/DISTRESS" if _re.search(r"DISTRESS", path, _re.I)
                        else "CRASHED-FREIGHTER" if "FREIGHTER" in path.upper()
                        else "CRASH")
                tag = ""
                if rows and rows[j].get("model"):
                    r = rows[j]
                    tag = (f"  ship~{r['model']}(class {r['class_id']})"
                           + ("  <<< EXOTIC?" if r["exotic"] else ""))
                short = path.split("BUILDINGS/", 1)[-1][:40]
                print(f"   [{i}] {kind}  seed=0x{seed:016x}{tag}")
                print(f"         {short}")
                if args.raw:
                    print("         floats:", " ".join(
                        f"{struct.unpack_from('<f', ent, o)[0]:+.1f}"
                        for o in range(0, 0x40, 4)))
        print(f"\n=> {total_crash} crash/distress site(s) across loaded planets."
              + (" Ship resolution shown is UNVERIFIED (best-effort crash "
                 "seed->model); positions/nav points still TODO." if args.ua else
                 " Pass --ua 0x<addr> for best-effort ship-class resolution."))
    finally:
        mem.close()


def _h(v):
    return hex(v) if v else "None"


if __name__ == "__main__":
    main()

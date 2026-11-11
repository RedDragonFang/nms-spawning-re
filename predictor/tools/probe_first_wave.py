#!/usr/bin/env python3
"""B2 probe: capture the AI-manager spawn-RNG fingerprint for the first-wave
determinism test (docs/first_wave_research.md). Read-only.

Re-resolves the chain each run (addresses may move on reload):
  30-record AI ship model table (signature scan)
  -> {ptr,count=30} array = manager-data+0x60  => manager-data
  -> the single pointer to manager-data          => AI manager
  -> spawn RNG cTkPersonalRNG at manager+0x5c92c/+0x5c930, counters +0x5c934/8/c

Run before and after each station reload (same context) and compare the printed
fingerprint. Same +0x5c92c after reload => deterministic first-wave seed.
"""
import json
import os
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dump_runtime_globals import find_nms_pid  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RNG_OFF = 0x5C92C  # s0; s1 at +0x5c930; counters +0x5c934/8/c


def regions(pid):
    out = []
    for line in Path(f"/proc/{pid}/maps").read_text().splitlines():
        p = line.split()
        if p[1][:2] != "rw":
            continue
        name = p[-1] if len(p) > 5 else ""
        if "/dev/" in name:
            continue
        a, b = p[0].split("-")
        out.append((int(a, 16), int(b, 16)))
    return out


def main():
    pid = find_nms_pid()
    if not pid:
        sys.exit("NMS not running")
    ids = {m["id"].encode() for m in json.loads(
        (ROOT / "data/game_globals/nms_5_97_ship_models.json").read_text())["models"]}
    fd = os.open(f"/proc/{pid}/mem", os.O_RDONLY)

    def rd(a, n):
        try:
            return os.pread(fd, n, a)
        except OSError:
            return b""

    def idstr(b):
        z = b.find(b"\0")
        s = b[:z if z >= 0 else 0]
        return s if (5 <= len(s) <= 31 and all(
            65 <= c <= 90 or 48 <= c <= 57 or c == 95 for c in s)) else None

    # 1) find the 30-record model table
    table = None
    CH, OV = 64 * 1024 * 1024, 0x1000
    for a, b in regions(pid):
        if table:
            break
        sz = b - a
        off = 0
        while off < sz:
            buf = rd(a + off, min(CH, sz - off))
            if not buf:
                break
            for needle in ids:
                i = buf.find(needle + b"\0")
                if i < 0:
                    continue
                lo = i
                while lo - 0x40 >= 0 and idstr(buf[lo - 0x40:lo - 0x40 + 32]) in ids:
                    lo -= 0x40
                hi = i
                while hi + 0x40 + 32 <= len(buf) and idstr(buf[hi + 0x40:hi + 0x40 + 32]) in ids:
                    hi += 0x40
                if (hi - lo) // 0x40 + 1 >= 28:
                    table = a + off + lo
                    break
            if table or off + min(CH, sz - off) >= sz:
                break
            off += CH - OV
    if not table:
        sys.exit("model table not found (in a loaded system?)")

    # 2) {ptr=table,count=30} array -> manager-data = site-0x60
    arr_site = None
    tb = struct.pack("<Q", table)
    for a, b in regions(pid):
        buf = rd(a, b - a)
        i = buf.find(tb)
        while i >= 0:
            if struct.unpack_from("<I", buf, i + 8)[0] == 30:
                arr_site = a + i
                break
            i = buf.find(tb, i + 1)
        if arr_site:
            break
    mgrdata = arr_site - 0x60

    # 3) single pointer to manager-data -> AI manager region
    site = None
    mb = struct.pack("<Q", mgrdata)
    for a, b in regions(pid):
        buf = rd(a, b - a)
        i = buf.find(mb)
        if i >= 0:
            site = a + i
            break

    # The model-data pointer is at manager+0x58 (FUN_1415d99a0 reads *(param_1+0x58)),
    # so manager base = site - 0x58. Pinned, not guessed.
    MGRDATA_FIELD = 0x58
    base = site - MGRDATA_FIELD if site else None
    print(f"pid={pid} model_table=0x{table:x} manager_data=0x{mgrdata:x} "
          f"mgrdata_ptr_site={('0x%x' % site) if site else None} "
          f"manager=0x{base:x}" if base else "manager=?")
    if base:
        s0 = struct.unpack("<I", rd(base + RNG_OFF, 4))[0]
        s1 = struct.unpack("<I", rd(base + RNG_OFF + 4, 4))[0]
        rng = (s1 << 32) | s0
        c934 = struct.unpack("<i", rd(base + RNG_OFF + 8, 4))[0]
        c938 = struct.unpack("<i", rd(base + RNG_OFF + 0xc, 4))[0]
        seed68 = struct.unpack("<Q", rd(base + 0x68, 8))[0]
        print(f"  SPAWN_RNG  manager+0x5c92c = 0x{rng:016x}")
        print(f"  counters   +0x5c934={c934}  +0x5c938={c938}")
        print(f"  seed       manager+0x68    = 0x{seed68:016x}")
    os.close(fd)


if __name__ == "__main__":
    main()

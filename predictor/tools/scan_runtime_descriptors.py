#!/usr/bin/env python3
"""Scan a live NMS process for loaded procedural descriptor selections.

Read-only. The selected-descriptor vector a ship/model writes (FUN_141045dd0) is
a contiguous run of 0x10-byte TkID<128> values; short ids are the ascii string,
null padded. We scan rw heap regions for runs of >=MIN_RUN consecutive 16-byte
slots that each hold a ship descriptor id (`_TRUNK_/_BRANCH_/_LEAF_/_ACC_/...`),
which is exactly a loaded ship's part selection.

Usage:  python tools/scan_runtime_descriptors.py [--pid N]
"""
import argparse
import re
import sys
from pathlib import Path

# id is one of these group prefixes followed by a suffix, in a 16-byte slot
PREFIXES = (b"_TRUNK_", b"_BRANCH_", b"_LEAF_", b"_ACC_", b"_BODY_", b"_WING",
            b"_COCKPIT", b"_NOSE", b"_ENGINE", b"_THRUST", b"_FIN_", b"_DECAL_",
            b"_HULL", b"_CONTAIN", b"_SUBWING")
ID_RE = re.compile(rb"^_[A-Z0-9][A-Z0-9_]*\x00*$")
SLOT = 0x10
MIN_RUN = 3
SHIP_MARKERS = (b"_TRUNK_", b"_BRANCH_", b"_LEAF_", b"_ACC_", b"_COCKPIT",
                b"_NOSE", b"_WING", b"_ENGINE", b"_THRUST", b"_FIN", b"_HULL",
                b"_SUBWING", b"_CONTAIN")


def is_id_slot(buf):
    """True if a 16-byte slot holds a descriptor-id string (any part family)."""
    if not buf or buf[:1] != b"_":
        return False
    s = buf.split(b"\0", 1)[0]
    if len(s) < 3 or not s.isascii():
        return False
    return ID_RE.match(buf) is not None


def is_null_slot(buf):
    return buf == b"\0" * SLOT


def slot_str(buf):
    return buf.split(b"\0", 1)[0].decode("latin1", "replace")


def find_seed_before(mem, sel_addr, span=0x1000):
    """Scan backward from a selection for the owning component's cTkSeed.

    The cGcSpaceshipComponent holds cTkSeed.value @ +0x2b0, valid @ +0x2b8, and
    its cTkModelResource (which carries the selection) @ +0x368. So the seed sits
    a few hundred bytes before the selection. Return (addr, value) candidates
    whose valid byte is 1 and value is high-entropy (a real appearance seed).
    """
    import struct
    lo = sel_addr - span
    try:
        mem.seek(lo)
        buf = mem.read(span)
    except OSError:
        return []
    out = []
    for off in range(0, len(buf) - 16, 4):
        val = struct.unpack_from("<Q", buf, off)[0]
        valid = buf[off + 8]
        # cTkSeed: valid==1, value high-entropy (not a float/marker/pointer)
        if valid == 1 and bin(val).count("1") >= 22 and (val >> 56) and \
                not (0x140000000 <= val < 0x148000000):
            out.append((lo + off, val))
    return out


def rw_regions(pid):
    for line in Path(f"/proc/{pid}/maps").read_text().splitlines():
        parts = line.split()
        if len(parts) < 2 or "rw" not in parts[1]:
            continue
        a, b = parts[0].split("-")
        lo, hi = int(a, 16), int(b, 16)
        if hi - lo <= 0 or hi - lo > 0x40000000:
            continue
        yield lo, hi


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pid", type=int)
    ap.add_argument("--min-run", type=int, default=MIN_RUN)
    ap.add_argument("--pair-seeds", action="store_true",
                    help="for each selection, scan back for the owning component's cTkSeed (+0x2b0)")
    args = ap.parse_args()
    pid = args.pid
    if pid is None:
        import subprocess
        out = subprocess.run(["pgrep", "-f", "NMS.exe"], capture_output=True, text=True)
        cands = [int(x) for x in out.stdout.split()]
        pid = max(cands, key=lambda p: int(
            next((l.split()[1] for l in Path(f"/proc/{p}/status").read_text().splitlines()
                  if l.startswith("VmRSS")), "0"))) if cands else None
    if not pid:
        raise SystemExit("NMS.exe not running")
    print(f"scanning pid {pid} ...")
    runs = []
    with open(f"/proc/{pid}/mem", "rb", buffering=0) as mem:
        for lo, hi in rw_regions(pid):
            try:
                mem.seek(lo)
                data = mem.read(hi - lo)
            except (OSError, ValueError, OverflowError):
                continue
            # find candidate runs anchored on ship markers
            for marker in SHIP_MARKERS:
                start = 0
                while True:
                    i = data.find(marker, start)
                    if i < 0:
                        break
                    start = i + 1
                    base = i - (i % SLOT)            # align to slot
                    if not is_id_slot(data[base:base + SLOT]):
                        continue
                    # walk backward to the run start (id or null slots)
                    while base - SLOT >= 0 and (
                            is_id_slot(data[base - SLOT:base])
                            or is_null_slot(data[base - SLOT:base])):
                        base -= SLOT
                    ids, j = [], base
                    while j + SLOT <= len(data):
                        slot = data[j:j + SLOT]
                        if is_id_slot(slot):
                            ids.append(slot_str(slot))
                        elif is_null_slot(slot):
                            ids.append("_NULL_")
                        else:
                            break
                        j += SLOT
                    real = [x for x in ids if x != "_NULL_"]
                    if len(real) >= args.min_run and any(
                            any(m.decode() in x for m in SHIP_MARKERS) for x in real):
                        runs.append((lo + base, ids))
    # dedup identical selections
    seen, uniq = set(), []
    for addr, ids in runs:
        key = tuple(ids)
        if key not in seen:
            seen.add(key)
            uniq.append((addr, ids))
    print(f"found {len(uniq)} distinct descriptor-selection run(s):")
    with open(f"/proc/{pid}/mem", "rb", buffering=0) as mem:
        for addr, ids in uniq:
            print(f"\n  @ {addr:#x}  ({len(ids)} ids)")
            print("   ", ids)
            if args.pair_seeds:
                for saddr, sval in find_seed_before(mem, addr):
                    print(f"      candidate cTkSeed @ {saddr:#x} = {sval:#018x}")


if __name__ == "__main__":
    main()

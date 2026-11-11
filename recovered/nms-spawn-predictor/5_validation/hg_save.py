#!/usr/bin/env python3
"""
No Man's Sky .hg save decoder.

Format (community-confirmed, Chase-san reference): a sequence of LZ4 blocks, each
  [u32 magic 0xFEEDA1E5][u32 compressed_size][u32 uncompressed_size][u32 reserved]
followed by `compressed_size` bytes of LZ4 *block* data. Concatenated decompressed
blocks form UTF-8 JSON with obfuscated keys. Run with python from the lz4 venv:
  tools/pyghidra-venv/bin/python 5_validation/hg_save.py <save.hg> [out.json]
"""
import json
import struct
import sys

import lz4.block

MAGIC = 0xFEEDA1E5


def decompress(path):
    data = open(path, "rb").read()
    out = bytearray()
    off = 0
    n = len(data)
    while off < n:
        magic, csize, usize, _ = struct.unpack_from("<IIII", data, off)
        if magic != MAGIC:
            raise ValueError("bad block magic 0x%08X at offset %d" % (magic, off))
        off += 16
        out += lz4.block.decompress(data[off:off + csize], uncompressed_size=usize)
        off += csize
    # saves are null-terminated; strip trailing NULs/whitespace
    return out.rstrip(b"\x00").decode("utf-8", errors="replace")


def load_json(path):
    return json.loads(decompress(path))


if __name__ == "__main__":
    src = sys.argv[1]
    text = decompress(src)
    if len(sys.argv) > 2:
        open(sys.argv[2], "w").write(text)
        print("wrote %d chars of JSON to %s" % (len(text), sys.argv[2]))
    else:
        print(text[:2000])
    # quick validity check
    obj = json.loads(text)
    print("\n[ok] parsed JSON: %d top-level keys" % len(obj), file=sys.stderr)

#!/usr/bin/env python3
"""Deobfuscate a decoded NMS save JSON using the libNOM/MBINCompiler key map."""
import json
import os
import sys

_MAP_PATH = os.path.join(os.path.dirname(__file__), "..", "tools", "nms_save",
                         "mapping_mbincompiler.json")


def load_map():
    raw = json.load(open(_MAP_PATH))
    return {e["Key"]: e["Value"] for e in raw["Mapping"]}


def deobf(obj, m):
    if isinstance(obj, dict):
        return {m.get(k, k): deobf(v, m) for k, v in obj.items()}
    if isinstance(obj, list):
        return [deobf(v, m) for v in obj]
    return obj


if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    data = json.load(open(src))
    out = deobf(data, load_map())
    json.dump(out, open(dst, "w"), indent=1)
    print("wrote", dst)
    print("top-level keys:", list(out.keys()))

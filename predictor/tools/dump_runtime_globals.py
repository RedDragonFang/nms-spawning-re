#!/usr/bin/env python3
"""Read NMS 5.97 GcSolarGenerationGlobals from a running process.

This is a read-only Linux/Proton helper. It never writes to NMS memory.
"""
import argparse
import json
import os
from pathlib import Path
import struct
import time


PREFERRED_IMAGE_BASE = 0x140000000
SOLAR_GLOBALS_VA = 0x144F21E70
SOLAR_GLOBALS_RVA = SOLAR_GLOBALS_VA - PREFERRED_IMAGE_BASE
ROOT_SIZE = 0x293

FIELDS = {
    "solar_system_size": (0x0C0, "3f"),
    "abandoned_system_probability": (0x170, "5f"),
    "empty_system_probability": (0x184, "5f"),
    "extreme_planet_chance": (0x198, "5f"),
    "pirate_system_probability": (0x1AC, "5f"),
    "per_planet_angle_degrees": (0x1C0, "2f"),
    "per_planet_elevation_degrees": (0x1C8, "2f"),
    "civilian_trader_spaceships_cache_count": (0x204, "i"),
    "locator_chance_capital_ships": (0x230, "i"),
    "locator_chance_pirates": (0x234, "i"),
    "locator_max_count": (0x238, "i"),
    "locator_max_distance_from_planet": (0x23C, "f"),
    "locator_min_count": (0x240, "i"),
    "percent_chance_extra_prime": (0x244, "i"),
    "pirate_class_override_probability": (0x248, "f"),
    "pirate_class_override_probability_pirate_system": (0x24C, "f"),
    "planet_invalid_asteroid_zone": (0x250, "f"),
    "solar_system_maximum_radius": (0x27C, "f"),
    "solar_system_maximum_radius_massive": (0x280, "f"),
    "massive_solar_systems": (0x290, "?"),
}


def find_nms_pid():
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            maps = (entry / "maps").read_text()
        except (FileNotFoundError, PermissionError, ProcessLookupError):
            continue
        if "/No Man's Sky/Binaries/NMS.exe" in maps:
            return int(entry.name)
    return None


def find_image_base(pid):
    maps = Path(f"/proc/{pid}/maps").read_text().splitlines()
    candidates = []
    for line in maps:
        if "NMS.exe" not in line:
            continue
        parts = line.split()
        start = int(parts[0].split("-")[0], 16)
        file_offset = int(parts[2], 16)
        candidates.append((start - file_offset, line))
    if not candidates:
        raise RuntimeError("NMS.exe mapping not found")
    return min(candidates)[0], [line for _, line in candidates]


class ProcessMemory:
    def __init__(self, pid):
        self.fd = os.open(f"/proc/{pid}/mem", os.O_RDONLY)

    def close(self):
        os.close(self.fd)

    def read(self, address, size):
        data = os.pread(self.fd, size, address)
        if len(data) != size:
            raise RuntimeError(
                f"short process read at 0x{address:X}: {len(data)}/{size}"
            )
        return data


def unpack_field(root, offset, format_string):
    values = struct.unpack_from("<" + format_string, root, offset)
    return values[0] if len(values) == 1 else list(values)


def dump(pid):
    image_base, mappings = find_image_base(pid)
    root_address = image_base + SOLAR_GLOBALS_RVA
    memory = ProcessMemory(pid)
    try:
        root = memory.read(root_address, ROOT_SIZE)
        values = {
            name: unpack_field(root, offset, format_string)
            for name, (offset, format_string) in FIELDS.items()
        }

        weighting_pointer = struct.unpack_from("<Q", root, 0x160)[0]
        weighting_count = struct.unpack_from("<I", root, 0x168)[0]
        if weighting_count > 64:
            raise RuntimeError(
                f"implausible SpaceshipWeightings count: {weighting_count}"
            )
        weighting_bytes = memory.read(
            weighting_pointer, weighting_count * 0x30
        ) if weighting_count else b""
        weightings = [
            list(struct.unpack_from("<12f", weighting_bytes, index * 0x30))
            for index in range(weighting_count)
        ]

        spawn_pointer = struct.unpack_from("<Q", root, 0x150)[0]
        spawn_count = struct.unpack_from("<I", root, 0x158)[0]
        spawn_bytes = memory.read(
            spawn_pointer, spawn_count * 4
        ) if spawn_count else b""
        spawn_multipliers = list(
            struct.unpack("<" + "f" * spawn_count, spawn_bytes)
        ) if spawn_count else []
    finally:
        memory.close()

    return {
        "schema_version": 1,
        "nms_build": "5.97",
        "captured_unix_time": time.time(),
        "pid": pid,
        "image_base_hex": f"0x{image_base:X}",
        "solar_globals_address_hex": f"0x{root_address:X}",
        "mappings": mappings,
        "values": values,
        "spaceship_spawn_frequency_multipliers": spawn_multipliers,
        "spaceship_weightings": weightings,
        "runtime_layout": {
            "spaceship_weightings_pointer_hex": f"0x{weighting_pointer:X}",
            "spaceship_weightings_count": weighting_count,
            "spawn_frequency_pointer_hex": f"0x{spawn_pointer:X}",
            "spawn_frequency_count": spawn_count,
        },
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pid", type=int)
    parser.add_argument("--output")
    args = parser.parse_args()
    pid = args.pid or find_nms_pid()
    if pid is None:
        raise SystemExit("NMS.exe is not running")
    result = dump(pid)
    text = json.dumps(result, indent=2, sort_keys=True)
    if args.output:
        Path(args.output).write_text(text + "\n")
        print(args.output)
    else:
        print(text)


if __name__ == "__main__":
    main()

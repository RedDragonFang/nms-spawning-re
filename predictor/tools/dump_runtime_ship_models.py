#!/usr/bin/env python3
"""Read the NMS 5.97 AI spaceship model table from a running process.

This Proton/Linux helper is read-only. It follows the live application,
AI-spaceship-manager, and manager-data pointers, then serializes the model
records and the six ship-type model-ID lists used by FUN_1415d99a0.
"""
import argparse
import json
from pathlib import Path
import struct
import sys


sys.path.insert(0, str(Path(__file__).resolve().parent))
from dump_runtime_globals import (  # noqa: E402
    PREFERRED_IMAGE_BASE, ProcessMemory, find_image_base, find_nms_pid,
)


APPLICATION_POINTER_VA = 0x146B44DD8
APPLICATION_POINTER_RVA = APPLICATION_POINTER_VA - PREFERRED_IMAGE_BASE
AI_SPACESHIP_MANAGER_OFFSET = 0x6A30E0
MANAGER_DATA_POINTER_OFFSET = 0x58
SHIP_TYPE_LIST_COUNT = 6
MODEL_VECTOR_OFFSET = 0x60
MODEL_RECORD_SIZE = 0x40
MODEL_ID_SIZE = 0x20


def _read_u32(memory, address):
    return struct.unpack("<I", memory.read(address, 4))[0]


def _read_u64(memory, address):
    return struct.unpack("<Q", memory.read(address, 8))[0]


def _read_c_string(memory, address, maximum=1024):
    if address == 0:
        return ""
    chunks = []
    for offset in range(0, maximum, 64):
        chunk = memory.read(address + offset, min(64, maximum - offset))
        terminator = chunk.find(b"\0")
        if terminator >= 0:
            chunks.append(chunk[:terminator])
            break
        chunks.append(chunk)
    return b"".join(chunks).decode("utf-8", errors="replace")


def _fixed_string(data):
    return data.split(b"\0", 1)[0].decode("utf-8", errors="replace")


def _read_vector(memory, address, stride, maximum_count):
    pointer = _read_u64(memory, address)
    count = _read_u32(memory, address + 8)
    if count > maximum_count:
        raise RuntimeError(
            "implausible vector count %d at 0x%X" % (count, address)
        )
    payload = memory.read(pointer, count * stride) if count else b""
    return pointer, count, payload


def dump(pid):
    image_base, _ = find_image_base(pid)
    memory = ProcessMemory(pid)
    try:
        application = _read_u64(
            memory, image_base + APPLICATION_POINTER_RVA
        )
        if application == 0:
            raise RuntimeError("NMS application pointer is null")
        manager = application + AI_SPACESHIP_MANAGER_OFFSET
        manager_data = _read_u64(
            memory, manager + MANAGER_DATA_POINTER_OFFSET
        )
        if manager_data == 0:
            raise RuntimeError("AI spaceship manager data is not loaded")

        type_lists = []
        for ship_type in range(SHIP_TYPE_LIST_COUNT):
            _, count, payload = _read_vector(
                memory,
                manager_data + ship_type * 0x10,
                MODEL_ID_SIZE,
                4096,
            )
            type_lists.append({
                "ship_type": ship_type,
                "model_ids": [
                    _fixed_string(
                        payload[index * MODEL_ID_SIZE:
                                (index + 1) * MODEL_ID_SIZE]
                    )
                    for index in range(count)
                ],
            })

        _, model_count, payload = _read_vector(
            memory,
            manager_data + MODEL_VECTOR_OFFSET,
            MODEL_RECORD_SIZE,
            4096,
        )
        models = []
        for index in range(model_count):
            record = payload[
                index * MODEL_RECORD_SIZE:(index + 1) * MODEL_RECORD_SIZE
            ]
            path_pointer = struct.unpack_from("<Q", record, 0x20)[0]
            models.append({
                "index": index,
                "id": _fixed_string(record[:MODEL_ID_SIZE]),
                "resource": _read_c_string(memory, path_pointer),
                "role": struct.unpack_from("<i", record, 0x30)[0],
                "ship_class": struct.unpack_from("<i", record, 0x34)[0],
                "frigate_class": struct.unpack_from("<i", record, 0x38)[0],
            })
    finally:
        memory.close()

    return {
        "schema_version": 1,
        "game_version": "5.97",
        "source": {
            "kind": "read-only runtime memory extraction",
            "executable": "Binaries/NMS.exe",
            "resolver": "FUN_1415d99a0",
            "manager_offset_hex": "0x%X" % AI_SPACESHIP_MANAGER_OFFSET,
        },
        "ship_type_lists": type_lists,
        "models": models,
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
        Path(args.output).write_text(text + "\n", encoding="utf-8")
        print(args.output)
    else:
        print(text)


if __name__ == "__main__":
    main()

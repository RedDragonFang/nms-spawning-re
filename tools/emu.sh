#!/bin/bash
# Run tools/emu_nms.py in a memory-capped systemd scope (6 GB, no swap).
#   tools/emu.sh EXE SNAPDIR COMMAND [ARGS...]
# SNAPDIR needs index.json and a decompressed rw.raw (zstd -d rw.bin.zst -o rw.raw).
P="$(cd "$(dirname "$0")/.." && pwd)"
exec systemd-run --user --wait --collect --pipe -q -p MemoryMax=6G -p MemorySwapMax=0 -E P="$P" -- \
  bash -c 'cd "$P" && uv run -q --no-project --with unicorn --with numpy python -I tools/emu_nms.py "$@"' _ "$@"

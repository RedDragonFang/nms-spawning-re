#!/bin/bash
set -e
export JAVA_HOME=/home/linuxbrew/.linuxbrew/opt/openjdk@21
export PATH="$JAVA_HOME/bin:$PATH"
export _JAVA_OPTIONS="-Xmx4G"
ROOT=~/Documents/nms-spawn-predictor
export GHIDRA_INSTALL_DIR="$ROOT/tools/ghidra"
exec "$ROOT/tools/pyghidra-venv/bin/python" \
  "$ROOT/3_exe_analysis/decompile_addresses.py" "$@"

#!/usr/bin/env bash
# Builds the cast and packs it: bash tools/cast.sh
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p build/log
"/c/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup --python-exit-code 1 \
  --python tools/blender/models.py > build/log/cast.txt 2>&1 || { grep -v "^$" build/log/cast.txt | tail -20; exit 1; }
grep "\[cast\]" build/log/cast.txt
cp public/assets/models/cast.glb build/cast_raw.glb
node tools/pack.mjs public/assets/models/cast.glb

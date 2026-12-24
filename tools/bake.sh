#!/usr/bin/env bash
# Rebuilds the rooms whose sources changed: tools/bake.sh [--samples=N] [--texels=N] [room ...].
# One graphics card, so two Blenders at a time is the most that helps.
set -euo pipefail
cd "$(dirname "$0")/.."
blender="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"
rooms=() options=()
for a in "$@"; do [[ $a == --* ]] && options+=("$a") || rooms+=("$a"); done
[[ ${#rooms[@]} -gt 0 ]] || rooms=(dentist sleeper classroom stage kerb bathroom kitchen)
mkdir -p build/log build/bake
build() {
  local room=$1 stamp
  stamp=$(.venv/Scripts/python tools/stamp.py "$@")
  if [[ -f public/assets/rooms/$room.glb && $stamp == "$(cat "build/bake/$room.stamp" 2>/dev/null)" ]]; then
    echo "$room: unchanged"; return
  fi
  if ! "$blender" -b --factory-startup --python-exit-code 1 --python tools/blender/rooms.py -- "$@" >"build/log/$room.txt" 2>&1; then
    echo "FAILED $room"; grep -v "^Fra\|^$" "build/log/$room.txt" | tail -12; return 1
  fi
  grep "^\[room\]" "build/log/$room.txt"
  .venv/Scripts/python tools/encode.py "$room"
  node tools/pack.mjs "public/assets/rooms/$room.glb"
  echo "$stamp" >"build/bake/$room.stamp"
}
export -f build; export blender
printf '%s\n' "${rooms[@]}" | xargs -P 2 -I{} bash -c 'build "$@"' _ {} "${options[@]}"

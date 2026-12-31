#!/bin/sh
# Builds dist/harfbuzz.wasm from HarfBuzz's own source, as it is.   harfbuzz/build.sh ~/harfbuzz   (needs Emscripten)
set -e
version=15.2.0
here=$(cd "$(dirname "$0")" && pwd)
source=$(mktemp -d)
trap 'rm -r "$source"' EXIT
git -C "${1:-$HOME/harfbuzz}" archive "$version" src COPYING | tar -x -C "$source"
cp "$source/COPYING" "$here/COPYING"
em++ -std=c++17 -O2 -flto -fno-exceptions -fno-rtti -fno-threadsafe-statics -DHB_TINY -DHB_CONFIG_OVERRIDE_H='"config-override.h"' \
    -DHAVE_CONFIG_OVERRIDE_H -I"$here" -I"$source/src" "$here/shaper.cc" "$source/src/harfbuzz.cc" \
    --no-entry -sSTANDALONE_WASM -sALLOW_MEMORY_GROWTH -sFILESYSTEM=0 -o "$here/../dist/harfbuzz.wasm"
ls -l "$here/../dist/harfbuzz.wasm"

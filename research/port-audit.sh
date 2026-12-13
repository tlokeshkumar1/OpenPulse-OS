#!/bin/sh
# Host dependency audit only. Do not link startup code or run target objects.
set -eu
cd "$(dirname "$0")/../firmware"
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
for src in core/runtime.c services/virtual.c storage/prefs.c apps/apps.c graphics/paint.c watchfaces/faces.c ui/screens.c
do
    cc -std=c11 -Os -ffreestanding -fno-builtin -fstack-usage -Iinclude -c "$src" -o "$out/${src##*/}.o"
done
cc -r -nostdlib "$out"/*.o -o "$out/runtime.rel"
cc -dumpmachine
cc -dumpfullversion
size "$out/runtime.rel"
nm -u "$out/runtime.rel"
sort -k2,2nr "$out"/*.su | head -5

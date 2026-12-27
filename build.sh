#!/bin/bash
# Build core.c into the folder given; needs the wlroots 0.20 headers.
set -eu
here=$(cd "$(dirname "$0")" && pwd); out=$1; mkdir -p "$out"
inc=(); lib=()
[ -n "${SOUL_ROOT:-}" ] && inc=(-I"$SOUL_ROOT/usr/include/wlroots-0.20") lib=(-L"$SOUL_ROOT/usr/lib/x86_64-linux-gnu")
wayland-scanner server-header "$here/protocol/wlr-layer-shell-unstable-v1.xml" "$out/wlr-layer-shell-unstable-v1-protocol.h"
ccache gcc -g -O2 -Wall -Wno-unused-parameter -shared -fPIC -o "$out/libsoul.so.new" "$here/core.c" -I"$out" "${inc[@]}" \
    $(pkg-config --cflags --libs wayland-server xkbcommon pixman-1) "${lib[@]}" -lwlroots-0.20
mv "$out/libsoul.so.new" "$out/libsoul.so"     # a running Soul keeps the old one

#!/bin/bash
# Build core.c into the folder given; needs the wlroots 0.20 headers.
set -eu
here=$(cd "$(dirname "$0")" && pwd); out=$1; mkdir -p "$out"
inc=(); lib=()
[ -n "${SOUL_ROOT:-}" ] && inc=(-I"$SOUL_ROOT/usr/include/wlroots-0.20" -I"$SOUL_ROOT/usr/include") lib=(-L"$SOUL_ROOT/usr/lib/x86_64-linux-gnu")
xdg=$(pkg-config --variable=pkgdatadir wayland-protocols)/stable/xdg-shell/xdg-shell.xml
wayland-scanner client-header "$xdg" "$out/xdg-shell-client-protocol.h"
wayland-scanner private-code "$xdg" "$out/xdg-shell-protocol.c"
inhibit=$(pkg-config --variable=pkgdatadir wayland-protocols)/unstable/keyboard-shortcuts-inhibit/keyboard-shortcuts-inhibit-unstable-v1.xml
wayland-scanner client-header "$inhibit" "$out/keyboard-shortcuts-inhibit-client-protocol.h"
wayland-scanner private-code "$inhibit" "$out/keyboard-shortcuts-inhibit-protocol.c"
wayland-scanner server-header "$here/protocol/wlr-layer-shell-unstable-v1.xml" "$out/wlr-layer-shell-unstable-v1-protocol.h"
wayland-scanner server-header "$here/protocol/gtk-shell.xml" "$out/gtk-shell-protocol.h"
wayland-scanner private-code "$here/protocol/gtk-shell.xml" "$out/gtk-shell-protocol.c"
# shellcheck disable=SC2046
ccache gcc -g -O2 -Wall -Wno-unused-parameter -shared -fPIC -o "$out/libsoul.so.new" "$here/core.c" "$out/gtk-shell-protocol.c" "$out/xdg-shell-protocol.c" "$out/keyboard-shortcuts-inhibit-protocol.c" -I"$out" "${inc[@]}" \
    $(pkg-config --cflags --libs wayland-server wayland-client xkbcommon pixman-1 xcb) "${lib[@]}" -lwlroots-0.20
mv "$out/libsoul.so.new" "$out/libsoul.so"     # a running Soul keeps the old one

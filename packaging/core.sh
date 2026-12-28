#!/bin/bash
# Build libsoul.so with wlroots and its libraries inside, so it needs nothing but glibc.
# Runs in the manylinux_2_34 container:
#   podman run --rm -v .:/soul:ro -v OUT:/out [-v SOURCES:/sources] quay.io/pypa/manylinux_2_34_x86_64 /soul/packaging/core.sh
# OUT gets libsoul.so and licenses/. Soul's own windows and the headless desktop are in; drawing is in software.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); src=/tmp/build
# xkbcommon keeps this path and looks there for keymaps, so never one that any user can create, as in /tmp
P=/opt/soul-core; dl=/sources
mkdir -p "$src" "$P" "$dl" /out/licenses
export PATH=/opt/python/cp312-cp312/bin:$P/bin:$PATH
export PKG_CONFIG_PATH=$P/lib/pkgconfig:$P/share/pkgconfig CFLAGS="-O2 -fPIC -ffile-prefix-map=$src=."
pip install -q --root-user-action=ignore --disable-pip-version-check meson==1.9.1 ninja==1.13.0

grep -v '^#' "$here/sources.lock" | while read -r sum file urls; do
    for url in $urls $urls; do      # each address twice, none for long
        [ ! -f "$dl/$file" ] || break
        curl -sSfL --connect-timeout 10 --max-time 60 -o "$dl/$file.part" "$url" && mv "$dl/$file.part" "$dl/$file" \
            || echo "not from $url"
    done
    echo "$sum  $dl/$file" | sha256sum -c --quiet
    tar -xf "$dl/$file" -C "$src"
done

cd "$src"
( cd libffi-3.5.2 && ./configure -q --prefix="$P" --libdir="$P/lib" --disable-shared --enable-static --with-pic \
    --disable-docs --disable-multi-os-directory && make -s -j"$(nproc)" install ) > libffi.log 2>&1 || { tail -30 libffi.log; exit 1; }
m() {   # m FOLDER OPTIONS…: build one library as a static one
    local d=$1; shift
    { meson setup "$d/_b" "$d" --prefix="$P" --libdir=lib --buildtype=release --default-library=static \
        --wrap-mode=nodownload --auto-features=disabled "$@" && ninja -C "$d/_b" install; } > "$d.log" 2>&1 \
        || { tail -40 "$d.log"; exit 1; }
    echo "built $d"
}
m wayland-1.26.0 -Dtests=false -Ddocumentation=false -Ddtd_validation=false
m wayland-protocols-1.50 -Dtests=false
m libdrm-2.4.134 -Dtests=false -Dudev=false
m pixman-0.46.4
m libxkbcommon-xkbcommon-1.13.1 -Denable-tools=false -Denable-x11=false -Denable-docs=false -Denable-wayland=false \
    -Denable-xkbregistry=false -Dxkb-config-root=/usr/share/X11/xkb -Dxkb-config-extra-path=/etc/xkb -Dx-locale-root=/usr/share/X11/locale
m wlroots-0.20.2 -Dexamples=false -Drenderers=[] -Dbackends=[] -Dallocators=[] -Dicon_directory=/usr/share/icons

# the code behind this header is in wlroots already
wayland-scanner client-header "$P/share/wayland-protocols/stable/xdg-shell/xdg-shell.xml" xdg-shell-client-protocol.h
wayland-scanner client-header "$P/share/wayland-protocols/unstable/keyboard-shortcuts-inhibit/keyboard-shortcuts-inhibit-unstable-v1.xml" \
    keyboard-shortcuts-inhibit-client-protocol.h
wayland-scanner server-header /soul/protocol/wlr-layer-shell-unstable-v1.xml wlr-layer-shell-unstable-v1-protocol.h
# shellcheck disable=SC2046
gcc -g1 -O2 -Wall -Wno-unused-parameter -shared -fPIC "-ffile-prefix-map=/soul=." -o /out/libsoul.so /soul/core.c -I. \
    $(pkg-config --static --cflags --libs wlroots-0.20 wayland-server wayland-client xkbcommon pixman-1) \
    -Wl,--exclude-libs,ALL -Wl,--no-undefined
strip --strip-debug /out/libsoul.so
for d in libffi-3.5.2 wayland-1.26.0 libdrm-2.4.134 pixman-0.46.4 libxkbcommon-xkbcommon-1.13.1 wlroots-0.20.2; do
    for f in LICENSE COPYING; do [ ! -f "$d/$f" ] || cp "$d/$f" "/out/licenses/${d%-*}.txt"; done
done
sed -n '/Copyright 1999/,/\*\//p' libdrm-2.4.134/xf86drm.h > /out/licenses/libdrm.txt     # it has no license file
sed -n '/<copyright>/,/<\/copyright>/p' /soul/protocol/wlr-layer-shell-unstable-v1.xml > /out/licenses/wlr-layer-shell-protocol.txt
echo "needs:"; readelf -d /out/libsoul.so | sed -n 's/.*NEEDED.*\[\(.*\)\]/  \1/p'
echo "newest glibc:"; objdump -T /out/libsoul.so | grep -oE 'GLIBC_[0-9.]+' | sort -uV | tail -1
if strings /out/libsoul.so | grep -E '^/(tmp|root|home|soul)'; then echo "a path of the build is inside"; exit 1; fi
ls -l /out /out/licenses

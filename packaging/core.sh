#!/bin/bash
# Build libsoul.so with wlroots and its libraries inside, so it needs nothing but glibc, and libsoul-session.so, the one
# for a real screen: it draws on the graphics card, and takes libinput, systemd and Mesa's libraries from the system.
# Runs in the manylinux_2_34 container:
#   podman run --rm -v .:/soul:ro -v OUT:/out [-v SOURCES:/sources] quay.io/pypa/manylinux_2_34_x86_64 /soul/packaging/core.sh
# OUT gets both and licenses/. libsoul.so has Soul's own windows and the headless desktop, and draws in software.
# The libraries take minutes, Soul's own core seconds. A container that has built them (podman commit) builds only the core.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); src=/tmp/build
# xkbcommon keeps this path and looks there for keymaps, so never one that any user can create, as in /tmp
P=/opt/soul-core; dl=/sources
mkdir -p "$src" "$P" "$dl" /out/licenses
export PATH=/opt/python/cp312-cp312/bin:$P/bin:$PATH
export PKG_CONFIG_PATH=$P/lib/pkgconfig:$P/share/pkgconfig CFLAGS="-O2 -fPIC -ffile-prefix-map=$src=."

libraries() {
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
c() {   # c FOLDER OPTIONS…: the same for the X11 libraries, which use configure
    local d=$1; shift
    ( cd "$d" && ./configure -q --prefix="$P" --libdir="$P/lib" --disable-shared --enable-static --with-pic "$@" \
        && make -s -j"$(nproc)" install ) > "$d.log" 2>&1 || { tail -40 "$d.log"; exit 1; }
    echo "built $d"
}
dnf -q -y install xorg-x11-proto-devel m4 > dnf-x11.log 2>&1 || { tail -30 dnf-x11.log; exit 1; }
c xcb-proto-1.17.0
c libXau-1.0.12
c libxcb-1.17.0 --disable-devel-docs --without-doxygen
c xcb-util-wm-0.4.2
# Xwayland itself is a program of the system; wlroots only wants to know where it is
printf '%s\n' xwayland=/usr/bin/Xwayland have_listenfd=true Name:xwayland Description:X11 Version:22.1 > "$P/share/pkgconfig/xwayland.pc"
m wayland-1.26.0 -Dtests=false -Ddocumentation=false -Ddtd_validation=false
m wayland-protocols-1.50 -Dtests=false
m libdrm-2.4.134 -Dtests=false -Dudev=false
m pixman-0.46.4
m libxkbcommon-xkbcommon-1.13.1 -Denable-tools=false -Denable-x11=false -Denable-docs=false -Denable-wayland=false \
    -Denable-xkbregistry=false -Dxkb-config-root=/usr/share/X11/xkb -Dxkb-config-extra-path=/etc/xkb -Dx-locale-root=/usr/share/X11/locale
m wlroots-0.20.2 -Dxwayland=enabled -Dexamples=false -Drenderers=[] -Dbackends=[] -Dallocators=[] -Dicon_directory=/usr/share/icons

dnf -q -y --enablerepo=crb install libinput-devel systemd-devel mesa-libgbm-devel mesa-libEGL-devel libglvnd-devel hwdata \
    > dnf.log 2>&1 || { tail -30 dnf.log; exit 1; }
local -x PKG_CONFIG_PATH=$PKG_CONFIG_PATH:/usr/lib64/pkgconfig:/usr/share/pkgconfig      # for the libraries here only
printf '%s\n' pkgdatadir=/usr/share/hwdata Name:hwdata Description:names Version:1 > "$P/share/pkgconfig/hwdata.pc"
m libdisplay-info-0.3.0
m seatd-0.9.3 -Dlibseat-logind=systemd -Dlibseat-seatd=enabled -Dserver=disabled -Dexamples=disabled -Dman-pages=disabled
rm -r wlroots-0.20.2/_b
m wlroots-0.20.2 --prefix="$S" -Dxwayland=enabled -Dexamples=false -Drenderers=gles2 -Dbackends=drm,libinput -Dallocators=gbm -Dsession=enabled \
    -Dicon_directory=/usr/share/icons
touch "$P/ready"
}
S=$P/session
[ -f "$P/ready" ] || libraries
cd "$src"

# the code behind this header is in wlroots already
wayland-scanner client-header "$P/share/wayland-protocols/stable/xdg-shell/xdg-shell.xml" xdg-shell-client-protocol.h
wayland-scanner client-header "$P/share/wayland-protocols/unstable/keyboard-shortcuts-inhibit/keyboard-shortcuts-inhibit-unstable-v1.xml" \
    keyboard-shortcuts-inhibit-client-protocol.h
wayland-scanner server-header /soul/protocol/wlr-layer-shell-unstable-v1.xml wlr-layer-shell-unstable-v1-protocol.h
wayland-scanner server-header /soul/protocol/gtk-shell.xml gtk-shell-protocol.h
wayland-scanner private-code /soul/protocol/gtk-shell.xml gtk-shell-protocol.c
core() {   # core NAME LIBRARIES…: Soul's core with the wlroots that pkg-config finds
    local out=/out/$1; shift
    # shellcheck disable=SC2046
    gcc -g1 -O2 -Wall -Wno-unused-parameter -shared -fPIC "-ffile-prefix-map=/soul=." -o "$out" /soul/core.c gtk-shell-protocol.c -I. \
        $(pkg-config --cflags wlroots-0.20) $(pkg-config --variable=libdir wlroots-0.20)/libwlroots-0.20.a \
        $(pkg-config --static --cflags --libs wayland-server wayland-client xkbcommon pixman-1 libdrm \
            xcb xcb-composite xcb-ewmh xcb-icccm xcb-render xcb-res xcb-xfixes) "$@" \
        -Wl,--as-needed -Wl,--exclude-libs,ALL -Wl,--no-undefined
    strip --strip-debug "$out"
}
core libsoul.so -lm
PKG_CONFIG_PATH=$S/lib/pkgconfig:$PKG_CONFIG_PATH:/usr/lib64/pkgconfig:/usr/share/pkgconfig core libsoul-session.so \
    "$P/lib/libdisplay-info.a" "$P/lib/libseat.a" -linput -ludev -lsystemd -lgbm -lEGL -lGLESv2 -lm

for d in libffi-3.5.2 wayland-1.26.0 libdrm-2.4.134 pixman-0.46.4 libxkbcommon-xkbcommon-1.13.1 wlroots-0.20.2 \
    libdisplay-info-0.3.0 seatd-0.9.3 libXau-1.0.12 libxcb-1.17.0 xcb-util-wm-0.4.2; do
    for f in LICENSE COPYING; do [ ! -f "$d/$f" ] || cp "$d/$f" "/out/licenses/${d%-*}.txt"; done
done
sed -n '/Copyright 1999/,/\*\//p' libdrm-2.4.134/xf86drm.h > /out/licenses/libdrm.txt     # it has no license file
sed -n '/<copyright>/,/<\/copyright>/p' /soul/protocol/wlr-layer-shell-unstable-v1.xml > /out/licenses/wlr-layer-shell-protocol.txt
for f in /out/libsoul.so /out/libsoul-session.so; do
    echo "$f needs:"; readelf -d "$f" | sed -n 's/.*NEEDED.*\[\(.*\)\]/  \1/p'
    echo "newest glibc:"; objdump -T "$f" | grep -oE 'GLIBC_[0-9.]+' | sort -uV | tail -1
    # /tmp/.X11-unix is where X11 programs look
    if strings "$f" | grep -E '^/(tmp|root|home|soul)' | grep -v '^/tmp/\.X'; then echo "a path of the build is inside"; exit 1; fi
done
ls -l /out /out/licenses

#!/bin/sh
# FreeBSD or NetBSD, as root in a machine of its own: the packages, then Soul's core with the system's wlroots, then
# system-part.sh on this checkout. Nothing built here is offered to anybody.
#   sh test/system-bsd.sh OUT
set -eu
here=$(cd "$(dirname "$0")/.." && pwd); mkdir -p "$1"; out=$(cd "$1" && pwd)
echo "== $(uname -srm)"
case $(uname -s) in
    FreeBSD)
        prefix=/usr/local
        env ASSUME_ALWAYS_YES=yes pkg install -q bash python312 py312-pygobject py312-pycairo gtk4 gtk4-layer-shell \
            gobject-introspection dbus dconf grim wtype adwaita-icon-theme dejavu xkeyboard-config \
            wlroots020 wayland-protocols pkgconf ;;
    NetBSD)
        core_only=1       # see the job's comment in systems.yml
        prefix=/usr/pkg; PATH=/usr/pkg/bin:/usr/pkg/sbin:/usr/X11R7/bin:$PATH; export PATH
        export PKG_CONFIG_PATH=/usr/X11R7/lib/pkgconfig
        sets=https://cdn.netbsd.org/pub/NetBSD/NetBSD-$(uname -r)/$(uname -m)/binary/sets
        cd /tmp; ftp -V -o sums "$sets/SHA512"
        for set in comp xbase xcomp; do       # parts of the system: its compiler and X libraries, no packages
            [ $set != comp ] || [ ! -e /usr/include/stdio.h ] || continue
            ftp -V -o $set.tar.xz "$sets/$set.tar.xz"
            grep -qxF "$(cksum -a SHA512 $set.tar.xz)" sums || { echo "FAIL the sum of $set.tar.xz"; exit 1; }
            tar -xpf $set.tar.xz -C /
        done
        pkg_add -u bash python312 py312-gobject3 py312-cairo gtk4 gtk4-layer-shell gobject-introspection \
            dbus dconf grim wtype adwaita-icon-theme dejavu-ttf xkeyboard-config wlroots xcb-util-wm \
            wayland-protocols pkgconf ;;
    *) echo "this is for FreeBSD and NetBSD"; exit 1 ;;
esac
dbus-uuidgen --ensure
echo "PASS every package is there"
home=/home/tester build=/home/tester/build; mkdir -p /home
case $(uname -s) in
    FreeBSD) pw useradd tester -m -d $home -s /bin/sh ;;
    *) useradd -m -d $home -s /bin/sh tester ;;
esac
mkdir -p $build/sys $home/run; chmod 700 $home/run; : > $home/run/lacks

# The one stand-in: core.c includes sys/prctl.h, which only Linux has, to give its process a name. Here the name stays
# as it is. This goes when core.c no longer needs it.
printf '#define PR_SET_NAME 15\n#define prctl(what, name) ((void)(name))\n' > $build/sys/prctl.h

# as in build.sh, with this system's own compiler; the packages' headers first: NetBSD's own xcb_icccm.h is an older one
protocols=$prefix/share/wayland-protocols
xdg=$protocols/stable/xdg-shell/xdg-shell.xml
inhibit=$protocols/unstable/keyboard-shortcuts-inhibit/keyboard-shortcuts-inhibit-unstable-v1.xml
wayland-scanner client-header $xdg $build/xdg-shell-client-protocol.h
wayland-scanner private-code $xdg $build/xdg-shell-protocol.c
wayland-scanner client-header $inhibit $build/keyboard-shortcuts-inhibit-client-protocol.h
wayland-scanner private-code $inhibit $build/keyboard-shortcuts-inhibit-protocol.c
wayland-scanner server-header "$here/protocol/wlr-layer-shell-unstable-v1.xml" $build/wlr-layer-shell-unstable-v1-protocol.h
wayland-scanner server-header "$here/protocol/gtk-shell.xml" $build/gtk-shell-protocol.h
wayland-scanner private-code "$here/protocol/gtk-shell.xml" $build/gtk-shell-protocol.c
# shellcheck disable=SC2046
if cc -g -O2 -Wall -Wno-unused-parameter -shared -fPIC -o $build/libsoul.so "$here/core.c" $build/*-protocol.c -I$build -I$prefix/include \
    $(pkgconf --cflags --libs wlroots-0.20 wayland-server wayland-client xkbcommon pixman-1 xcb) -Wl,-rpath,$prefix/lib -Wl,-rpath,/usr/X11R7/lib
then echo "PASS the core builds"; else echo "FAIL the core builds"; exit 1; fi

# the user of the tests may not read root's folders
cp -R "$here" $home/tree; mkdir $home/shots; touch $build/libsoul.so       # newer than core.c, so Soul takes it
chown -R tester $home
result=0
su tester -c "cd $home && PATH=$PATH HOME=$home LANG=C.UTF-8 XDG_RUNTIME_DIR=$home/run SOUL_CORE_ONLY=${core_only:-} SOUL_PATIENCE=${SOUL_PATIENCE:-100} SOUL_TREE=$home/tree SOUL_BUILD=$build \
    SOUL_OUT=$home/shots SOUL_PYTHON=$prefix/bin/python3.12 XDG_DATA_DIRS=$prefix/share bash $home/tree/test/system-part.sh" || result=$?
cp -R $home/shots/. "$out"
exit $result

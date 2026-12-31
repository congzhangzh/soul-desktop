#!/bin/bash
# Puts what Soul takes from the system into a clean container of any Linux, from that system's own packages, with foot as
# the app to open, and makes the user of the tests. What the system does not have is named, not hidden.
set -eu
. /etc/os-release
echo "== $PRETTY_NAME $(uname -m)"
case " $ID ${ID_LIKE:-} " in
    *" debian "*)
        export DEBIAN_FRONTEND=noninteractive
        want="python3 python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-4.0 gir1.2-gtk4layershell-1.0 libgtk4-layer-shell0
              dbus-daemon dconf-cli grim wtype foot xkb-data adwaita-icon-theme fonts-dejavu-core procps"
        apt-get update -q; have=()
        for p in $want; do
            if [ -n "$(apt-cache madison "$p")" ]; then have+=("$p"); else echo "MISSING $p"; fi
        done
        apt-get install -y -q --no-install-recommends "${have[@]}" ;;
    *" fedora "*)
        want="python3 python3-gobject gobject-introspection python3-cairo gtk4 gtk4-layer-shell dbus-daemon dconf grim wtype foot xkeyboard-config
              adwaita-icon-theme dejavu-sans-fonts dejavu-sans-mono-fonts procps-ng util-linux shadow-utils findutils gawk"
        if [ "$ID" != fedora ]; then        # Red Hat's family: more programs come from EPEL
            dnf -y -q install epel-release dnf-plugins-core; dnf config-manager --set-enabled crb
        fi
        # shellcheck disable=SC2086
        dnf -y -q --setopt=install_weak_deps=False --setopt=strict=0 --setopt=skip_unavailable=True install $want
        for p in $want; do rpm -q --quiet "$p" || rpm -q --quiet --whatprovides "$p" || echo "MISSING $p"; done ;;
    *" suse "*)
        want="python3 python3-gobject python3-gobject-Gdk python3-gobject-cairo python3-cairo typelib-1_0-Gtk-4_0
              typelib-1_0-Gtk4LayerShell-1_0 libgtk4-layer-shell0 dbus-1-daemon dconf grim wtype foot xkeyboard-config
              adwaita-icon-theme dejavu-fonts procps util-linux shadow findutils gawk"
        zypper -nq refresh
        # shellcheck disable=SC2086
        zypper -nq --ignore-unknown install --no-recommends $want
        for p in $want; do rpm -q --quiet --whatprovides "$p" || echo "MISSING $p"; done ;;
    *" arch "*|*" archarm "*)
        want="python python-gobject python-cairo gtk4 gtk4-layer-shell dbus dconf grim wtype foot xkeyboard-config
              adwaita-icon-theme ttf-dejavu procps-ng which"
        # the image carries an older set of keys, and no secret key to renew it with
        pacman-key --init 2>/dev/null; pacman -Sy --noconfirm --noprogressbar archlinux-keyring >/dev/null
        pacman-key --populate archlinux 2>/dev/null; pacman -Su --noconfirm --noprogressbar >/dev/null
        for p in $want; do
            pacman -S --needed --noconfirm --noprogressbar "$p" >/dev/null || echo "MISSING $p"
        done ;;
    *) echo "no list of packages for $ID"; exit 1 ;;
esac
useradd -m tester
echo tester:soul-test | chpasswd

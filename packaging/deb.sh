#!/bin/bash
# packaging/deb.sh WHEEL OUT_FOLDER: Soul and its display manager as a Debian package, from the tested wheel; no root
set -eu
wheel=$1 out=$2 here=$(cd "$(dirname "$0")" && pwd); version=$(basename "$wheel" | cut -d- -f2)
root=$(mktemp -d); trap 'rm -r "$root"' EXIT
lib=$root/usr/lib/soul-desktop; doc=$root/usr/share/doc/soul-desktop
mkdir -p "$root"/{DEBIAN,etc/pam.d,usr/bin,usr/sbin,usr/lib/systemd/system,usr/share/wayland-sessions} "$lib" "$doc" "$out"
python3 -I -c "import sys, zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])" "$wheel" "$lib"
cp "$lib"/*.dist-info/licenses/LICENSE "$doc/copyright"; rm -r "$lib"/*.dist-info
# shellcheck disable=SC2016
printf '#!/bin/sh\nSOUL_PYTHON=${SOUL_PYTHON:-/usr/bin/python3} exec /bin/bash /usr/lib/soul-desktop/soul_desktop/soul "$@"\n' > "$root/usr/bin/soul"
printf '#!/bin/sh\nexec /usr/bin/python3 -I /usr/lib/soul-desktop/soul_desktop/login.py\n' > "$root/usr/sbin/soul-login"
printf '%s\n' '[Desktop Entry]' Name=Soul 'Comment=A small Wayland desktop' 'Exec=/usr/bin/soul session' Type=Application \
    DesktopNames=Soul > "$root/usr/share/wayland-sessions/soul.desktop"
cp "$here/login/soul-login.service" "$root/usr/lib/systemd/system/"
for name in soul-login soul-login-greeter; do cp "$here/login/$name.pam" "$root/etc/pam.d/$name"; done
printf '/etc/pam.d/soul-login\n/etc/pam.d/soul-login-greeter\n' > "$root/DEBIAN/conffiles"
cp "$here/deb/templates" "$here/deb/config" "$here/deb/postrm" "$root/DEBIAN/"
for name in postinst prerm; do sed -e "/^@LINK@$/{r $here/deb/link" -e 'd}' "$here/deb/$name" > "$root/DEBIAN/$name"; done
chmod -R u=rwX,go=rX "$root"
chmod 755 "$root"/DEBIAN/{config,postinst,prerm,postrm} "$root/usr/bin/soul" "$root/usr/sbin/soul-login"
cat > "$root/DEBIAN/control" <<C
Package: soul-desktop
Version: $version
Architecture: amd64
Section: x11
Priority: optional
Installed-Size: $(du -sk "$root/usr" | cut -f1)
Maintainer: Cong Zhang <congzhangzh@users.noreply.github.com>
Homepage: https://github.com/congzhangzh/soul-desktop
Provides: x-display-manager
Depends: bash, debconf (>= 1.5), dbus-daemon, dconf-cli, libc6 (>= 2.34), libpam-runtime, libpam-systemd, python3, python3-gi, python3-gi-cairo, python3-cairo, gir1.2-gtk-4.0, gir1.2-gtk4layershell-1.0, libgtk4-layer-shell0, grim, wtype, xkb-data, libegl1, libgles2, libgbm1, libgl1-mesa-dri, adwaita-icon-theme
Recommends: xwayland, pipewire, wireplumber, xdg-desktop-portal-wlr, slurp, gnome-keyring, foot
Description: small Wayland desktop with its own login screen
 Soul is a desktop that you can read and change while it runs, and a display
 manager that greets you on the computer's screen. The login screen also starts
 the other Wayland desktops of this computer, such as GNOME and Plasma.
 "soul dm" shows and changes the display manager, also over ssh.
C
dpkg-deb --build --root-owner-group "$root" "$out/soul-desktop_${version}_amd64.deb"

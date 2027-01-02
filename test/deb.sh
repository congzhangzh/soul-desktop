#!/bin/bash
# The Debian package in a clean Debian, as root: installed with what it asks for, chosen, complete, and gone without a trace.
#   podman run --rm -v DEB_FOLDER:/deb:ro -v ./test:/test:ro debian:13 bash /test/deb.sh
set -eu
export DEBIAN_FRONTEND=noninteractive
apt-get update -q > /dev/null
apt-get install -y -q --no-install-recommends /deb/*.deb > /tmp/apt.log 2>&1 || { tail -20 /tmp/apt.log; exit 1; }
soul doctor                 # exit 1 when something that Soul needs is missing
[ "$(cat /etc/X11/default-display-manager)" = /usr/sbin/soul-login ]
[ "$(readlink /etc/systemd/system/display-manager.service)" = /lib/systemd/system/soul-login.service ]
getent passwd soul-login > /dev/null
soul entry | diff - /usr/share/wayland-sessions/soul.desktop
apt-get purge -y -q soul-desktop > /tmp/apt.log 2>&1 || { tail -20 /tmp/apt.log; exit 1; }
for left in /usr/lib/soul-desktop /etc/pam.d/soul-login /var/lib/soul-login /etc/X11/default-display-manager \
    /etc/systemd/system/display-manager.service; do
    [ ! -e "$left" ] && [ ! -L "$left" ] || { echo "still there: $left"; exit 1; }
done
echo "the package: installed, chosen, complete, gone"

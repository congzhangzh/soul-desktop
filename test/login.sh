#!/bin/bash
# Prepares a clean container (test/Containerfile) for the display manager, then runs test/login.py there, as root:
#   podman run --rm --init -v DIST:/dist:ro -v .:/soul:ro [-v OUT:/out] soul-test bash /soul/test/login.sh
set -eu
python3 -c "import sys, zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])" /dist/*manylinux*.whl /opt/soul
userdel -r tester 2>/dev/null
useradd --system --create-home --home-dir /var/lib/soul-login --shell /usr/sbin/nologin soul-login
useradd -m -c "Anna Berg" -s /bin/bash anna; useradd -m -c "Bob Lund" -s /bin/bash bob
useradd -m -c "Closed" -s /usr/sbin/nologin closed; echo closed:closed-secret-3 | chpasswd
printf 'anna:anna-secret-1\nbob:bob-secret-2\n' | chpasswd
cp /soul/packaging/login/soul-login.pam /etc/pam.d/soul-login
cp /soul/packaging/login/soul-login-greeter.pam /etc/pam.d/soul-login-greeter
mkdir -p /out
exec env LANG=C.UTF-8 XDG_RUNTIME_DIR=/run python3 /soul/test/login.py /opt/soul/soul_desktop /out

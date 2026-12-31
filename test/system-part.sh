#!/bin/bash
# For a system whose packages lack something that Soul needs: what works there all the same, and is it still missing?
# The words are what "soul doctor" must name as missing, exactly: red on the day the system brings it, and then the
# system moves up to the whole test, smoke.sh.
# For Linux only unsupported systems have it, and systems.yml does not run those; FreeBSD uses it with nothing lacking.
# SOUL_CORE_ONLY=1 is for a system where the core starts and programs do not open.
# SOUL_PATIENCE=600 waits 60 s for each thing in place of 10.
# SOUL_TREE=folder tries the checkout there in place of a package, as system-bsd.sh does.
#   docker run --rm --init -v DIST:/dist:ro -v .:/soul:ro [-v OUT:/out] IMAGE /soul/test/system-part.sh "Gtk4LayerShell 1.0" ...
set -uo pipefail
if [ "$(id -u)" = 0 ]; then
    mkdir -p /run/user/1000 /out; chown tester: /run/user/1000 /out; chmod 700 /run/user/1000
    printf '%s\n' "$@" | sort > /run/user/1000/lacks
    exec su tester -s /bin/bash -c "XDG_RUNTIME_DIR=/run/user/1000 LANG=C.UTF-8 bash $0"
fi
fails=0; cd ~ || exit 1
check() { local what=$1; shift; if "$@"; then echo "PASS $what"; else echo "FAIL $what"; fails=$((fails + 1)); fi; }
here=$(cd "$(dirname "$0")" && pwd); package=${SOUL_TREE:-$HOME/package/soul_desktop} python=${SOUL_PYTHON:-python3}
out=${SOUL_OUT:-/out}
within() { for _ in $(seq "${SOUL_PATIENCE:-100}"); do eval "$1" >/dev/null 2>&1 && return 0; sleep 0.1; done; return 1; }
soul() { bash "$package/soul" "$@"; }
windows() { soul ask '{"do":"windows"}'; }

[ -n "${SOUL_TREE:-}" ] || check "the package unpacks" python3 -c "import sys, zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])" /dist/*.whl ~/package
soul doctor > ~/doctor; cat ~/doctor
sed -n 's/^missing //p' ~/doctor | sort > ~/missing
check "what is missing is what we know, no more and no less" [ "$(cat "$XDG_RUNTIME_DIR/lacks")" = "$(cat ~/missing)" ]
soul headless > ~/soul.log 2>&1 &
check "Soul's core is up" within "windows | grep -q '^\['"
WAYLAND_DISPLAY=$(cat "$XDG_RUNTIME_DIR/soul/display") GSK_RENDERER=cairo "$python" "$here/system_app.py" ~/typed > ~/app.log 2>&1 &
opens() { within "windows | grep -q org.example.typing"; }
if [ -n "${SOUL_CORE_ONLY:-}" ]; then       # red on the day it does: then the rest is tested there too
    not_yet() { ! opens; }
    check "a program does not open yet, as we know" not_yet
else
    check "a program opens" opens
    sleep 0.5
    for code in 31 24 22 38 28; do      # s o u l Return, as a keyboard sends them
        soul ask "{\"do\":\"key\",\"x\":$code}" > /dev/null
    done
    check "typing reaches it" within "grep -qx soul ~/typed"
    if ! grep -q Gtk4LayerShell ~/missing; then
        check "dock, circle and messages run" within "[ \$(pgrep -f '(dock|circle|messages)\.py' | wc -l) -eq 3 ]"
        sleep 1; soul shot "$out/desktop.png"
        check "a picture of the desktop" [ "$(wc -c < "$out/desktop.png" 2>/dev/null || echo 0)" -gt 20000 ]
    fi
fi
cp "$XDG_RUNTIME_DIR"/soul/*.log ~/soul.log "$out"/ 2>/dev/null
soul stop
check "it stops, and nothing stays" within "! pgrep -f 'compositor\.py|system_app\.py'"
[ $fails = 0 ] || { echo "--- program"; tail -20 ~/app.log; echo "--- soul.log"; grep -v '^agent: {"do": "windows"}' ~/soul.log | tail -30
    tail -n 5 "$out"/dock.log "$out"/circle.log "$out"/messages.log 2>/dev/null; }
echo "$fails failed"; exit $((fails > 0))

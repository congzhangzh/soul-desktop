#!/bin/bash
# The wheel as a user takes it, in a clean container (test/Containerfile): install, doctor, a desktop with an app, stop.
# --init: something must clear away the programs that ended, or they count as still there.
# With the word clicks, care, tiling, titlebar, recorders, sign, desks, menus, logout, leave, program or drag it runs that file of test/ instead; with demo, test/demo.py (in the image soul-demo).
#   podman run --rm --init -v DIST:/dist:ro -v .:/soul:ro [-v OUT:/out] soul-test /soul/test/smoke.sh
set -uo pipefail
if [ "$(id -u)" = 0 ]; then
    mkdir -p /run/user/1000 /out; chown tester: /run/user/1000 /out; chmod 700 /run/user/1000
    exec su tester -s /bin/bash -c "XDG_RUNTIME_DIR=/run/user/1000 LANG=C.UTF-8 bash $0 $*"
fi
fails=0; cd ~ || exit 1
check() { local what=$1; shift; if "$@"; then echo "PASS $what"; else echo "FAIL $what"; fails=$((fails + 1)); fi; }
within() { for _ in $(seq 100); do eval "$1" >/dev/null 2>&1 && return 0; sleep 0.1; done; return 1; }
windows() { soul ask '{"do":"windows"}'; }

python3 -m venv --without-pip ~/env
python3 -c "import sys, zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])" /dist/*manylinux*.whl "$(echo ~/env/lib/python3*/site-packages)"
mkdir -p ~/bin; printf '#!%s/env/bin/python\nfrom soul_desktop.cli import main\nmain()\n' "$HOME" > ~/bin/soul; chmod +x ~/bin/soul
if command -v uv >/dev/null; then rm -r ~/bin; uv tool install -q --no-index /dist/*manylinux*.whl; export PATH=~/.local/bin:$PATH; fi
export PATH=~/bin:$PATH

case ${1:-} in
    clicks|care|tiling|titlebar|recorders|sign|desks|menus|logout|leave|program|drag) SOUL_TEST_PASSWORD=soul-test exec python3 "/soul/test/$1.py" "$(command -v soul)" /out ;;
esac
if [ "${1:-}" = demo ]; then
    echo "PS1='\$ '" > ~/.bashrc
    mkdir -p ~/.config/foot ~/Documents ~/Music ~/Pictures ~/Projects
    printf 'bin\nenv\ntmp\n' > ~/.hidden
    printf '[main]\nfont=monospace:pixelsize=15\ninitial-window-size-chars=84x24\npad=10x8\n' > ~/.config/foot/foot.ini
    exec python3 /soul/test/demo.py "$(command -v soul)" /out "${@:2}"
fi
check "doctor finds everything" soul doctor
case $(. /etc/os-release; echo " ${ID:-} ${ID_LIKE:-} ") in      # by the system's name: soul goes by the program it finds
    *" arch "*)               how="sudo pacman -S python" ;;
    *suse*)                   how="sudo zypper install python3" ;;
    *" fedora "*|*" rhel "*)  how="sudo dnf install python3" ;;
    *)                        how="sudo apt install python3" ;;
esac
export how
check "without Python it names the command: $how" sh -c '! SOUL_PYTHON=/none soul doctor 2> ~/none && grep -qxF "  $how" ~/none'
# a made-up computer with two graphics cards: the second one is chosen, then it is gone
for card in 0:amdgpu:1:06 1:nvidia:0:01; do
    IFS=: read -r n driver first place <<< "$card"; at=~/sys/devices/0000:$place:00.0
    mkdir -p "$at" ~/sys/drivers/$driver ~/sys/class/drm/card$n; echo "$first" > "$at/boot_vga"
    ln -s ~/sys/drivers/$driver "$at/driver"; ln -s "$at" ~/sys/class/drm/card$n/device
done
export SOUL_SYS=~/sys
check "soul gpu lists the cards" sh -c 'soul gpu | grep -q "^  nvidia "'
check "and keeps a choice" sh -c 'soul gpu nvidia && soul gpu | grep -q "^\* nvidia "'
check "a card that is not there is refused" sh -c '! soul gpu voodoo'
rm -r ~/sys/class/drm/card1
check "the chosen card is gone: automatic" sh -c 'soul gpu | grep -q "^\* auto "'
check "and back to automatic" sh -c 'soul gpu auto && [ ! -e ~/.config/soul/gpu ]'
unset SOUL_SYS
soul headless > ~/soul.log 2>&1 &
check "Soul is up" within "windows | grep -q '^\['"
# a program that starts while no keyboard is there gets a keymap all the same: Chromium crashes without one
keymap() {
    WAYLAND_DISPLAY=$(cat "$XDG_RUNTIME_DIR/soul/display") WAYLAND_DEBUG=1 timeout 5 foot -e sleep 1 > ~/keymap.log 2>&1
    grep -q 'wl_keyboard.*\.enter(' ~/keymap.log && grep -q 'wl_keyboard.*\.keymap(' ~/keymap.log
}
check "a keymap before the first key" keymap
WAYLAND_DISPLAY=$(cat "$XDG_RUNTIME_DIR/soul/display") foot -e sh -c 'read line; echo "$line" > ~/typed; sleep 60' > ~/foot.log 2>&1 &
check "an app opens" within "windows | grep -q foot"
sleep 0.5; soul key 'hello soul'; soul key -k Return
check "typing reaches the app" within "grep -qx 'hello soul' ~/typed"
check "and a keymap after the keyboard that typed is gone" keymap
check "dock, circle and messages run" within "[ \$(pgrep -fc '(dock|circle|messages)\.py') = 3 ]"
soul ask '{"do":"terminal"}' > /dev/null
check "Soul opens the terminal that is there" within "[ \$(windows | grep -o foot | wc -l) -ge 2 ]"
# the doctor again, now with a desktop to look at, in a container without a keychain, a portal and sound
soul doctor > ~/doctor.txt; check "the doctor's hints don't make it fail" [ $? = 0 ]
for name in Keychain "Screen sharing" Sound; do check "it hints: $name" grep -q "^look    $name: " ~/doctor.txt; done
check "and what is well: the code" grep -q "^ok      Soul's code: " ~/doctor.txt
mkdir -p ~/silent; cat > ~/silent/compositor.py <<'END'
import os, socket, time
door = socket.socket(socket.AF_UNIX); door.bind(os.environ["DBUS_SESSION_BUS_ADDRESS"][10:]); door.listen(9)
time.sleep(60)
END
DBUS_SESSION_BUS_ADDRESS=unix:path=$HOME/silent/bus python3 ~/silent/compositor.py & echo $! > ~/silent/pid
check "a bus that never answers: done all the same" sh -c 'SOUL_STATE=~/silent timeout 15 soul doctor > ~/silent.txt'
check "and it says so" grep -q "^look    Keychain: no answer" ~/silent.txt
kill "$(cat ~/silent/pid)"
souls() { windows | grep -o '"app": "soul"' | wc -l; }
for how in nest run; do         # as in a terminal that the session bus started: it has the outer Soul's names
    before=$(souls)
    SOUL_STATE=$XDG_RUNTIME_DIR/soul SOUL_SOCKET=$(cat "$XDG_RUNTIME_DIR/soul/display") SOUL_NAME=soul \
        WAYLAND_DISPLAY=$(cat "$XDG_RUNTIME_DIR/soul/display") WLR_BACKENDS=headless soul $how > ~/$how.log 2>&1 &
    check "soul $how opens a Soul in this one" within "[ \$(souls) = $((before + 1)) ]"
done
sleep 1; for name in nest nest-2; do soul in $name stop; done
check "and they are gone again" within "[ \$(souls) = 0 ]"
sleep 1; soul shot /out/desktop.png
check "a picture of the desktop" [ "$(stat -c %s /out/desktop.png 2>/dev/null || echo 0)" -gt 20000 ]
soul ask '{"do":"key","x":57}' > /dev/null; soul ask '{ "x": 57, "do" : "key" }' > /dev/null
check "a key that an agent pressed is not told in the log" sh -c 'grep -q "^agent: {\"do\": \"key\"}$" ~/soul.log && ! grep "^agent:.*key" ~/soul.log | grep -q 57'
check "soul log shows what each part wrote" sh -c 'for p in dock circle messages; do soul log | grep -q "/$p.log <==" || exit 1; done'
check "no error in the logs" sh -c '! grep -A5 -E "Traceback|ERROR" ~/soul.log "$XDG_RUNTIME_DIR"/soul/*.log'
soul stop
check "it stops, and nothing stays" within "! pgrep -f 'compositor\.py|dock\.py|circle\.py|messages\.py|inspector\.py|foot'"
# as the desktop of an RDP login: its server wants a screen for each monitor of the viewer
soul desktop > ~/desktop.log 2>&1 &
screens() { soul in desktop ask '{"do":"monitors"}' | grep -o HEADLESS | wc -l; }
check "Soul is up as a remote desktop" within "[ \$(screens) = 1 ]"
check "one more screen for the viewer" sh -c 'python3 /soul/test/viewer.py create_output'
check "there are two" within "[ \$(screens) = 2 ]"
box() { soul in desktop ask '{"do":"windows"}' | grep -o '"box": [^]]*]'; }
for how in start later; do      # a program that wants full screen on the second one
  soul in desktop ask "{\"do\":\"launch\",\"command\":\"python3 /soul/test/fullscreen.py HEADLESS-2 $how\"}" > /dev/null
  check "full screen on the second one ($how)" within "[ '$(printf '"box": [1280, 0, 1280, 720]')' = \"\$(box)\" ]"
  pkill -f test/fullscreen.py
  check "that window is gone ($how)" within "[ -z \"\$(box)\" ]"
done
check "the second one goes" sh -c 'python3 /soul/test/viewer.py output HEADLESS-2 unplug'
check "Soul goes on with one" within "[ \$(screens) = 1 ]"
check "the last one stays" sh -c '! python3 /soul/test/viewer.py output HEADLESS-1 unplug'
soul in desktop stop
check "it stops, and its door is gone" within "! ls $XDG_RUNTIME_DIR/sway-ipc.* && ! pgrep -f 'compositor\.py'"
[ $fails = 0 ] || { tail -20 ~/desktop.log; echo "--- soul.log"; tail -30 ~/soul.log; tail -n 5 "$XDG_RUNTIME_DIR"/soul/*.log; }
echo "$fails failed"; exit $((fails > 0))

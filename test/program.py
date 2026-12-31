"""The active program's own commands in the menu at the top.
  python3 test/program.py SOUL_COMMAND [PICTURE_FOLDER]      exit 1 when one check fails"""
import os
import subprocess
import sys
import time

APP = "org.example.Commands"
DONE = os.path.expanduser("~/done")

if sys.argv[1:] == ["program"]:         # the program itself: this file again
    import gi
    gi.require_version("Gtk", "4.0")
    from gi.repository import Gtk

    def opened(app):
        Gtk.ApplicationWindow(application=app, title="Commands", default_width=300, default_height=200).present()

    app = Gtk.Application(application_id=APP)
    app.connect("activate", opened)
    sys.exit(app.run([]))

from hands import Soul, bar_menu, pick, wait  # noqa: E402

failed = []


def check(what, ready, seconds=5):
    good = wait(ready, seconds)
    print("PASS" if good else "FAIL", what, flush=True)
    if not good:
        failed.append(what)


def done():
    """What the program did since the last time."""
    if not os.path.exists(DONE):
        return ""
    with open(DONE, encoding="utf-8") as f:
        text = f.read().strip()
    if text:
        os.remove(DONE)
    return text


place = os.path.expanduser("~/.local/share/applications")
os.makedirs(place, exist_ok=True)
with open(f"{place}/{APP}.desktop", "w", encoding="utf-8") as f:
    f.write(f"""[Desktop Entry]
Type=Application
Name=Commands
Exec=true
Actions=first;second;

[Desktop Action first]
Name=First <b>of</b> the icon
Exec=sh -c "echo first > {DONE}"

[Desktop Action second]
Name=Second of the icon
Exec=sh -c "echo second > {DONE}"
""")

soul = Soul("program", "headless")
with open(f"{soul.state}/pid", encoding="utf-8") as f, open(f"/proc/{f.read().strip()}/environ", encoding="utf-8") as g:
    bus = dict(line.split("=", 1) for line in g.read().split("\0") if line.startswith("DBUS_SESSION_BUS_ADDRESS="))
env = os.environ | bus | {"WAYLAND_DISPLAY": soul.display(), "GSK_RENDERER": "cairo"}  # Soul's parts have it too
program = subprocess.Popen([sys.executable, __file__, "program"], env=env)
check("the program opens", lambda: [w["app"] for w in soul.ask("windows")] == [APP], 15)
time.sleep(1)

menu = bar_menu(soul, 1, 6)
soul.shot("program-icon")
pick(soul, menu, 1)
check("what the program lists for its icon stands in its menu", lambda: done() == "second")
pick(soul, bar_menu(soul, 1, 6), 3)
check("and Soul's own rows after it", lambda: soul.ask("windows")[0]["mode"] == "maximized")

program.kill()
program.wait()
with open(soul.log, encoding="utf-8", errors="replace") as f:
    text = f.read()
check("no error in the log", lambda: "Traceback" not in text, 0.1)
sys.exit(1 if failed else 0)

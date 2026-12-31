"""The active program's own commands in the menu at the top.
  python3 test/program.py SOUL_COMMAND [PICTURE_FOLDER]      exit 1 when one check fails"""
import os
import signal
import subprocess
import sys
import time

APP = "org.example.Commands"
DONE = os.path.expanduser("~/done")

if sys.argv[1:] == ["program"]:         # the program itself: this file again
    import gi
    gi.require_version("Gtk", "4.0")
    from gi.repository import Gio, GLib, Gtk

    def did(action, _, what):
        with open(DONE, "w", encoding="utf-8") as f:
            f.write(what)
        if action.get_state():
            action.set_state(GLib.Variant("b", not action.get_state().get_boolean()))

    def add(to, prefix, name, enabled=True, kind=None, state=None):
        action = Gio.SimpleAction.new_stateful(name, kind, state) if state else Gio.SimpleAction.new(name, kind)
        action.set_enabled(enabled)
        action.connect("activate", did, f"{prefix} {name}")
        to.add_action(action)

    def opened(app):
        for number in (1, 2):
            win = Gtk.ApplicationWindow(application=app, title=f"Window {number}")
            win.set_default_size(300, 200)
            for name in ("new-tab", "close", "first"):      # Soul has a row "Close", the icon lists "first"
                add(win, f"window {number}", name)
            add(win, "", "not-now", enabled=False)
            add(win, "", "needs-a-word", kind=GLib.VariantType.new("s"))
            add(win, f"window {number}", "side_panel", state=GLib.Variant("b", True))
            win.present()
        add(app, "program", "reload-config")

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
check("the program opens", lambda: [w["app"] for w in soul.ask("windows")] == [APP] * 2, 15)
time.sleep(1)

# the icon's two, three commands (not those that are off, need a word or are there already), Soul's four
menu = bar_menu(soul, 1, 9)
soul.shot("program-commands")
pick(soul, menu, 1)
check("what the program lists for its icon stands in its menu", lambda: done() == "second")
for title in ("Window 1", "Window 2"):
    soul.ask("focus", id=next(w["id"] for w in soul.ask("windows") if w["title"] == title))
    time.sleep(1)
    pick(soul, bar_menu(soul, 1, 9), 2)
    check(f"New tab, in the active window: {title}", lambda title=title: done() == f"{title.lower()} new-tab")
pick(soul, bar_menu(soul, 1, 9), 3)
check("a command with a tick", lambda: done() == "window 2 side_panel")
pick(soul, bar_menu(soul, 1, 9), 4)
check("a command of the whole program", lambda: done() == "program reload-config")

os.kill(program.pid, signal.SIGSTOP)
start = time.monotonic()
menu = bar_menu(soul, 1, 9)
took = time.monotonic() - start
check("the menu of a program that hangs does not wait for it", lambda: len(menu) == 9 and took < 8)  # the bus: 25 s
pick(soul, menu, 6)
check("and Soul's own rows work", lambda: soul.ask("windows")[-1]["mode"] == "maximized")
os.kill(program.pid, signal.SIGCONT)
time.sleep(0.5)

program.kill()
program.wait()
with open(soul.log, encoding="utf-8", errors="replace") as f:
    text = f.read()
check("no error in the log", lambda: "Traceback" not in text, 0.1)
sys.exit(1 if failed else 0)

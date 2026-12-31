"""The active program's own commands in the menu at the top.
  python3 test/program.py SOUL_COMMAND [PICTURE_FOLDER]      exit 1 when one check fails"""
import json
import os
import signal
import subprocess
import sys
import time

APP = "org.example.Commands"
DONE = os.path.expanduser("~/done")

MENUS = """<interface><menu id="menus">
<submenu><attribute name="label">_File</attribute>
 <section><item><attribute name="label">_Open…</attribute><attribute name="action">win.open</attribute></item>
  <item><attribute name="label">Save</attribute><attribute name="action">win.not-now</attribute></item></section>
 <section><submenu><attribute name="label">Recent</attribute>
  <item><attribute name="label">A &lt;b&gt;letter&lt;/b&gt;</attribute><attribute name="action">win.recent</attribute>
   <attribute name="target">letter</attribute></item></submenu></section></submenu>
<submenu><attribute name="label">_View</attribute>
 <item><attribute name="label">Side panel</attribute><attribute name="action">win.side_panel</attribute></item>
 <item><attribute name="label">Whole program</attribute><attribute name="action">app.reload-config</attribute></item>
</submenu></menu></interface>"""

if sys.argv[1:2] == ["program"]:        # the program itself: this file again; "menus": it shares some
    import gi
    gi.require_version("Gtk", "4.0")
    from gi.repository import Gio, GLib, Gtk

    def did(action, word, what):
        with open(DONE, "w", encoding="utf-8") as f:
            f.write(what + (" " + word.get_string() if word else ""))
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
            add(win, "", "a-kill")
            add(win, "", "power_off")
            add(win, "", "needs-a-word", kind=GLib.VariantType.new("s"))
            add(win, f"window {number}", "side_panel", state=GLib.Variant("b", True))
            if "menus" in sys.argv:
                add(win, f"window {number}", "open")
                add(win, f"window {number}", "recent", kind=GLib.VariantType.new("s"))
            win.present()
        add(app, "program", "reload-config")

    app = Gtk.Application(application_id=APP)
    app.connect("activate", opened)
    if "menus" in sys.argv:
        app.connect("startup", lambda app: app.set_menubar(Gtk.Builder.new_from_string(MENUS, -1).get_object("menus")))
    sys.exit(app.run([]))

from hands import Soul, bar_menu, pick, rows, wait  # noqa: E402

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


def inside(menu, number):
    """The rows of what is open now, where that menu was."""
    return rows(soul, menu[0][0] - 40, number)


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
pick(soul, bar_menu(soul, 1, 9), 4)
check("a command with a tick", lambda: done() == "window 2 side_panel")
pick(soul, bar_menu(soul, 1, 9), 3)
check("a command of the whole program, by the alphabet", lambda: done() == "program reload-config")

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
program = subprocess.Popen([sys.executable, __file__, "program", "menus"], env=env)
check("a program with menus of its own", lambda: len(soul.ask("windows")) == 2, 15)
time.sleep(1)
menu = bar_menu(soul, 1, 6)
soul.shot("program-with-menus")
pick(soul, menu, 5)             # so there are six rows: its commands are not there twice
check("Soul's rows without its commands", lambda: len(soul.ask("windows")) == 1)
left = soul.ask("windows")[0]["title"].lower()
time.sleep(1)
menu = bar_menu(soul, 2, 3)     # File: Open, Save, Recent
soul.shot("program-file")
pick(soul, menu, 1)
check("a grey row does nothing", lambda: not done() and len(inside(menu, 3)) == 3, 1)
pick(soul, menu, 0)
check("File, Open", lambda: done() == f"{left} open")
menu = bar_menu(soul, 2, 3)
pick(soul, menu, 2)
soul.shot("program-recent")
pick(soul, menu, 0)             # its one row comes where the first one was
check("a menu in a menu, and a command with a word", lambda: done() == f"{left} recent letter")
pick(soul, bar_menu(soul, 3, 2), 0)
check("View, a tick", lambda: done() == f"{left} side_panel")
bar_menu(soul, 3, 2)
soul.shot("program-view")
for key in ("Down", "Return"):
    subprocess.run(["wtype", "-k", key], env=env, check=True)
    time.sleep(0.3)
check("by keys: down, Return", lambda: done() == "program reload-config")


def words_end():
    """Where the words at the left of the bar end."""
    pixel, width, _ = soul.picture()
    return max(x for x in range(width // 2) if max(pixel(x, 13)) < 0x60)


before = words_end()
with open(f"{soul.state}/focus.new", "w", encoding="utf-8") as f:       # as after a program with a line break in a path
    json.dump({"id": 0, "app": "A name that is longer than that of the program", "bus": [":1.1", "/a", "/b"]}, f)
os.replace(f"{soul.state}/focus.new", f"{soul.state}/focus")
check("a program that says nonsense: its name, no commands", lambda: words_end() > before)
program.kill()
program.wait()
check("they go with the program", lambda: not soul.ask("windows"))
with open(soul.log, encoding="utf-8", errors="replace") as f:
    text = f.read()
check("no error in the log", lambda: "Traceback" not in text, 0.1)
sys.exit(1 if failed else 0)

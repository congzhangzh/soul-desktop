"""A program's menu and its submenu are whole on their monitor, wherever they open: in the corners, beside the bar and
the dock, on the left monitor, where two monitors meet, in full screen. The last row of the submenu is really clicked.
  python3 test/menus.py SOUL_COMMAND [PICTURE_FOLDER]      exit 1 when one check fails"""
import os
import re
import subprocess
import sys
import time

from hands import RUN, Soul, wait

PROGRAM = f"{RUN}/menus-program.py"
SAID, CHOSEN = f"{RUN}/menus.said", f"{RUN}/menus.chosen"
with open(PROGRAM, "w", encoding="utf-8") as program:
    program.write(f'''
import gi
gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, Gio, Gtk
def up(app):
    window = Gtk.ApplicationWindow(application=app, default_width=600, default_height=400)
    chosen = Gio.SimpleAction.new("last", None)
    chosen.connect("activate", lambda *_: open({CHOSEN!r}, "a").write("x"))
    app.add_action(chosen)
    menu, more = Gio.Menu(), Gio.Menu()
    for n in range(7):
        more.append(f"Deeper row {{n}}", "app.last" if n == 6 else "app.none")
    menu.append_submenu("More rows", more)
    for n in range(7):
        menu.append(f"Row number {{n}}", "app.none")
    face = Gtk.Box()
    window.set_child(face)
    popover = Gtk.PopoverMenu.new_from_model_full(menu, Gtk.PopoverMenuFlags.NESTED)
    popover.set_parent(face)
    popover.set_has_arrow(False)
    popover.set_halign(Gtk.Align.START)
    click = Gtk.GestureClick(button=3)
    def show(_, n, x, y):
        at = Gdk.Rectangle()
        at.x, at.y, at.width, at.height = int(x), int(y), 1, 1
        popover.set_pointing_to(at)
        popover.popup()
    click.connect("pressed", show)
    face.add_controller(click)
    window.present()
app = Gtk.Application(application_id="soul.test.menus")
app.connect("activate", up)
app.run()
''')
own = os.path.expanduser("~/.config/soul/rules.py")
os.makedirs(os.path.dirname(own), exist_ok=True)
with open(own, "w", encoding="utf-8") as rules:        # the door has no right button
    rules.write("""import sys
from soul_rules import *
def right(soul):
    for down in 1, 0:
        sys.modules["__main__"].core.soul_button(0x111, down)
MENU.append(("right", right))
""")
failed = []


def check(what, ready, seconds=4):
    good = wait(ready, seconds)
    print("PASS" if good else "FAIL", what, flush=True)
    if not good:
        failed.append(what)
    return good


def viewer(*words):
    subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), "viewer.py"), *words], check=True,
                   stdout=subprocess.DEVNULL)


def popups(since):
    """What the program was told about its popups: each one's newest box, seen from what it hangs on."""
    with open(SAID, encoding="utf-8", errors="replace") as f:
        f.seek(since)
        told = re.findall(r"xdg_popup[#@](\d+)\.configure\((-?\d+), (-?\d+), (\d+), (\d+)\)", f.read())
    return [list(map(int, box)) for box in {n: box for n, *box in told}.values()]


def inside(box, room):
    return (box[0] >= room[0] and box[1] >= room[1] and box[0] + box[2] <= room[0] + room[2]
            and box[1] + box[3] <= room[1] + room[3])


def chosen():
    return os.path.getsize(CHOSEN) if os.path.exists(CHOSEN) else 0


def right_click(where, x, y, room):
    """Open the menu there, then its submenu, and choose the submenu's last row."""
    window = soul.ask("windows")[0]
    left, top = window["box"][0], window["box"][1]
    if window["bar"] and window["mode"] != "fullscreen":
        top += 28
    since, before = os.path.getsize(SAID), chosen()
    soul.ask("point", x=x, y=y)
    time.sleep(0.2)
    soul.ask("menu", id=0)
    if not check(f"{where}: a menu", lambda: len(popups(since)) == 1):
        return
    a, b, w, h = popups(since)[0]
    menu = [left + a, top + b, w, h]
    check(f"{where}: all of it is there", lambda: inside(menu, room), 0.1)
    time.sleep(0.3)
    soul.ask("point", x=menu[0] + 50, y=menu[1] + 20)
    time.sleep(0.1)
    soul.ask("point", x=menu[0] + 54, y=menu[1] + 22)
    if check(f"{where}: its submenu", lambda: len(popups(since)) == 2):
        a, b, w, h = popups(since)[1]
        sub = [menu[0] + a, menu[1] + b, w, h]
        check(f"{where}: all of that too", lambda: inside(sub, room), 0.1)
        if inside(menu, room) and inside(sub, room):
            time.sleep(0.4)
            soul.shot("menu-" + where.replace(" ", "-").replace(",", ""))
            soul.ask("point", x=sub[0] + 40, y=sub[1] + sub[3] - 20)
            time.sleep(0.2)
            soul.ask("press")
            soul.ask("release")
            check(f"{where}: its last row can be clicked", lambda: chosen() == before + 1)
    print("     menu", menu, "in", room, flush=True)
    soul.ask("key", x=1)
    soul.ask("key", x=1)
    time.sleep(0.4)


soul = Soul("menus", "desktop")
viewer("create_output")
wait(lambda: soul.ask("usable")[1] > 0 and soul.ask("usable")[3] < 690 and len(soul.ask("monitors")) == 2, 12)
second = next(m for m in soul.ask("monitors") if not m["main"])
soul.ask("monitors", name=second["name"], place="left")
wait(lambda: soul.ask("usable")[0] == 1280)
main, left = soul.ask("usable"), [0, 0, 1280, 720]
soul.ask("launch", command=f"WAYLAND_DEBUG=1 {sys.executable} {PROGRAM} 2>{SAID}")
wait(lambda: soul.ask("windows"), 20)
time.sleep(1)
mine = soul.ask("windows")[0]["id"]
for name, room in ("main", main), ("left", left):
    soul.ask("tile", id=mine, place="normal")
    soul.ask("move", id=mine, x=room[0] + 100, y=room[1] + 60)
    soul.ask("maximize", id=mine)
    check(f"it fills the {name} monitor", lambda r=room: soul.ask("windows")[0]["box"] == r)
    time.sleep(0.5)
    x, y, w, h = room
    for corner, px, py in (("top left", x + 6, y + 34), ("top right", x + w - 6, y + 34),
                           ("bottom left", x + 6, y + h - 6), ("bottom right", x + w - 6, y + h - 6)):
        right_click(f"{name}, {corner}", px, py, room)
    soul.ask("maximize", id=mine)
soul.ask("tile", id=mine, place="normal")
soul.ask("move", id=mine, x=900, y=300)
wait(lambda: soul.ask("windows")[0]["box"][:2] == [900, 300])
time.sleep(0.5)
right_click("over both, clicked on the left", 1270, 600, left)
right_click("over both, clicked on the main", 1290, 600, main)
soul.ask("move", id=mine, x=main[0] + 100, y=main[1] + 60)
soul.ask("fullscreen", id=mine)
screen = next(m["box"] for m in soul.ask("monitors") if m["main"])
check("full screen", lambda: soul.ask("windows")[0]["box"] == screen)
time.sleep(0.5)
right_click("full screen, bottom right", screen[0] + 1270, 712, screen)
soul.end()
os.remove(own)
with open(soul.log, encoding="utf-8", errors="replace") as f:
    log = f.read()
clean = "Traceback" not in log
print("PASS" if clean else "FAIL", "no error in the log")
print(len(failed) + (not clean), "failed")
if not clean:
    print(log[-3500:])
sys.exit(bool(failed) or not clean)

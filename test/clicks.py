"""Every button of Soul, clicked as a person does, in a Soul in a window of an invisible outer Soul: its title bar, the
dock, the menu bar, the circle, the overview, the inspector, the themes. care.py has the rest.
  python3 test/clicks.py SOUL_COMMAND [PICTURE_FOLDER]      exit 1 when one check fails"""
import os
import shutil
import subprocess
import sys
import time

from hands import DARK, GREY, bar_buttons, bar_menu, circle, circle_menu, crosses, dots, pick, rows, still, tiles, wait
from pair import app, check, end, inner, keys, outer, state, terminal


def host():
    return outer.ask("windows")[0]


check("Soul opens as one window", lambda: len(outer.ask("windows")) == 1)
check("the dock keeps its space at the bottom", lambda: inner.ask("usable")[3] == 600 - inner.ask("usable")[1] - 64)
check("its title bar has four buttons", lambda: len(bar_buttons(inner)) == 4)
inner.shot("title-bar")
buttons = bar_buttons(inner)
if len(buttons) == 4:
    small, big, full, quit_ = buttons

    def outside(place):         # a click in the outer Soul, on the inner one's window
        x, y = host()["box"][:2]
        outer.ask("point", x=x + place[0] - 40, y=y + place[1])      # a hand moves before it clicks
        time.sleep(0.1)
        outer.ask("point", x=x + place[0], y=y + place[1])
        time.sleep(0.1)
        outer.click(x + place[0], y + place[1])

    def fits():                 # Soul has drawn itself as large as its window is now
        wait(lambda: list(inner.picture()[1:]) == host()["box"][2:])
        still(inner)

    normal = host()["box"][2:]
    outside(big)
    check("the bar's maximize button", lambda: host()["mode"] == "maximized")
    check("Soul's screen grows with its window", lambda: inner.ask("usable")[2] == host()["box"][2])
    outside(bar_buttons(inner)[1])
    check("and back to the old size", lambda: host()["mode"] == "normal" and host()["box"][2:] == normal)
    fits()
    outside(bar_buttons(inner)[2])
    check("the bar's full screen button", lambda: host()["mode"] == "fullscreen")
    fits()
    check("full screen hides the title bar", lambda: inner.ask("usable")[1] < 30)
    inner.shot("full-screen")
    controls = circle_menu(inner, 16)
    inner.shot("menu-full-screen")
    pick(inner, controls, 2)
    check("the circle leaves full screen", lambda: host()["mode"] == "normal")
    wait(lambda: len(bar_buttons(inner)) == 4)
    outside(bar_buttons(inner)[0])
    check("the bar's minimize button", lambda: host()["minimized"])
    outer.ask("focus", id=host()["id"])

    x, y = host()["box"][:2]
    outer.ask("point", x=x + 300, y=y + 14)
    outer.ask("press")
    for step in range(1, 8):
        outer.ask("point", x=x + 300 - 5 * step, y=y + 14 + 5 * step)
        time.sleep(0.05)
    outer.ask("release")
    check("the bar moves the window", lambda: host()["box"][0] < x and host()["box"][1] > y)

places = len(tiles(inner))
check("the dock has your apps, and no dot yet", lambda: places > 0 and not dots(inner))
inner.ask("terminal")
check("an app opens", lambda: len(inner.ask("windows")) == 1, 10)
check("a dot in the dock says that it runs", lambda: len(dots(inner)) == 1)
if shutil.which("foot"):            # an app without a place in the dock
    inner.ask("launch", command="foot --app-id=other")
check("an app without a place there stands on the right", lambda: len(tiles(inner)) == places + 1)
inner.shot("dock")
if len(inner.ask("windows")) == 2:
    inner.ask("close", id=inner.ask("windows")[-1]["id"])
    check("and goes when it is closed", lambda: len(tiles(inner)) == places)
still(inner)
if app()["mode"] == "maximized":        # too big for this small Soul, so it filled it
    inner.ask("maximize", id=app()["id"])

for number, what, now in ((1, "maximize", "maximized"), (1, "back to normal", "normal"),
                          (2, "full screen", "fullscreen")):
    choices = bar_menu(inner, 1, 4)
    if now == "maximized":
        inner.shot("menu-app")
    pick(inner, choices, number)
    check(f"the menu bar, for the app: {what}", lambda now=now: app()["mode"] == now)
still(inner)
pick(inner, circle_menu(inner, 17), 0)
check("the circle leaves the app's full screen", lambda: app()["mode"] == "normal")
terminal()


def lit(beside):
    """Which of the menu's rows are lit, seen where they have no words."""
    pixel = inner.picture()[0]
    return [i for i, (x, y) in enumerate(menu) if pixel(x + beside, y) == DARK]


menu = circle_menu(inner, 16)
inner.ask("point", x=menu[1][0], y=menu[1][1])
check("the pointer lights a row of the circle's menu, only that one", lambda: lit(20) == [1])
keys("-k Down")
check("a key goes on from there", lambda: lit(20) == [2])
inner.ask("point", x=menu[1][0] + 3, y=menu[1][1])
check("and the pointer takes it back when it moves", lambda: lit(20) == [1])
inner.shot("menu-circle-one-row")
keys("-k Escape")
menu = bar_menu(inner, 0, 4)
inner.ask("point", x=menu[2][0], y=menu[2][1])
check("so it is in a menu of the bar", lambda: lit(-40) == [2])
keys("-k Down")
check("a key goes on from there too", lambda: lit(-40) == [3])
keys("-k Escape")
check("Escape closes it", lambda: not lit(-40))
menu = bar_menu(inner, 0, 4)
pick(inner, menu, 3)
inner.shot("log-out")
check("Log out asks first", lambda: len(inner.ask("windows")) == 2 and inner.process.poll() is None)
inner.click(500, 300)


def active():
    return [w["id"] for w in inner.ask("windows") if w["focused"]]


before = active()
inner.click(*dots(inner)[0][:2])
check("a click in the dock brings the other window to the front", lambda: active() and active() != before)

ids = sorted(w["id"] for w in inner.ask("windows"))
inner.click(*tiles(inner)[0][:2])
check("the dock's first button opens the overview", lambda: state()["overview"])
inner.shot("overview")
_, top, wide, high = inner.ask("usable")
inner.click(wide // 4, top + high // 2)
check("a click on a picture brings its window", lambda: active() == ids[:1] and not state()["overview"])
keys("-k Super_L")
check("the Super key alone opens the overview", lambda: state()["overview"])
keys("-k Right", "-k Return")
check("an arrow and Enter choose a window", lambda: active() == ids[1:] and not state()["overview"])
keys("-k Super_L")
inner.click(5, top + 5)
check("a click beside the pictures closes it", lambda: not state()["overview"] and active() == ids[1:])
outer.ask("key", x=125)
check("without the grab, the desktop outside takes Super", lambda: state(outer)["overview"] and not state()["overview"])
outer.ask("key", x=1)
pick(inner, circle_menu(inner, 16), 3)
check("the circle takes all keys", lambda: state()["grab"])
outer.ask("key", x=125)
check("then Super comes to Soul", lambda: state()["overview"] and not state(outer)["overview"])
if state()["overview"]:
    inner.ask("overview")
inner.ask("grab")
check("and it gives them back", lambda: not state()["grab"])

# the inspector
pick(inner, circle_menu(inner, 16), 11)
check("the circle opens the inspector", lambda: state()["inspect"])
top = inner.ask("usable")[1]


def panel():
    """Its first line is green, or orange when something is wrong."""
    return inner.picture()[0](20, top + 20) in ((0x2E, 0x6B, 0x46), (0xA3, 0x5A, 0x00))


check("it is on the screen", panel)
time.sleep(1.2)         # its numbers come once in a second
inner.shot("inspector")
x, y, w, h = app(-1)["box"]
inner.ask("point", x=x + w // 2, y=y + h // 2)
check("it knows the window under the pointer", lambda: inner.ask("under")["window"] == app(-1)["id"])
check("and puts a frame around it", lambda: max(abs(a - b) for a, b in zip(
    inner.picture()[0](x + w - 1, y + h // 2), (255, 158, 26), strict=True)) < 4)
inner.ask("point", x=60, y=top + 60)
check("clicks go through it", lambda: inner.ask("under")["part"] != "soul-inspector")


def counted():
    """The pictures drawn, and how often the window that is typed into had something new."""
    now = inner.ask("stats")
    return now["frames"], next(w["updates"] for w in now["windows"] if w["id"] == app(-1)["id"])


before = counted()
keys("counted")
check("it counts what is drawn, and for which window",
      lambda: all(now > then for now, then in zip(counted(), before, strict=True)))
keys("-M logo -k i -m logo")
check("Super+I closes it", lambda: not state()["inspect"] and not panel()
      and subprocess.run(["pgrep", "-f", "/inspector[.]py"], capture_output=True).returncode == 1)

# the red icon while something records the screen
def sign():
    """Is there red at the far right of the bar?"""
    pixel, width, _ = inner.picture()
    y = inner.ask("usable")[1] - 14
    return any(pixel(x, y) == (0xE6, 0x1E, 0x1E) for x in range(width - 32, width))


check("many single pictures are no recording", lambda: not state()["watched"] and not sign())
watcher = os.path.join(os.path.dirname(os.path.abspath(__file__)), "watcher.py")
for kind in ("old", "new"):
    recorder = subprocess.Popen([sys.executable, watcher, kind], env=os.environ | {"WAYLAND_DISPLAY": inner.display()})
    check(f"a recorder lights the red icon ({kind} protocol)",
          lambda: list(state()["watched"].values()) == [["screen"]] and sign())
    inner.shot(f"watched-{kind}")
    recorder.kill()
    recorder.wait()
    check("and it goes out after it", lambda: not state()["watched"] and not sign())

# beside the dock's tiles a click goes through
def part(x):
    inner.ask("point", x=x, y=590)
    return inner.ask("under")["part"]


first_tile, last_tile = tiles(inner)[0][0], tiles(inner)[-1][0]
check("the dock takes clicks on its tiles", lambda: part(first_tile) == part(last_tile) == "soul-dock")
check("and none beside them", lambda: "soul-dock" not in [
    part(x) for x in (20, first_tile - 40, last_tile + 40, 980)])

# the dock's size and side, from the circle: three small buttons in a row, and the menu stays open
menu = circle_menu(inner, 16)
right = circle(inner)[0]


def choose(row, number):
    if menu:
        inner.click(right - 87 + 34 * number, menu[row][1])


whole = inner.ask("usable")
choose(5, 0)
check("the circle makes the dock small", lambda: inner.ask("usable")[3] == whole[3] + 16)
choose(5, 2)
check("and large, without opening the menu again", lambda: inner.ask("usable")[3] == whole[3] - 20)
choose(5, 1)


def top():
    """The brightness of the bar, where it has no words."""
    return max(inner.picture()[0](500, inner.ask("usable")[1] - 14))


choose(7, 2)
check("the moon: a dark look", lambda: inner.ask("dock")["light"] == "dark" and top() < 0x60)
inner.shot("dark")
choose(7, 1)
check("the sun: light again", lambda: inner.ask("dock")["light"] == "light" and top() > 0xA0)
plain = [inner.picture()[0](x, y) for x, y in ((500, 100), (500, 590), (700, whole[1] - 14))]
choose(8, 2)
check("night vision: less green, half the blue", lambda: [inner.picture()[0](x, y) for x, y in (
    (500, 100), (500, 590), (700, whole[1] - 14))] == [(r, g * 3 // 4, b // 2) for r, g, b in plain])
inner.shot("night")
choose(8, 1)
check("and all colours again", lambda: inner.ask("dock")["night"] == "off" and inner.picture()[0](500, 100) == plain[0])


def clock_wide():
    """How much of the bar the date and the time need."""
    pixel, width, _ = inner.picture()
    high = range(whole[1] - 20, whole[1] - 6)
    return width - min((x for x in range(500, width) if any(max(pixel(x, y)) < 0x50 for y in high)), default=width)


small = clock_wide()
choose(9, 2)
check("large text: in Soul's own parts at once", lambda: small and clock_wide() >= small * 1.3)
check("and where other programs look for it", lambda: inner.ask("dock")["text"] == "large" and subprocess.run(
    ["dconf", "read", "/org/gnome/desktop/interface/text-scaling-factor"],
    capture_output=True, text=True, encoding="utf-8").stdout.strip() == "1.5")
inner.shot("text-large")
inner.ask("dock", text="small")
check("and small again", lambda: clock_wide() == small)
inner.click(300, 500)
menu = circle_menu(inner, 16)
choose(6, 0)
check("it puts the dock at the left", lambda: inner.ask("usable") == [64, whole[1], whole[2] - 64, whole[3] + 64])
middle = whole[1] + (600 - whole[1]) // 2
inner.ask("point", x=30, y=middle)
check("where it takes clicks", lambda: inner.ask("under")["part"] == "soul-dock")
inner.ask("point", x=30, y=whole[1] + 20)
check("and only on its tiles", lambda: inner.ask("under")["part"] != "soul-dock")
check("a maximized window makes room", lambda: app(-1)["mode"] != "maximized" or app(-1)["box"][0] == 64)
inner.shot("dock-left")
inner.click(300, 500)
inner.ask("dock", side="right")
check("at the right too", lambda: inner.ask("usable") == [0, whole[1], whole[2] - 64, whole[3] + 64])
inner.ask("dock", side="bottom")
check("and back", lambda: inner.ask("usable") == whole and inner.ask("dock")["side"] == "bottom")


def colours():
    """Of the menu bar, and of the backdrop beside the dock."""
    pixel, _, height = inner.picture()
    return pixel(500, inner.ask("usable")[1] - 14), pixel(20, height - 20)


def near(one, other):
    """The same colour, or a shade beside it: GTK's versions draw a gradient a little differently."""
    return all(abs(a - b) <= 4 for a, b in zip(one, other, strict=True))


before = colours()
menu = circle_menu(inner, 16)
if menu:
    inner.click(*menu[10])         # the row "Theme": the list of them comes in the menu's place
    still(inner)
inner.shot("themes-list")
pixel, _, height = inner.picture()     # the heading and the chosen row, Soul, are dark; DOS is the third one below them
dark = [y for y in range(inner.ask("usable")[1], height) if pixel(right - 30, y) == DARK]
below = next((y for y in range(dark[0], height) if pixel(right - 30, y) == GREY), 0) if dark else 0
check("the row Theme brings the list of them", lambda: below)
if below:
    inner.click(right - 30, below + (below - dark[0]) * 5 // 4)
check("a click in the circle's list of themes brings DOS",
      lambda: inner.ask("dock")["theme"] == "dos" and colours() == ((0xAA, 0xAA, 0xAA), (0, 0, 0xAA)))
inner.shot("theme-dos")
keys("-k Down", "-k Return")            # not a click: with DOS's font the rows are at other places
check("the list stays open for the next one", lambda: inner.ask("dock")["theme"] == "win31")
keys(*["-k Down"] * 10, "-k Return")
check("the keys go over the line to the next group", lambda: inner.ask("dock")["theme"] == "motif")
keys(*["-k Down"] * 3, "-k Return")
check("and on to the last one, for which the list scrolls", lambda: inner.ask("dock")["theme"] == "wmaker")
inner.click(300, 500)
for name, bar, back in (("win31", (255, 255, 255), (0x9C, 0x9C, 0x9C)), ("win95", (0xC0, 0xC0, 0xC0), (0, 0x80, 0x80)),
                        ("win2000", (0xD4, 0xD0, 0xC8), (0x3A, 0x6E, 0xA5)), ("winxp", None, None),
                        ("win98", (0xC0, 0xC0, 0xC0), (0x3A, 0x6E, 0xA5)), ("vista", (6, 9, 10), None),
                        ("win8", (0x18, 0, 0x52), None), ("win7", None, None),
                        ("win10", (0x10, 0x10, 0x10), None), ("win11", None, None),
                        ("next", (0xAA, 0xAA, 0xAA), (0x55, 0x55, 0x55)), ("mac", None, None),
                        ("gnome", (0, 0, 0), (0x3B, 0x6D, 0x9C)), ("wmaker", None, (0x50, 0x50, 0x75)),
                        ("motif", (0xC4, 0xC4, 0xC4), (0x2F, 0x4F, 0x4F)),
                        ("solaris", (0xAE, 0xB2, 0xC3), (0x4D, 0x70, 0x88))):
    inner.ask("dock", theme=name)
    check(f"the theme {name}", lambda bar=bar, back=back: (near(colours()[0], bar) if bar else back or
          colours()[0][2] > 0xA0) and (not back or colours()[1] == back))
inner.shot("theme-solaris")
inner.ask("dock", theme="soul")
check("and Soul's own theme is back as it was", lambda: colours() == before and inner.ask("usable") == whole)

# the overview's close buttons, on windows of their own; the last one says no, as an app that asks to save first
there = len(inner.ask("windows"))


def newest():
    """The close button of the last picture: the right one in the lowest row."""
    _, y, _, h = inner.ask("usable")
    return max(crosses(inner), key=lambda at: (at[1] > y + h // 2, at[0]))


NO = ("import gi; gi.require_version('Gtk', '4.0'); from gi.repository import Gtk, GLib; w = Gtk.Window(title='no');"
      " w.connect('close-request', lambda _: True); w.present(); GLib.MainLoop().run()")
inner.ask("launch", command="foot")
wait(lambda: len(inner.ask("windows")) == there + 1, 10)
inner.ask("launch", command="foot --window-size-pixels=800x900")
check("a window too high for the screen fills it",
      lambda: len(inner.ask("windows")) == there + 2 and app(-1)["mode"] == "maximized", 10)
still(inner)
inner.ask("maximize", id=app(-1)["id"])
check("back to normal, its title bar is below the menu bar",
      lambda: app(-1)["mode"] == "normal" and app(-1)["box"][1] == inner.ask("usable")[1])
still(inner)
inner.ask("overview")
check("each picture has a close button", lambda: len(crosses(inner)) == there + 2)
inner.shot("overview-close")
inner.click(*newest())
check("it closes the window, and the overview stays",
      lambda: len(inner.ask("windows")) == there + 1 and state()["overview"] and len(crosses(inner)) == there + 1)
time.sleep(1.2)         # it could close by itself, a little later
check("also later", lambda: state()["overview"])
keys("-k Delete")
check("the Delete key closes the one with the frame",
      lambda: len(inner.ask("windows")) == there and state()["overview"])
still(inner)
inner.ask("overview")
inner.ask("launch", command=f'/usr/bin/python3 -c "{NO}"')
wait(lambda: any(w["title"] == "no" for w in inner.ask("windows")), 10)
still(inner)
inner.ask("overview")
wait(lambda: len(crosses(inner)) == there + 1)
still(inner)
inner.click(*newest())
check("an app that does not close is shown instead",
      lambda: not state()["overview"] and next(w for w in inner.ask("windows") if w["focused"])["title"] == "no")
subprocess.run(["pkill", "-f", "title='no'"], check=False)
check("and goes", lambda: len(inner.ask("windows")) == there)
pick(inner, bar_menu(inner, 1, 4), 3)
check("the menu bar closes the app", lambda: len(inner.ask("windows")) == 1)

pick(inner, circle_menu(inner, 16), 15)
inner.shot("circle-hidden")
check("the circle can be hidden", lambda: not circle_menu(inner, 16, seconds=1))
hidden = circle_menu(inner, 16, by_key=True)
check("and its menu still opens by key", lambda: len(hidden) == 16)
check("at once in its place, below the circle", lambda: hidden[0][1] > circle(inner)[1] + 22)
pick(inner, hidden, 15)
inner.click(*circle(inner), times=2)        # a double click once left a dead menu on the screen for good
inner.click(300, 300)
check("after a double click no menu stays", lambda: len(circle_menu(inner, 16)) == 16)

keys("-k Escape")
check("Escape closes it", lambda: not rows(inner, circle(inner)[0] + 16, 8))
keys("-M ctrl -M alt -k 0 -m alt -m ctrl", "-k Down", "-k Return")
check("Ctrl+Alt+0, Down, Enter: maximize Soul", lambda: host()["mode"] == "maximized")
fits()
x, y = bar_buttons(inner)[3]
outside((x, y))
check("the bar's last button ends Soul", lambda: inner.process.poll() is not None)
end()

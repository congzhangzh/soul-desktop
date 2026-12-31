"""Every button of Soul, clicked as a person does: Soul in a window of an invisible outer Soul.
  python3 test/clicks.py SOUL_COMMAND [PICTURE_FOLDER]      exit 1 when one check fails"""
import glob
import os
import shutil
import subprocess
import sys
import time

from hands import (DARK, GREY, RUN, Soul, bar_buttons, bar_menu, circle, circle_menu, crosses, dots, pick, rows, tiles,
                   wait)

failed = []


def check(what, ready, seconds=5):
    good = wait(ready, seconds)
    print("PASS" if good else "FAIL", what, flush=True)
    if not good:
        failed.append(what)


programs = os.path.expanduser("~/.local/share/applications")
os.makedirs(programs, exist_ok=True)
with open(f"{programs}/kept.desktop", "w", encoding="utf-8") as own:
    own.write("[Desktop Entry]\nType=Application\nName=Kept\nExec=foot --app-id=kept\nIcon=utilities-terminal\n")
with open(f"{programs}/broken.desktop", "w", encoding="utf-8") as own:
    own.write("nothing that a program could read\n")
outer = Soul("clicks-outer", "headless")
inner = Soul("clicks-inner", "run", outer)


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

    normal = host()["box"][2:]
    outside(big)
    check("the bar's maximize button", lambda: host()["mode"] == "maximized")
    check("Soul's screen grows with its window", lambda: inner.ask("usable")[2] == host()["box"][2])
    outside(bar_buttons(inner)[1])
    check("and back to the old size", lambda: host()["mode"] == "normal" and host()["box"][2:] == normal)
    time.sleep(0.5)
    outside(bar_buttons(inner)[2])
    check("the bar's full screen button", lambda: host()["mode"] == "fullscreen")
    time.sleep(0.5)
    check("full screen hides the title bar", lambda: inner.ask("usable")[1] < 30)
    inner.shot("full-screen")
    controls = circle_menu(inner, 13)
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
    wait(lambda: len(inner.ask("windows")) == 2, 10)
    time.sleep(0.5)
check("an app without a place there stands on the right", lambda: len(tiles(inner)) == places + 1)
inner.shot("dock")
if len(inner.ask("windows")) == 2:
    inner.ask("close", id=inner.ask("windows")[-1]["id"])
    check("and goes when it is closed", lambda: len(tiles(inner)) == places)
time.sleep(1)


def app(which=0):
    return inner.ask("windows")[which]


if app()["mode"] == "maximized":        # too big for this small Soul, so it filled it
    inner.ask("maximize", id=app()["id"])

for number, what, now in ((1, "maximize", "maximized"), (1, "back to normal", "normal"),
                          (2, "full screen", "fullscreen")):
    choices = bar_menu(inner, 1, 4)
    if now == "maximized":
        inner.shot("menu-app")
    pick(inner, choices, number)
    check(f"the menu bar, for the app: {what}", lambda now=now: app()["mode"] == now)
time.sleep(0.5)
pick(inner, circle_menu(inner, 14), 0)
check("the circle leaves the app's full screen", lambda: app()["mode"] == "normal")
time.sleep(0.5)
inner.ask("terminal")
wait(lambda: len(inner.ask("windows")) == 2, 10)
time.sleep(0.5)


def lit(beside):
    """Which of the menu's rows are lit, seen where they have no words."""
    pixel = inner.picture()[0]
    return [i for i, (x, y) in enumerate(menu) if pixel(x + beside, y) == DARK]


menu = circle_menu(inner, 13)
inner.ask("point", x=menu[1][0], y=menu[1][1])
check("the pointer lights a row of the circle's menu, only that one", lambda: lit(20) == [1])
subprocess.run(["wtype", "-k", "Down"], env=os.environ | {"WAYLAND_DISPLAY": inner.display()}, check=True)
check("a key goes on from there", lambda: lit(20) == [2])
inner.ask("point", x=menu[1][0] + 3, y=menu[1][1])
check("and the pointer takes it back when it moves", lambda: lit(20) == [1])
inner.shot("menu-circle-one-row")
subprocess.run(["wtype", "-k", "Escape"], env=os.environ | {"WAYLAND_DISPLAY": inner.display()}, check=True)
time.sleep(0.5)
menu = bar_menu(inner, 0, 4)
inner.ask("point", x=menu[2][0], y=menu[2][1])
check("so it is in a menu of the bar", lambda: lit(-40) == [2])
subprocess.run(["wtype", "-k", "Down"], env=os.environ | {"WAYLAND_DISPLAY": inner.display()}, check=True)
check("a key goes on from there too", lambda: lit(-40) == [3])
subprocess.run(["wtype", "-k", "Escape"], env=os.environ | {"WAYLAND_DISPLAY": inner.display()}, check=True)
check("Escape closes it", lambda: not lit(-40))
menu = bar_menu(inner, 0, 4)
pick(inner, menu, 3)
inner.shot("log-out")
check("Log out asks first", lambda: len(inner.ask("windows")) == 2 and inner.process.poll() is None)
inner.click(500, 300)
time.sleep(1)


def active():
    return [w["id"] for w in inner.ask("windows") if w["focused"]]


before = active()
inner.click(*dots(inner)[0][:2])
check("a click in the dock brings the other window to the front", lambda: active() and active() != before)


def state(soul=inner):
    return soul.ask("state")


def unread():
    with open(f"{inner.state}/unread", encoding="utf-8") as f:
        return f.read()


def keys(*names):
    env = os.environ | {"WAYLAND_DISPLAY": inner.display()}
    for name in names:
        subprocess.run(["wtype", *name.split()], env=env, check=True)
        time.sleep(0.3)


time.sleep(0.3)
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
pick(inner, circle_menu(inner, 13), 3)
check("the circle takes all keys", lambda: state()["grab"])
outer.ask("key", x=125)
check("then Super comes to Soul", lambda: state()["overview"] and not state(outer)["overview"])
if state()["overview"]:
    inner.ask("overview")
inner.ask("grab")
check("and it gives them back", lambda: not state()["grab"])

# the inspector
pick(inner, circle_menu(inner, 13), 8)
check("the circle opens the inspector", lambda: state()["inspect"])
top = inner.ask("usable")[1]


def panel():
    """Its first line is green, or orange when something is wrong."""
    return inner.picture()[0](20, top + 20) in ((0x2E, 0x6B, 0x46), (0xA3, 0x5A, 0x00))


check("it is on the screen", panel)
time.sleep(1.2)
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
menu = circle_menu(inner, 13)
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


before = colours()
menu = circle_menu(inner, 13)
if menu:
    inner.click(*menu[7])          # the row "Theme": the list of them comes in the menu's place
    time.sleep(0.7)
    menu = rows(inner, right + 22 - 6, 13)[1:]
check("the row Theme brings a list of twelve", lambda: len(menu) == 12)
inner.shot("themes-list")
if menu:
    inner.click(*menu[3])
check("a click in the circle's list of themes brings DOS",
      lambda: inner.ask("dock")["theme"] == "dos" and colours() == ((0xAA, 0xAA, 0xAA), (0, 0, 0xAA)))
inner.shot("theme-dos")
keys("-k Down", "-k Return")            # not a click: with DOS's font the rows are at other places
check("the list stays open for the next one", lambda: inner.ask("dock")["theme"] == "win31")
keys(*["-k Down"] * 4, "-k Return")
check("the keys go over the line to the next group", lambda: inner.ask("dock")["theme"] == "motif")
inner.click(300, 500)
for name, bar, back in (("win31", (255, 255, 255), (0x9C, 0x9C, 0x9C)), ("win95", (0xC0, 0xC0, 0xC0), (0, 0x80, 0x80)),
                        ("win2000", (0xD4, 0xD0, 0xC8), (0x3A, 0x6E, 0xA5)), ("winxp", None, None),
                        ("next", (0xAA, 0xAA, 0xAA), (0x55, 0x55, 0x55)), ("mac", None, None),
                        ("gnome", (0, 0, 0), (0x3B, 0x6D, 0x9C)), ("wmaker", None, (0x50, 0x50, 0x75)),
                        ("motif", (0xC4, 0xC4, 0xC4), (0x2F, 0x4F, 0x4F)),
                        ("solaris", (0xAE, 0xB2, 0xC3), (0x4D, 0x70, 0x88))):
    inner.ask("dock", theme=name)
    check(f"the theme {name}", lambda bar=bar, back=back: colours() == (bar, back) if bar else
          colours()[1] == back if back else colours()[0][2] > 0xA0)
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
time.sleep(0.5)
inner.ask("maximize", id=app(-1)["id"])
check("back to normal, its title bar is below the menu bar",
      lambda: app(-1)["mode"] == "normal" and app(-1)["box"][1] == inner.ask("usable")[1])
time.sleep(0.5)
inner.ask("overview")
time.sleep(0.5)
check("each picture has a close button", lambda: len(crosses(inner)) == there + 2)
inner.shot("overview-close")
inner.click(*newest())
check("it closes the window, and the overview stays",
      lambda: len(inner.ask("windows")) == there + 1 and state()["overview"] and len(crosses(inner)) == there + 1)
time.sleep(1.2)
check("also later", lambda: state()["overview"])
keys("-k Delete")
check("the Delete key closes the one with the frame",
      lambda: len(inner.ask("windows")) == there and state()["overview"])
time.sleep(1.2)
inner.ask("overview")
inner.ask("launch", command=f'/usr/bin/python3 -c "{NO}"')
wait(lambda: any(w["title"] == "no" for w in inner.ask("windows")), 10)
time.sleep(0.5)
inner.ask("overview")
time.sleep(0.5)
inner.click(*newest())
check("an app that does not close is shown instead",
      lambda: not state()["overview"] and next(w for w in inner.ask("windows") if w["focused"])["title"] == "no")
subprocess.run(["pkill", "-f", "title='no'"], check=False)
check("and goes", lambda: len(inner.ask("windows")) == there)

password = os.environ.get("SOUL_TEST_PASSWORD")
if password:            # only where the user is made for this test: never try passwords on a real account
    inner.ask("lock")
    check("the lock hides everything", lambda: state()["locked"] and not tiles(inner))
    wait(lambda: subprocess.run(["pgrep", "-f", "/lock[.]py"], capture_output=True).returncode == 0)
    time.sleep(1.5)
    inner.shot("lock")
    keys("touch", "-k space", "typed", "-k Return", "-k Super_L")
    time.sleep(4)
    inner.shot("lock-wrong")
    check("a wrong password does not open it, no key goes past it",
          lambda: state()["locked"] and not state()["overview"] and not os.path.exists(os.path.expanduser("~/typed")))
    subprocess.run(["pkill", "-f", "/lock[.]py"], check=True)
    time.sleep(2.5)
    check("without its program it stays locked", lambda: state()["locked"] and not tiles(inner))
    keys(password, "-k Return")
    check("the password opens it", lambda: not state()["locked"] and len(tiles(inner)) > 0, 8)
    inner.ask("preferences")
    mine = os.path.expanduser("~/.config/soul/rules.py")
    check("Preferences makes your own rules", lambda: os.path.exists(mine))
    with open(mine, "a", encoding="utf-8") as f:
        f.write("\nMENU.append(('Mine', lambda soul: None))\n")
    check("and Soul loads them when they are saved", lambda: inner.ask("menu") == ["Mine"])
    os.remove(mine)
    check("without them, Soul's own rules are back", lambda: inner.ask("menu") == [])

    def dock():
        """The process of the inner Soul's dock, and the folder its code is in."""
        for pid in filter(str.isdigit, os.listdir("/proc")):
            try:
                with open(f"/proc/{pid}/cmdline", encoding="utf-8") as f:
                    code = f.read().split("\0")[1:2]
                with open(f"/proc/{pid}/environ", encoding="utf-8") as f:
                    mine = f"SOUL_STATE={inner.state}" in f.read().split("\0")
            except OSError:
                continue
            if mine and code and code[0].endswith("/dock.py"):
                return pid, os.path.dirname(code[0])
        return None, None

    first, folder = dock()
    os.utime(f"{folder}/dock.py")
    check("a saved dock starts again", lambda: dock()[0] not in (None, first))
    time.sleep(2)       # until the new one knows how old its code is
    first = dock()[0]
    os.utime(f"{folder}/compositor.py")
    os.utime(f"{folder}/dock.py")
    time.sleep(2.5)
    check("but not with an older compositor", lambda: dock()[0] == first)
    menu = bar_menu(inner, 0, 5)
    inner.shot("new-version")
    check("then Soul's menu says that a new version waits", lambda: len(menu) == 5 and menu[4][1] - menu[0][1] > 100)
    inner.click(500, 400)

    # the doctor in the circle's menu
    with open(f"{folder}/doctor.py", encoding="utf-8") as f:
        doctor = f.read()

    def doctors():
        return subprocess.run(["pgrep", "-f", f"{folder}/doctor.py"], stdout=subprocess.DEVNULL).returncode == 0

    def is_well(picture, code=doctor):
        """Open its page; is a row lit, so one that copies a command?"""
        with open(f"{folder}/doctor.py", "w", encoding="utf-8") as f:
            f.write(code)
        pick(inner, circle_menu(inner, 13), 9)
        time.sleep(0.5)
        hangs = doctors()
        wait(lambda: not doctors(), 12 if code is not HANGS else 1)
        time.sleep(0.5)
        inner.shot(picture)
        pixel, _, height = inner.picture()
        x = circle(inner)[0] + 16
        dark = [y for y in range(inner.ask("usable")[1], height) if pixel(x, y) == DARK]
        return hangs, len(dark) > 45        # the heading alone, or with a lit row under it

    HANGS = "import time\ntime.sleep(60)\n"
    check("the doctor in the menu: something needs a look", lambda: is_well("doctor-look")[1], 0.1)
    keys("-k Return")
    time.sleep(0.4)
    inner.shot("doctor-copied")
    keys("-k Escape")
    check("Escape closes its page", lambda: not rows(inner, circle(inner)[0] + 16, 8))
    pasted, windows = f"{RUN}/pasted", len(inner.ask("windows"))
    inner.ask("launch", command=f"foot sh -c 'cat > {pasted}'")
    wait(lambda: len(inner.ask("windows")) > windows)
    time.sleep(1)
    keys("-M ctrl -M shift -k v -m shift -m ctrl", "-k Return")
    time.sleep(0.3)
    keys("-M ctrl -k d -m ctrl")
    check("Return copied its command", lambda: "sudo " in open(pasted, encoding="utf-8").read())
    check("and ran nothing", lambda: len(inner.ask("windows")) == windows)
    well = doctor.replace("\nmissing, menu", "\nHINTS = {'Keychain': lambda *_: ('open',)}\nmissing, menu")
    check("all is well: no row to copy", lambda: not is_well("doctor-well", well)[1], 0.1)
    keys("-k Escape")
    check("a doctor that hangs", lambda: is_well("doctor-hangs", HANGS)[0], 0.1)
    keys("-k Escape")
    check("leaves the menu usable, and ends with it", lambda: not doctors())
    with open(f"{folder}/doctor.py", "w", encoding="utf-8") as f:
        f.write(doctor)

    # new code in a Soul that runs
    def door(do):
        """The answer, or the error."""
        try:
            return inner.ask(do)
        except RuntimeError as e:
            return str(e)

    def save(text):
        with open(f"{folder}/compositor.py", "w", encoding="utf-8") as f:
            f.write(text)

    with open(f"{folder}/compositor.py", encoding="utf-8") as f:
        code = f.read()
    windows = [(w["id"], w["box"]) for w in inner.ask("windows")]
    own, said = inner.ask("state"), f"{inner.state}/say"
    with open(f"{inner.state}/pid", encoding="utf-8") as f:
        pid = f.read()
    save(code.replace("cannot do", "never heard of"))
    check("saved code waits", lambda: "cannot do" in door("nothing"))
    pick(inner, circle_menu(inner, 13), 10)
    check("the circle loads it", lambda: "never heard of" in door("nothing"))
    check("the windows are the same, in the same process", lambda: windows and inner.ask("state") == own
          and [(w["id"], w["box"]) for w in inner.ask("windows")] == windows and os.path.exists(f"/proc/{pid}"))
    check("Soul says so", lambda: os.path.exists(said) and "new code" in open(said, encoding="utf-8").read())
    time.sleep(0.5)
    inner.shot("reloaded")
    check("the saved dock follows now", lambda: dock()[0] not in (None, first), 8)
    save(code + "\n    this does not load\n")
    keys("-M logo -k r -m logo")
    check("code that does not load changes nothing", lambda: "never heard of" in door("nothing")
          and "compositor.py, line" in open(said, encoding="utf-8").read())
    save(code)
    keys("-M logo -k r -m logo")
    check("Super+R loads it when it is right again", lambda: "cannot do" in door("nothing"))
    keys("after")
    inner.ask("overview")
    check("and the new code gets the events", lambda: state()["overview"] and tiles(inner))
    keys("-k Escape")
    check("keys too", lambda: not state()["overview"])
    core = os.environ.get("SOUL_CORE") or next(f"{folder}/{n}" for n in ("core.c", "libsoul.so")
                                               if os.path.exists(f"{folder}/{n}"))
    then = os.stat(core)
    os.utime(core)
    check("a new core needs a new start", lambda: "log out" in door("reload"))
    os.utime(core, ns=(then.st_atime_ns, then.st_mtime_ns))
    check("Soul loads again", lambda: door("reload") == "ok")
    check("and its last error goes", lambda: unread() == "0", 12)
time.sleep(0.3)
pick(inner, bar_menu(inner, 1, 4), 3)
check("the menu bar closes the app", lambda: len(inner.ask("windows")) == 1)


def seen(right, color, from_bottom=None):
    """Is this colour there, so far from the right edge, just under the bar or so far from the bottom?"""
    pixel, width, height = inner.picture()
    return pixel(width - right, height - from_bottom if from_bottom else inner.ask("usable")[1] + 16) == color


PANEL = (0x8D, 0x8D, 0x98)
notify = os.path.join(os.path.dirname(os.path.abspath(__file__)), "notify.py")
inner.ask("launch", command=f"/usr/bin/python3 {notify} 'Build finished' 'All checks are green.' 2")     # 2: it stays
check("a message shows by itself", lambda: unread() == "1" and seen(72 + 330, GREY))
inner.shot("message")
width = inner.ask("usable")[2]
inner.click(width - 40, inner.ask("usable")[1] - 14)
check("a click on the clock opens the messages", lambda: unread() == "0" and seen(12, PANEL, 100))
inner.shot("messages")
inner.click(width - 200, inner.ask("usable")[1] + 80)
check("a click on a message is its answer", lambda: not seen(12, PANEL, 100) and not seen(72 + 330, GREY))



# the dock keeps what you put there
def kept():
    return inner.ask("dock").get("apps")


def away():
    """The name of the tile under the pointer hides a part of the dock."""
    inner.ask("point", x=300, y=300)
    time.sleep(0.6)


def tile_menu(number, *more):
    away()
    x, y, _ = tiles(inner)[number]
    inner.ask("click", x=x, y=y, side="right")
    time.sleep(0.6)
    if more:
        inner.shot(more[0])


for win in inner.ask("windows"):
    inner.ask("close", id=win["id"])
wait(lambda: not inner.ask("windows"))
time.sleep(0.5)
check("nobody chose apps yet: no list of them", lambda: kept() is None and len(tiles(inner)) == places)
inner.ask("launch", command="foot --app-id=unknown")
wait(lambda: len(tiles(inner)) == places + 1)
tile_menu(-1, "dock-unknown")
keys("-k Down", "-k Down", "-k Return")
check("a program that is not installed cannot be kept", lambda: kept() is None)
keys("-k Escape")
away()
inner.ask("close", id=app()["id"])
wait(lambda: len(tiles(inner)) == places)
inner.ask("launch", command="foot --app-id=kept")
wait(lambda: len(tiles(inner)) == places + 1)
time.sleep(0.5)
tile_menu(-1, "dock-keep")
keys("-k Down", "-k Down", "-k Return")
check("right click, Keep in the dock", lambda: (kept() or [])[-1:] == ["kept.desktop"] and len(kept()) == places)
away()
inner.shot("dock-kept")
check("its window belongs to that tile", lambda: len(tiles(inner)) == places + 1 and tiles(inner)[-1][2])
inner.ask("close", id=app()["id"])
check("and it stays when the window is gone", lambda: not inner.ask("windows")
      and len(tiles(inner)) == places + 1 and not tiles(inner)[-1][2])
inner.click(*tiles(inner)[-1][:2])
check("a click opens it", lambda: [w["app"] for w in inner.ask("windows")] == ["kept"])
away()
inner.ask("dock", theme="dos")
inner.ask("dock", theme="soul")
check("a new theme leaves the list alone", lambda: (kept() or [])[-1:] == ["kept.desktop"])
time.sleep(0.5)
saved = os.path.expanduser("~/.config/soul/dock.json")
with open(saved, encoding="utf-8") as own:
    text = own.read()
check("the list is in your own file", lambda: "kept.desktop" in text)
with open(saved, "w", encoding="utf-8") as own:
    own.write(text.replace('"kept.desktop"', '"gone.desktop", "broken.desktop", 5, "kept.desktop"'))


class Nested(Soul):
    """A Soul that the circle started, found by its folder."""
    def __init__(self, state):
        self.state = state
        wait(lambda: self.ask("windows") is not None)


def nested():
    found = set()
    for file in glob.glob(f"{RUN}/soul-nest*/pid"):
        with open(file, encoding="utf-8") as f:
            if os.path.exists(f"/proc/{f.read()}"):
                found.add(os.path.dirname(file))
    return found


def nest(soul):
    before = nested()
    pick(soul, circle_menu(soul, 13), 11)
    if not wait(lambda: nested() - before, 10):
        return None
    time.sleep(1.5)
    return Nested((nested() - before).pop())


apps = len(inner.ask("windows"))
first = nest(inner)
check("the circle starts a Soul inside this one", lambda: first and len(inner.ask("windows")) == apps + 1)
check("a new start has it too, and passes over what is gone or broken", lambda: len(tiles(first)) == places + 1)
first.shot("dock-new-start")
with open(saved, "w", encoding="utf-8") as own:
    own.write(text)
deeper = first and nest(first)
check("and that one a Soul inside itself", lambda: deeper and len(first.ask("windows")) == 1)
deepest = deeper and nest(deeper)
check("three levels deep too", lambda: deepest and len(deeper.ask("windows")) == 1)
for soul in filter(None, (deepest, deeper, first)):
    soul.ask("quit")
    time.sleep(0.5)
check("and they are gone again", lambda: len(inner.ask("windows")) == apps)
tile_menu(places, "dock-remove")
keys("-k Down", "-k Down", "-k Return")
away()
check("Remove from the dock: it moves behind the line", lambda: "kept.desktop" not in kept()
      and len(tiles(inner)) == places + 1)
inner.ask("close", id=app()["id"])
check("and goes with its window", lambda: len(tiles(inner)) == places)

pick(inner, circle_menu(inner, 13), 12)
time.sleep(0.4)
inner.shot("circle-hidden")
check("the circle can be hidden", lambda: not circle_menu(inner, 13))
hidden = circle_menu(inner, 13, by_key=True)
check("and its menu still opens by key", lambda: len(hidden) == 13)
pick(inner, hidden, 12)
inner.click(*circle(inner), times=2)        # a double click once left a dead menu on the screen for good
time.sleep(0.5)
inner.click(300, 300)
time.sleep(0.3)
check("after a double click no menu stays", lambda: len(circle_menu(inner, 13)) == 13)

keys("-k Escape")
check("Escape closes it", lambda: not rows(inner, circle(inner)[0] + 16, 8))
keys("-M ctrl -M alt -k 0 -m alt -m ctrl", "-k Down", "-k Return")
check("Ctrl+Alt+0, Down, Enter: maximize Soul", lambda: host()["mode"] == "maximized")
time.sleep(0.5)
x, y = bar_buttons(inner)[3]
outside((x, y))
check("the bar's last button ends Soul", lambda: inner.process.poll() is not None)

outer.end()
for name in ("clicks-outer/circle.log", "clicks-outer/dock.log", "clicks-inner/circle.log", "clicks-inner/dock.log",
             "clicks-inner/messages.log"):
    with open(f"{RUN}/soul-{name}", encoding="utf-8", errors="replace") as f:
        text = f.read()
    if "Traceback" in text:
        failed.append(name)
        print("FAIL no error in", name, "\n" + text[-1500:])
print(len(failed), "failed")
if failed:
    with open(inner.log, encoding="utf-8", errors="replace") as f:
        print(f.read()[-2500:])
sys.exit(bool(failed))

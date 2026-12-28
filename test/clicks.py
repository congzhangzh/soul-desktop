"""Every button of Soul, clicked as a person does: Soul in a window of an invisible outer Soul.
  python3 test/clicks.py SOUL_COMMAND [PICTURE_FOLDER]      exit 1 when one check fails"""
import atexit
import glob
import json
import os
import shutil
import socket
import subprocess
import sys
import time

SOUL, SHOTS = sys.argv[1], (sys.argv + [None])[2]
RUN = os.environ["XDG_RUNTIME_DIR"]
failed = []


class Soul:
    def __init__(self, name, mode, outer=None):
        self.state = f"{RUN}/soul-{name}"
        env = os.environ | {"SOUL_STATE": self.state}
        if outer:
            env |= {"WAYLAND_DISPLAY": outer.display(), "SOUL_SIZE": "1000x600"}
        self.log = f"{RUN}/clicks-{name}.log"
        with open(self.log, "wb") as log:
            self.process = subprocess.Popen([SOUL, mode], env=env, stdout=log, stderr=log)
        atexit.register(self.end)
        wait(lambda: self.ask("windows") is not None, 15)

    def end(self):
        if self.process.poll() is None:
            self.ask("quit")
            self.process.wait(5)

    def display(self):
        with open(f"{self.state}/display", encoding="utf-8") as f:
            return f.read()

    def ask(self, do, **what):
        with socket.socket(socket.AF_UNIX) as door:
            door.connect(f"{self.state}/control.sock")
            door.sendall(json.dumps({"do": do, **what}).encode() + b"\n")
            answer = json.loads(door.makefile(encoding="utf-8").readline())
        if "error" in answer:
            raise RuntimeError(answer["error"])
        return answer["ok"]

    def click(self, x, y, times=1):
        for _ in range(times):
            self.ask("click", x=x, y=y)
        time.sleep(0.4)

    def picture(self):
        """pixel(x, y) -> (r, g, b), width, height"""
        env = os.environ | {"WAYLAND_DISPLAY": self.display()}
        ppm = subprocess.run(["grim", "-t", "ppm", "-"], env=env, capture_output=True, check=True).stdout
        width, height = (int(n) for n in ppm[:40].split()[1:3])
        data = ppm[len(ppm) - 3 * width * height:]
        return (lambda x, y: tuple(data[3 * (y * width + x):][:3])), width, height

    def shot(self, name):
        if SHOTS:
            env = os.environ | {"WAYLAND_DISPLAY": self.display()}
            subprocess.run(["grim", f"{SHOTS}/{name}.png"], env=env, check=True)


def wait(ready, seconds=5):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            if ready():
                return True
        except (OSError, RuntimeError, ValueError, IndexError):
            pass
        time.sleep(0.05)
    return False


def check(what, ready, seconds=5):
    good = wait(ready, seconds)
    print("PASS" if good else "FAIL", what, flush=True)
    if not good:
        failed.append(what)


def runs(values):
    """[(value, first, last)] of equal neighbours"""
    found = []
    for i, value in enumerate(values):
        if found and found[-1][0] == value:
            found[-1][2] = i
        else:
            found.append([value, i, i])
    return found


def bar_buttons(soul):
    """The middles of the title bar's buttons, left to right: their light left edges mark them."""
    pixel, width, _ = soul.picture()
    row = [min(pixel(x, 14)) > 0xD0 for x in range(width)]
    edges = [first for light, first, last in runs(row) if light and last - first < 4 and first > width - 200]
    return [(x + 14, 14) for x in edges]


def circle(soul):
    x, y, w, h = soul.ask("usable")
    return x + w - 14 - 22, y + 52 + 22


GREY, DARK = (0xB4, 0xB4, 0xBC), (0x1F, 0x1F, 0x24)      # a menu, and its heading or the row under the pointer


def rows(soul, x, number):
    """(x, y) of each of the menu's rows, found by its colours in the column x, where no words are."""
    pixel, _, height = soul.picture()
    top = soul.ask("usable")[1]
    inside = [y for y in range(top, height) if pixel(x, y) == GREY]
    if not inside:
        return []
    first, last = inside[0], inside[-1]
    while DARK in (pixel(x, first - 1), pixel(x, first - 2)):       # a line may be between them
        first -= 1
    return [(x - 20, first + int((last + 1 - first) * (n + 0.5) / number)) for n in range(number)]


def circle_menu(soul, number, by_key=False):
    """Open the circle's menu; its rows without the heading, or [] when it is not there."""
    if by_key:
        soul.ask("circle")
        time.sleep(0.4)
    else:
        soul.click(*circle(soul))
    time.sleep(0.3)
    return rows(soul, circle(soul)[0] + 22 - 6, number + 1)[1:]


def bar_menu(soul, which, number):
    """Open a menu of the bar at the top (0 Soul, 1 the app); its rows."""
    pixel, width, _ = soul.picture()
    bottom = soul.ask("usable")[1]
    words = [x for x in range(width) if any(max(pixel(x, y)) < 0x60 for y in range(bottom - 24, bottom - 4))]
    starts = [x for before, x in zip([-99, *words], words, strict=False) if x - before > 14]
    soul.click(starts[which] + 8, bottom - 14)
    time.sleep(0.4)
    return [(x + 60, y) for x, y in rows(soul, starts[which] - 4, number)]      # the left margin has no words


def tiles(soul):
    """[(x, y, has a dot)] of the dock's tiles: a light left border from top to bottom."""
    pixel, width, height = soul.picture()
    light = [pixel(x, height - 60) == pixel(x, height - 5) == (0xDC, 0xDC, 0xE2) for x in range(width)]
    edges = [first for on, first, last in runs(light) if on and last - first < 4]
    return [(x + 32, height - 32, pixel(x + 32, height - 6) == DARK) for x in edges]


def dots(soul):
    return [t for t in tiles(soul) if t[2]]


def pick(soul, menu, number):
    if menu:
        soul.click(*menu[number])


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
    controls = circle_menu(inner, 7)
    inner.shot("menu-full-screen")
    pick(inner, controls, 2)
    check("the circle leaves full screen", lambda: host()["mode"] == "normal")
    time.sleep(0.5)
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


def app():
    return inner.ask("windows")[0]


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
pick(inner, circle_menu(inner, 8), 0)
check("the circle leaves the app's full screen", lambda: app()["mode"] == "normal")
time.sleep(0.5)
inner.ask("terminal")
wait(lambda: len(inner.ask("windows")) == 2, 10)
time.sleep(0.5)
pick(inner, bar_menu(inner, 0, 4), 3)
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
pick(inner, circle_menu(inner, 7), 3)
check("the circle takes all keys", lambda: state()["grab"])
outer.ask("key", x=125)
check("then Super comes to Soul", lambda: state()["overview"] and not state(outer)["overview"])
if state()["overview"]:
    inner.ask("overview")
inner.ask("grab")
check("and it gives them back", lambda: not state()["grab"])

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
    first = dock()[0]
    os.utime(f"{folder}/compositor.py")
    os.utime(f"{folder}/dock.py")
    time.sleep(2.5)
    check("but not with an older compositor", lambda: dock()[0] == first)
    menu = bar_menu(inner, 0, 5)
    inner.shot("new-version")
    check("then Soul's menu says that a new version waits", lambda: len(menu) == 5 and menu[4][1] - menu[0][1] > 100)
    inner.click(500, 400)
time.sleep(0.3)
pick(inner, bar_menu(inner, 1, 4), 3)
check("the menu bar closes the app", lambda: len(inner.ask("windows")) == 1)



def unread():
    with open(f"{inner.state}/unread", encoding="utf-8") as f:
        return f.read()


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
    pick(soul, circle_menu(soul, 7), 5)
    if not wait(lambda: nested() - before, 10):
        return None
    time.sleep(1.5)
    return Nested((nested() - before).pop())


apps = len(inner.ask("windows"))
first = nest(inner)
check("the circle starts a Soul inside this one", lambda: first and len(inner.ask("windows")) == apps + 1)
deeper = first and nest(first)
check("and that one a Soul inside itself", lambda: deeper and len(first.ask("windows")) == 1)
deepest = deeper and nest(deeper)
check("three levels deep too", lambda: deepest and len(deeper.ask("windows")) == 1)
for soul in filter(None, (deepest, deeper, first)):
    soul.ask("quit")
    time.sleep(0.5)
check("and they are gone again", lambda: len(inner.ask("windows")) == apps)

pick(inner, circle_menu(inner, 7), 6)
time.sleep(0.4)
inner.shot("circle-hidden")
check("the circle can be hidden", lambda: not circle_menu(inner, 7))
hidden = circle_menu(inner, 7, by_key=True)
check("and its menu still opens by key", lambda: len(hidden) == 7)
pick(inner, hidden, 6)
inner.click(*circle(inner), times=2)        # a double click once left a dead menu on the screen for good
time.sleep(0.5)
inner.click(300, 300)
time.sleep(0.3)
check("after a double click no menu stays", lambda: len(circle_menu(inner, 7)) == 7)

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

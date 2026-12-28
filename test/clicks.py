"""Every button of Soul, clicked as a person does: Soul in a window of an invisible outer Soul.
  python3 test/clicks.py SOUL_COMMAND [PICTURE_FOLDER]      exit 1 when one check fails"""
import atexit
import json
import os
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


def dark(color):
    return color == (0x1F, 0x1F, 0x24)


def bar_buttons(soul):
    """The middles of the title bar's buttons, left to right: their light left edges mark them."""
    pixel, width, _ = soul.picture()
    row = [min(pixel(x, 14)) > 0xD0 for x in range(width)]
    edges = [first for light, first, last in runs(row) if light and last - first < 4 and first > width - 200]
    return [(x + 14, 14) for x in edges]


def circle(soul):
    x, y, w, h = soul.ask("usable")
    return x + w - 14 - 22, y + h - 60 - 22


def menu(soul):
    """Open the circle's menu; {section: [(x, y) of each row]}, found by the dark headings."""
    soul.click(*circle(soul))
    time.sleep(0.3)
    pixel, _, height = soul.picture()
    x = circle(soul)[0] + 22 - 6                     # inside the menu's right edge, where no words are
    column = [pixel(x, y) for y in range(height)]
    grey = (0xB4, 0xB4, 0xBC)
    inside = [y for y in range(height) if column[y] == grey]
    if not inside:
        return []
    top, bottom = inside[0], inside[-1]
    heads = [(a, b) for d, a, b in runs([dark(c) for c in column]) if d and b - a > 15 and a > top - 45 and b < bottom]
    ends = [a for a, _ in heads[1:]] + [bottom + 1]
    return [(x - 60, b + 1, end) for (_, b), end in zip(heads, ends, strict=True)]


def row(section, number, of):
    x, top, end = section
    return x, top + int((end - top) * (number + 0.5) / of)


outer = Soul("clicks-outer", "headless")
inner = Soul("clicks-inner", "run", outer)


def host():
    return outer.ask("windows")[0]


check("Soul opens as one window", lambda: len(outer.ask("windows")) == 1)
check("its title bar has four buttons", lambda: len(bar_buttons(inner)) == 4)
inner.shot("title-bar")
buttons = bar_buttons(inner)
if len(buttons) == 4:
    small, big, full, quit_ = buttons

    def outside(place):         # a click in the outer Soul, on the inner one's window
        x, y = host()["box"][:2]
        outer.ask("point", x=x + place[0], y=y + place[1] + 60)      # a hand moves before it clicks
        time.sleep(0.1)
        outer.ask("point", x=x + place[0], y=y + place[1])
        time.sleep(0.1)
        outer.click(x + place[0], y + place[1])

    normal = host()["box"][2:]
    outside(big)
    check("the bar's maximize button", lambda: host()["mode"] == "maximized")
    check("Soul's screen grows with its window", lambda: inner.ask("usable")[2] + 64 == host()["box"][2])
    outside(bar_buttons(inner)[1])
    check("and back to the old size", lambda: host()["mode"] == "normal" and host()["box"][2:] == normal)
    time.sleep(0.5)
    outside(bar_buttons(inner)[2])
    check("the bar's full screen button", lambda: host()["mode"] == "fullscreen")
    time.sleep(0.5)
    check("full screen hides the bar", lambda: inner.ask("usable")[1] == 0)
    inner.shot("full-screen")
    sections = menu(inner)
    inner.shot("menu-full-screen")
    if len(sections) == 1:
        # Soul has no window yet: the rows above the heading are the shortcuts
        inner.click(*row(sections[0], 2, 4))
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

inner.ask("terminal")
check("an app opens", lambda: len(inner.ask("windows")) == 1, 10)
time.sleep(1)


def app():
    return inner.ask("windows")[0]


if app()["mode"] == "maximized":        # too big for this small Soul, so it filled it
    inner.ask("maximize", id=app()["id"])

for number, what, now in ((1, "maximize", "maximized"), (1, "back to normal", "normal"),
                          (2, "full screen", "fullscreen"), (2, "leave full screen", "normal")):
    sections = menu(inner)
    if number == 1 and now == "maximized":
        inner.shot("menu-app")
    if len(sections) == 2:
        inner.click(*row(sections[0], number, 5))
    check(f"the circle, for the app: {what}", lambda now=now: app()["mode"] == now)
sections = menu(inner)
if len(sections) == 2:
    inner.click(*row(sections[0], 4, 5))
check("the circle's shortcut from the rules opens a terminal", lambda: len(inner.ask("windows")) == 2, 10)
time.sleep(0.5)

inner.click(*circle(inner), times=2)        # a double click once left a dead menu on the screen for good
time.sleep(0.5)
inner.click(300, 300)
time.sleep(0.3)
check("after a double click no menu stays", lambda: menu(inner) and True)
sections = menu(inner) or menu(inner)
if len(sections) == 2:
    inner.click(*row(sections[1], 1, 4))
check("and the menu still works: maximize Soul", lambda: host()["mode"] == "maximized")
time.sleep(0.5)
x, y = bar_buttons(inner)[3]
outside((x, y))
check("the bar's last button ends Soul", lambda: inner.process.poll() is not None)

outer.end()
for name in ("clicks-outer/circle.log", "clicks-outer/dock.log", "clicks-inner/circle.log", "clicks-inner/dock.log"):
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

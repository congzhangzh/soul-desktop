"""Hands and eyes for Soul: start one, move its pointer, press its keys, find its buttons on the screen.
clicks.py tests with them, demo.py makes the README's demo; both run as: python3 FILE SOUL_COMMAND [PICTURE_FOLDER]"""
import atexit
import json
import os
import socket
import subprocess
import sys
import time

SOUL, SHOTS = sys.argv[1], (sys.argv + [None])[2]
RUN = os.environ["XDG_RUNTIME_DIR"]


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
        wait(lambda: os.path.exists(f"{self.state}/pid"), 15)       # it answers a moment before it writes this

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

    def looks(self):
        """Its screen as it is, to compare. No picture can be made while the screen changes its size: try again."""
        env, said = os.environ | {"WAYLAND_DISPLAY": self.display()}, []
        for _ in range(40):
            grim = subprocess.run(["grim", "-t", "ppm", "-"], env=env, capture_output=True)
            if grim.returncode == 0:
                return grim.stdout
            said.append(grim.stderr.decode("utf-8", "replace").strip())
            print("no picture:", said[-1], flush=True)
            time.sleep(0.05)
        raise RuntimeError(f"no picture of the screen: {said[-1]}")

    def picture(self):
        """pixel(x, y) -> (r, g, b), width, height"""
        ppm = self.looks()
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


def still(soul, seconds=5):
    """Wait until its screen stands still."""
    seen = [soul.looks()]

    def same():
        seen.append(soul.looks())
        return seen[-1] == seen[-2]

    return wait(same, seconds)


def after(soul, do, seconds=0.4):
    """Do it, and wait until the screen answered and stands still; seconds: for one that has nothing to answer."""
    before = soul.looks()
    do()
    wait(lambda: soul.looks() != before, seconds)
    still(soul)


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


LAYOUTS = 122       # the height of the small pictures in the active app's menu


def rows(soul, x, number, below=0):
    """(x, y) of each of the menu's rows, found by its colours in the column x, where no words are; below: the height of
    what is under the rows."""
    pixel, _, height = soul.picture()
    top = soul.ask("usable")[1]
    inside = [y for y in range(top, height) if pixel(x, y) == GREY]
    if not inside:
        return []
    first, last = inside[0], inside[-1] - below
    while DARK in (pixel(x, first - 1), pixel(x, first - 2)):       # a line may be between them
        first -= 1
    return [(x - 20, first + int((last + 1 - first) * (n + 0.5) / number)) for n in range(number)]


def circle_menu(soul, number, by_key=False, seconds=8):
    """Open the circle's menu; its rows without the heading, or [] when it is not there."""
    if by_key:
        soul.ask("circle")
    else:
        soul.click(*circle(soul))
    wait(lambda: rows(soul, circle(soul)[0] + 22 - 6, number + 1), seconds)
    still(soul)
    return rows(soul, circle(soul)[0] + 22 - 6, number + 1)[1:]


def bar_menu(soul, which, number):
    """Open a menu of the bar at the top (0 Soul, 1 the app, then those that the app shares); its rows."""
    pixel, width, _ = soul.picture()
    bottom = soul.ask("usable")[1]
    words = [x for x in range(width) if any(max(pixel(x, y)) < 0x60 for y in range(bottom - 24, bottom - 4))]
    starts = [x for before, x in zip([-99, *words], words, strict=False) if x - before > 14]
    soul.click(starts[which] + 8, bottom - 14)
    # the left margin has no words
    wait(lambda: rows(soul, starts[which] - 4, number), 8)
    still(soul)
    return [(x + 60, y) for x, y in rows(soul, starts[which] - 4, number, LAYOUTS if which == 1 else 0)]


def tiles(soul):
    """[(x, y, has a dot)] of the dock's tiles: a light left border from top to bottom."""
    pixel, width, height = soul.picture()
    light = [pixel(x, height - 60) == pixel(x, height - 5) == (0xDC, 0xDC, 0xE2) for x in range(width)]
    edges = [first for on, first, last in runs(light) if on and last - first < 4]
    return [(x + 32, height - 32, pixel(x + 32, height - 6) == DARK) for x in edges]


def dots(soul):
    return [t for t in tiles(soul) if t[2]]


def crosses(soul):
    """The middles of the close buttons in the overview, found by the upper left corner of their faces."""
    pixel, width, height = soul.picture()
    face = (0xCC, 0xCC, 0xD4)
    found = []
    for y in range(1, height - 26):
        for x in range(1, width - 26, 13):          # a face is 26 wide: every 13th place meets each one
            if pixel(x, y) == face != pixel(x, y - 1):
                while pixel(x - 1, y) == face:
                    x -= 1
                if pixel(x + 25, y) == pixel(x, y + 25) == face and (x + 13, y + 13) not in found:
                    found.append((x + 13, y + 13))
    return found


def spots(count, area):
    """The middles of the small desktops in the overview's strip, and of the +."""
    x, y, w, h = area
    high = max(24, min(h // 8, (w - 64) // (count + 1) * 720 // 1280 - 16))
    wide = high * 1280 // 720
    left = x + (w - count * (wide + 16) - high) // 2
    return [(left + i * (wide + 16) + wide // 2, y + 16 + high // 2) for i in range(count)] + [
        (left + count * (wide + 16) + high // 2, y + 16 + high // 2)], (wide, high)


def pick(soul, menu, number):
    if menu:
        soul.click(*menu[number])

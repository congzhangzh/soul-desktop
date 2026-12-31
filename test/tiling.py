"""Windows in halves and quarters, by keys and by mouse, on two monitors.
  python3 test/tiling.py SOUL_COMMAND [PICTURE_FOLDER]
The first monitor has the bar and the dock, the second is at its right. Exit 1 when one check fails."""
import os
import subprocess
import sys
import time

from hands import Soul, runs, wait

failed = []


def check(what, ready, seconds=5):
    good = wait(ready, seconds)
    print("PASS" if good else "FAIL", what, flush=True)
    if not good:
        failed.append(what)


def viewer(*words):
    """What a remote desktop's server says when a monitor of its viewer comes or goes."""
    subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "viewer.py"), *words],
                   check=True, stdout=subprocess.DEVNULL)


two = Soul("tiling", "desktop")
viewer("create_output")
WHOLE = "foot -o resize-by-cells=no"        # else a terminal is as large as whole characters allow
ORANGE = (255, 158, 26)


def box_of(place, area, gap=8):
    x, y, w, h = area
    if place == "maximized":
        return area
    wide, high = (w - 3 * gap) // 2, (h - 3 * gap) // 2
    left, top = x + (2 * gap + wide if "right" in place else gap), y + (2 * gap + high if "bottom" in place else gap)
    return [left, top, x + w - gap - left if "right" in place else wide,
            high if "top" in place else y + h - gap - top]


def tile(number=-1):
    """(place, box) of a window; the active one is last."""
    w = two.ask("windows")[number]
    return "minimized" if w["minimized"] else w["tile"] or w["mode"], w["box"]


def two_key(name):
    subprocess.run(["wtype", "-M", "logo", "-k", name, "-m", "logo"], check=True,
                   env=os.environ | {"WAYLAND_DISPLAY": two.display()})


def close_to(a, b):
    return max(abs(m - n) for m, n in zip(a, b, strict=True)) < 4


def framed(pixel, box):
    """Is the orange frame exactly on the edges of this box?"""
    x, y, w, h = box
    middle = x + w // 2, y + h // 2
    return all(close_to(pixel(*at), ORANGE) for at in ((x, middle[1]), (x + w - 1, middle[1]), (middle[0], y),
                                                       (middle[0], y + h - 1)))


wait(lambda: two.ask("usable")[1] > 0 and two.ask("usable")[3] < 690, 8)       # the bar and the dock are there
main, second = two.ask("usable"), [1280, 0, 1280, 720]
two.ask("launch", command=WHOLE)
check("a window for the tiles", lambda: tile()[0] == "normal", 10)
mine = two.ask("windows")[0]["id"]
time.sleep(0.4)
old = tile()[1]
TABLE = {               # Super and an arrow: left, right, up, down
    "normal": ("left", "right", "maximized", "minimized"),
    "maximized": ("left", "right", "maximized", "normal"),
    "left": ("left", "normal", "top left", "bottom left"),
    "right": ("normal", "right", "top right", "bottom right"),
    "top left": ("top left", "top right", "maximized", "left"),
    "top right": ("top left", "top right", "maximized", "right"),
    "bottom left": ("bottom left", "bottom right", "left", "minimized"),
    "bottom right": ("bottom left", "bottom right", "right", "minimized"),
}
for monitor, area in (("main", main), ("second", second)):
    if monitor == "second":
        two.ask("tile", id=mine, place="normal")
        wait(lambda old=old: tile() == ("normal", old), 2)
        two.ask("move", id=mine, x=1400, y=60)
        old = [1400, 60, *old[2:]]
    for start, ends in TABLE.items():
        wrong = []
        for arrow, end in zip(("Left", "Right", "Up", "Down"), ends, strict=True):
            two.ask("focus", id=mine)
            two.ask("tile", id=mine, place=start)
            two_key(arrow)
            box = old if end == "normal" else box_of(end, area)
            if not wait(lambda end=end, box=box: tile()[0] == end and (end == "minimized" or tile()[1] == box), 2):
                wrong.append((arrow, end, *tile()))
        check(f"Super + arrows, {monitor} monitor, from {start} {wrong or ''}", lambda wrong=wrong: not wrong)
two.ask("focus", id=mine)
two.ask("tile", id=mine, place="left")
for name in ("Right", "Right"):         # faster than the program can follow: its old size is not lost
    two_key(name)
two.ask("tile", id=mine, place="normal")
check("two quick arrows keep its old place and size", lambda old=old: tile() == ("normal", old))


def drag(to, let_go=True):
    """The window by its title bar to this point; what the screen shows before the button is let go."""
    x, y = tile()[1][:2]
    two.ask("point", x=x + 100, y=y + 10)
    two.ask("press")
    two.ask("point", x=x + 130, y=y + 30)
    two.ask("point", x=to[0], y=to[1])
    time.sleep(0.1)
    pixel = two.picture()[0]
    if let_go:
        two.ask("release")
    return pixel


for monitor, area, (x, y, w, h) in (("main", main, (0, 0, 1280, 720)), ("second", second, second)):
    if monitor == "main":
        at = [300, 100, *old[2:]]       # not what it says now: it may be on its way through another size
    else:
        at = [1500, 90, *old[2:]]
    two.ask("move", id=mine, x=at[0], y=at[1])
    wait(lambda at=at: tile() == ("normal", at), 2)
    for place, to in (("left", (x, y + 360)), ("right", (x + w - 1, y + 360)), ("top left", (x, y)),
                      ("top right", (x + w - 1, y)), ("bottom left", (x, y + h - 1)),
                      ("bottom right", (x + w - 1, y + h - 1)), ("maximized", (x + 600, y))):
        pixel = drag(to)
        if place in ("right", "bottom left"):
            two.shot(f"tile-{monitor}-{place}")
        want = box_of(place, area)
        check(f"dragged to the {monitor} monitor's edge: a frame, then {place}",
              lambda place=place, want=want, pixel=pixel: framed(pixel, want) and tile() == (place, want), 2)
        two.ask("tile", id=mine, place="normal")
        check("and back to where the drag began", lambda at=at: tile() == ("normal", at), 2)
pixel = drag((1284, 360), let_go=False)
check("the edge between the monitors counts too", lambda: framed(pixel, box_of("left", second)))
two.ask("point", x=1600, y=300)
time.sleep(0.1)
check("away from it the frame goes", lambda: not framed(two.picture()[0], box_of("left", second)))
two.ask("release")
check("and the window is where it was let go", lambda: tile()[0] == "normal")
two.ask("move", id=mine, x=300, y=100)
at = tile()[1]
two.ask("tile", id=mine, place="maximized")
wait(lambda: tile()[1] == main)
two.ask("point", x=700, y=main[1] + 10)
two.ask("press")
time.sleep(0.3)
two.ask("point", x=703, y=main[1] + 12)
two.ask("release")
check("a click on the title bar leaves it maximized", lambda: tile() == ("maximized", main))
drag((640, 300))
check("dragged away, it has its old size under the pointer", lambda: tile()[0] == "normal" and tile()[1][2:] == at[2:]
      and tile()[1][0] < 640 < tile()[1][0] + at[2] and 0 < 300 - tile()[1][1] < 26)

two.ask("tile", id=mine, place="left")
two.ask("launch", command=WHOLE)
wait(lambda: len(two.ask("windows")) == 2, 10)
time.sleep(0.4)
other = two.ask("windows")[-1]["id"]
two.ask("tile", id=other, place="right")
wait(lambda: tile()[1] == box_of("right", main))
time.sleep(0.4)
two.shot("tile-gap")
pixel = two.picture()[0]
row = main[1] + main[3] // 2
inside = pixel(300, row)
beside = runs([pixel(x, row) != inside for x in range(1280)])
gaps = [(first, last - first + 1) for value, first, last in beside if value]
check(f"the same gap of 8 at both sides and between them {gaps}", lambda: gaps == [(0, 8), (636, 8), (1272, 8)])
for side in ("left", "bottom"):
    two.ask("dock", side=side)
    check(f"with the dock at the {side}, both follow", lambda side=side: tile()[1] == box_of("right", two.ask("usable"))
          and tile(number=0)[1] == box_of("left", two.ask("usable"))
          and (side == "bottom") == (two.ask("usable") == main))
two.ask("fullscreen", id=other)
check("full screen covers the monitor", lambda: tile() == ("right", [0, 0, 1280, 720]))
two.ask("fullscreen", id=other)
check("and ends in the half where it began", lambda: tile() == ("right", box_of("right", main)))
if os.environ.get("SOUL_TEST_PASSWORD"):         # only where the user is made for this test
    own = os.path.expanduser("~/.config/soul/rules.py")
    with open(own, "w", encoding="utf-8") as f:
        f.write("from soul_rules import *\nGAP = 0\n")
    check("GAP = 0 in your rules: no gap", lambda: tile()[1] == box_of("right", main, 0)
          and tile(number=0)[1] == box_of("left", main, 0))
    os.remove(own)
    check("without the line it is back", lambda: tile()[1] == box_of("right", main))
two.ask("reload")
check("Super+R keeps the places", lambda: tile() == ("right", box_of("right", main)))

# monitors move and go, as with each connection of a remote desktop
two.ask("tile", id=mine, place="normal")
wait(lambda: tile(number=0)[0] == "normal")
two.ask("move", id=mine, x=1500, y=90)
two.ask("tile", id=mine, place="top right")
check("one half on each monitor", lambda: tile(number=0) == ("top right", box_of("top right", second)))
two.ask("monitors", name="HEADLESS-2", place="left")
check("the monitors change sides: both windows stay on theirs", lambda: two.ask("usable")[0] == 1280
      and tile() == ("right", box_of("right", two.ask("usable")))
      and tile(number=0) == ("top right", box_of("top right", [0, 0, 1280, 720])))
two.ask("tile", id=mine, place="normal")
check("and so does the place to come back to", lambda: tile(number=0) == ("normal", [220, 90, *old[2:]]))
two.ask("tile", id=mine, place="left")
viewer("output", "HEADLESS-2", "unplug")
check("a monitor goes: its window has the same place on the other", lambda: tile(number=0)
      == ("left", box_of("left", two.ask("usable"))) and tile() == ("right", box_of("right", two.ask("usable"))))
two.ask("tile", id=mine, place="normal")
wait(lambda: two.ask("usable")[1] > 0 and two.ask("usable")[3] < 690, 8)       # the bar and the dock moved there too
x, y, w, h = two.ask("usable")
check("and comes back to a place that can be seen", lambda: tile(number=0)[0] == "normal"
      and x <= tile(number=0)[1][0] <= x + w - old[2] and y <= tile(number=0)[1][1] <= y + h - old[3])
two.shot("tile-one-monitor")

# a window that ends while it is dragged takes its frame along
two.ask("focus", id=mine)
bx, by = tile()[1][:2]
two.ask("point", x=bx + 100, y=by + 10)
two.ask("press")
two.ask("point", x=bx + 130, y=by + 40)
two.ask("point", x=x, y=360)
frame = box_of("left", [0, y, w, h])         # a picture begins where the monitor does
check("a frame at the edge", lambda: framed(two.picture()[0], frame))
two.ask("close", id=mine)
check("the window ends while it is dragged: no frame stays", lambda: len(two.ask("windows")) == 1
      and not framed(two.picture()[0], frame))
two.ask("release")
two.end()
with open(two.log, encoding="utf-8", errors="replace") as f:
    log = f.read()
check("no error in the log", lambda: "Traceback" not in log, 0.1)
print(len(failed), "failed")
if failed:
    print(log[-2500:])
sys.exit(bool(failed))

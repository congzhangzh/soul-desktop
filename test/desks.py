"""Several desktops on two monitors, by mouse, keys and the agent's door; the viewer of a remote desktop goes and comes.
  python3 test/desks.py SOUL_COMMAND [PICTURE_FOLDER]
The first monitor has the bar and the dock, the second is at its right. Exit 1 when one check fails."""
import os
import subprocess
import sys
import time

from hands import Soul, crosses, tiles, wait

failed = []


def check(what, ready, seconds=4):
    good = wait(ready, seconds)
    print("PASS" if good else "FAIL", what, flush=True)
    if not good:
        failed.append(what)
        print("    ", desks(), desks(1) if len(soul.ask("monitors")) > 1 else "", active(),
              [(n, w["desktop"], w["box"], w["mode"], w["minimized"]) for n, w in state().items()])


def viewer(*words):
    subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "viewer.py"), *words],
                   check=True, stdout=subprocess.DEVNULL)


def key(name, *held):
    subprocess.run(["wtype", *(part for h in held for part in ("-M", h)), "-k", name,
                    *(part for h in held for part in ("-m", h))], check=True,
                   env=os.environ | {"WAYLAND_DISPLAY": soul.display()})


soul = Soul("desks", "desktop")
viewer("create_output")
wait(lambda: soul.ask("usable")[1] > 0 and soul.ask("usable")[3] < 690, 8)       # the bar and the dock are there
names = {}


def state():
    return {names.get(w["id"], w["id"]): w for w in soul.ask("windows")}


def desks(which=0):
    """[(shown, [windows])] of the first monitor or the second."""
    found = soul.ask("desktops")
    monitors = [m["name"] for m in sorted(soul.ask("monitors"), key=lambda m: m["box"][0])]
    return [("*" if d["shown"] else "") + ("F" if d["full"] else "") + "".join(sorted(names.get(i, "?") for i in
            d["windows"])) for d in found if d["monitor"] == monitors[which]]


def opened(name):
    count = len(soul.ask("windows"))
    soul.ask("launch", command="foot -o resize-by-cells=no")
    if not wait(lambda: len(soul.ask("windows")) == count + 1, 10):
        sys.exit(f"window {name} did not open")
    names[soul.ask("windows")[-1]["id"]] = name
    time.sleep(0.2)


def number(name):
    return next(i for i, n in names.items() if n == name)


def visible(name):
    """Is the middle of its title bar on the screen? (its face, not the backdrop)"""
    x, y, w, _ = state()[name]["box"]
    return min(soul.picture()[0](x + w - 40, y + 14)) > 0x90


def active():
    return next((n for n, w in state().items() if w["focused"]), None)


def spots(count, area):
    """The middles of the small desktops in the overview's strip, and of the +."""
    x, y, w, h = area
    high = max(24, min(h // 8, (w - 64) // (count + 1) * 720 // 1280 - 16))
    wide = high * 1280 // 720
    left = x + (w - count * (wide + 16) - high) // 2
    return [(left + i * (wide + 16) + wide // 2, y + 16 + high // 2) for i in range(count)] + [
        (left + count * (wide + 16) + high // 2, y + 16 + high // 2)], (wide, high)


def carry(start, to, let_go=True):
    soul.ask("point", x=start[0], y=start[1])
    soul.ask("press")
    for part in (0.1, 0.5, 1):
        soul.ask("point", x=int(start[0] + (to[0] - start[0]) * part), y=int(start[1] + (to[1] - start[1]) * part))
        time.sleep(0.05)
    if let_go:
        soul.ask("release")


MAIN, SECOND = soul.ask("usable"), [1280, 0, 1280, 720]
check("each monitor has one desktop", lambda: desks() == ["*"] and desks(1) == ["*"])
opened("a")
opened("b")

# the overview's strip, by mouse
soul.ask("overview")
time.sleep(0.4)
soul.shot("strip-one")
soul.click(*spots(1, MAIN)[0][1])
check("a click on + adds a desktop, the overview stays", lambda: desks() == ["*ab", ""]
      and soul.ask("state")["overview"])
time.sleep(0.3)
soul.click(*spots(2, MAIN)[0][1])
check("a click on the empty one goes there", lambda: desks() == ["ab", "*"] and not soul.ask("state")["overview"])
check("nothing is active there, and the windows are away", lambda: active() is None and not visible("b"))
opened("c")
check("a new window opens where you are", lambda: desks() == ["ab", "*c"] and active() == "c")
soul.ask("overview")
time.sleep(0.4)
soul.shot("strip-two")
picture = soul.picture()[0]
carry((MAIN[0] + MAIN[2] // 2, MAIN[1] + 110 + (MAIN[3] - 110) // 2), spots(2, MAIN)[0][0], let_go=False)
time.sleep(0.3)
soul.shot("carried")
soul.ask("release")
check("a window's picture dragged onto a desktop goes there", lambda: desks() == ["abc", "*"]
      and soul.ask("state")["overview"])
soul.click(*spots(2, MAIN)[0][0])
check("a click on that one shows it", lambda: desks() == ["*abc", ""] and active() == "c" and visible("c"))
soul.ask("overview")
time.sleep(0.4)
(first, *_, plus), (wide, high) = spots(2, MAIN)
ids = sorted(names)
shot = soul.picture()[0]
column = MAIN[0] + 44 + (MAIN[2] - 88) // 6         # three pictures in a row: the first is a
carry((column, MAIN[1] + 110 + (MAIN[3] - 110) // 2), plus)
check("dragged onto the + it gets a new desktop", lambda: desks() == ["*bc", "", "a"])
count = 3
(first, *_), (wide, high) = spots(3, MAIN)
soul.click(first[0] - wide // 2 + 3, first[1] - high // 2 + 3)
check("the X closes a desktop: its windows go to the next one", lambda: desks() == ["*bc", "a"])
soul.ask("overview")
check("back from the overview", lambda: not soul.ask("state")["overview"])


def drawn():
    """Is the overview on the screen, whatever Soul thinks? Its strip is there, beside the desktops' pictures."""
    return soul.picture()[0](MAIN[0] + 20, MAIN[1] + 60) != bare


def is_open():
    return soul.ask("state")["overview"] and drawn()


def closed():
    return not soul.ask("state")["overview"] and not drawn()


def active_left(what, others="ab"):
    """The active window went away from the overview, others stay: it is open, and a key and a click close it."""
    check(f"{what}: the overview stays, another window is active", lambda: is_open() and active() in list(others))
    key("Escape")
    check(f"{what}: Escape closes it", closed)
    soul.ask("overview")
    check(f"{what}: it opens again", is_open)
    soul.click(*spots(len(desks()), MAIN)[0][0])
    check(f"{what}: a click on a desktop closes it", lambda: closed() and active() in list(others))


# the active window leaves the overview, and others stay
bare = soul.picture()[0](MAIN[0] + 20, MAIN[1] + 60)
last = MAIN[0] + 44 + (MAIN[2] - 88) * 5 // 6, MAIN[1] + 110 + (MAIN[3] - 110) // 2      # the third picture: c
for what, to, there in (("dragged onto a desktop", spots(2, MAIN)[0][1], lambda: desks() == ["*ab", "c"]),
                        ("dragged onto the +", spots(2, MAIN)[0][2], lambda: desks() == ["*ab", "", "c"]),
                        ("dragged onto the other monitor", (1900, 400), lambda: desks(1) == ["*c"])):
    for one in "abc":
        soul.ask("desktop", id=number(one), x=1)
    soul.ask("focus", id=number("c"))
    check(f"{what}: before", lambda: desks() == ["*abc", ""] and closed())
    soul.ask("overview")
    time.sleep(0.4)
    carry(last, to)
    check(what, there)
    active_left(what, "abc" if "monitor" in what else "ab")    # there it is still seen, and may stay active
    if len(desks()) == 3:
        soul.ask("desktop", id=number("c"), x=1)
        soul.ask("desktop", x=3, place="close")
for name in "xy":           # names that nobody has later
    opened(name)
soul.ask("overview")
time.sleep(0.4)
soul.ask("launch", command="pkill -x -n foot")
check("the active one ends by itself", lambda: len(soul.ask("windows")) == 4)
check("the overview stays, the next one is active", lambda: is_open() and active() == "x")
time.sleep(0.4)
soul.click(*max(crosses(soul), key=lambda at: (at[1], at[0])))
check("the active one closed by its X", lambda: len(soul.ask("windows")) == 3)
active_left("closed by its X", "abc")
for one, desk in ("a", 2), ("b", 1), ("c", 1):
    soul.ask("desktop", id=number(one), x=desk)
soul.ask("focus", id=number("b"))

# by keys, on the monitor with the pointer
soul.ask("point", x=600, y=400)
key("Right", "ctrl", "logo")
check("Ctrl+Super+Right: the next desktop", lambda: desks() == ["bc", "*a"] and active() == "a")
key("Right", "ctrl", "logo")
check("at the last one it stays", lambda: desks() == ["bc", "*a"])
key("Left", "ctrl", "shift", "logo")
check("with Shift the window goes along", lambda: desks() == ["*abc", ""] and active() == "a" and visible("a"))
soul.ask("point", x=1900, y=300)
key("Right", "ctrl", "logo")
check("the second monitor has its own", lambda: desks() == ["*abc", ""] and desks(1) == ["*"])
soul.ask("minimize", id=number("b"))
soul.ask("desktop", x=2)
soul.ask("desktop", x=1)
check("a minimized window stays minimized when the desktop comes back", lambda: state()["b"]["minimized"]
      and not visible("b") and active() == "a")
soul.ask("focus", id=number("b"))
soul.ask("desktop", x=2)
soul.ask("focus", id=number("c"))
check("a window that is asked for brings its desktop", lambda: desks() == ["*abc", ""] and active() == "c")

# full screen is a desktop of its own
soul.ask("fullscreen", id=number("c"))
check("full screen: a desktop of its own beside", lambda: desks() == ["ab", "*Fc", ""]
      and state()["c"]["box"] == [0, 0, 1280, 720])
soul.ask("point", x=600, y=400)
key("Left", "ctrl", "logo")
check("the desktop beside it, with the others", lambda: desks() == ["*ab", "Fc", ""] and active() in ("a", "b")
      and tiles(soul))
key("Right", "ctrl", "logo")
check("and back into full screen", lambda: desks() == ["ab", "*Fc", ""] and active() == "c")
opened("d")
check("a window opened there comes on the desktop behind it", lambda: desks() == ["*abd", "Fc", ""] and visible("d"))
soul.ask("close", id=number("d"))
check("it closes: back in full screen", lambda: desks() == ["ab", "*Fc", ""])
soul.ask("fullscreen", id=number("c"))
check("full screen ends: back where it came from", lambda: desks() == ["*abc", ""] and visible("c"))

# a dragged window that waits at the edge
x, y, *_ = state()["c"]["box"]
carry((x + 120, y + 12), (1279, 400), let_go=False)
check("held at the side for a moment, it goes on to the next desktop", lambda: desks() == ["*ab", "c"]
      or desks() == ["ab", "*c"], 3)
soul.ask("point", x=700, y=300)
soul.ask("release")
check("and is there", lambda: desks() == ["ab", "*c"] and visible("c") and state()["c"]["mode"] == "normal")

# two new sizes while it is hidden: a program draws the second one only when it is told that the first was shown
soul.ask("desktop", id=number("b"), x=2)
soul.ask("focus", id=number("a"))
check("another desktop is shown", lambda: visible("a") and not visible("b"))
for place, wide in (("left", 628), ("top right", 628), ("maximized", 1280), ("left", 628)):
    soul.ask("tile", id=number("b"), place=place)
    check(f"hidden, and it follows its new size: {place}",
          lambda w=wide: not visible("b") and state()["b"]["box"][2] == w)
soul.ask("tile", id=number("b"), place="normal")
soul.ask("focus", id=number("c"))

# the viewer goes, comes, and comes with one monitor only; each new monitor has a new name
soul.ask("desktop", id=number("b"), x=2)
soul.ask("move", id=number("a"), x=1500, y=90)
soul.ask("move", id=number("b"), x=1700, y=150)
soul.ask("tile", id=number("b"), place="top right")
soul.ask("desktop", place="new", name=soul.ask("desktops")[-1]["monitor"])
soul.ask("desktop", x=len(soul.ask("desktops")))
opened("e")
soul.ask("move", id=number("e"), x=1600, y=200)
soul.ask("fullscreen", id=number("e"))
time.sleep(0.5)
def places():
    """Of the hidden windows too: their programs follow a new size at once, not when they are seen again."""
    return {n: (w["box"], w["mode"], w["tile"]) for n, w in state().items()}


def there_again():
    return ([desks(0), desks(1)], places()) == was


def tile_shown():
    """The tile that waited behind the full screen window has its whole size once it is seen."""
    soul.ask("focus", id=number("b"))
    good = wait(lambda: state()["b"]["box"] == [1924, 8, 628, 348], 3)
    soul.ask("focus", id=number("e"))
    return good


def all_reachable():
    """Each window can be brought to the front; those of the other monitor are then wholly inside this one."""
    for name, w in state().items():
        soul.ask("focus", id=w["id"])
        time.sleep(0.15)
        x, y, wide, high = state()[name]["box"]
        came = x < 0 or x + wide > 1280 or y + high > 720 if name in "abe" else x > 1100
        if active() != name or came or y < 0:
            print("    ", name, state()[name])
            return False
    return True


was = [desks(0), desks(1)], places()
print("    before:", was)
check("(windows on both, one in a tile, one in full screen)", lambda: was[0][1] == ["ab", "*Fe", ""]
      or was[0][1] == ["ab", "", "*Fe"] or was[0][1] == ["ab", "*Fe"])
for turn in range(1, 4):
    gone = sorted(soul.ask("monitors"), key=lambda m: m["box"][0])[-1]["name"]
    viewer("output", gone, "unplug")
    check(f"viewer {turn} goes: every window is on the one that stays", lambda: len(soul.ask("monitors")) == 1
          and sorted(i for d in soul.ask("desktops") for i in d["windows"]) == sorted(w["id"] for w in soul.ask(
              "windows")) and len(state()) == len(was[1]))
    if turn == 2:
        check("with one monitor each can be brought to the front", all_reachable)
        soul.shot("one-monitor")
        soul.ask("overview")
        time.sleep(0.4)
        soul.shot("one-monitor-overview")
        soul.ask("overview")
    if turn == 3:
        soul.ask("lock")
        time.sleep(1)
    viewer("create_output")
    if turn == 2:       # you looked around: what each monitor shows may be another one now
        check("the viewer comes back: each window has its place, size and desktop again",
              lambda: {n: w["box"][:2] for n, w in state().items()} == {n: p[0][:2] for n, p in was[1].items()}
              and [[d.strip("*") for d in desks(i)] for i in (0, 1)] == [[d.strip("*") for d in ds] for ds in was[0]])
        check("the tile behind the full screen window has its whole size when it is seen", tile_shown)
        soul.ask("focus", id=number("c"))
    else:
        check(f"viewer {turn + 1} comes{' while it is locked' if turn == 3 else ''}: all as it was", there_again)
check("still locked", lambda: soul.ask("state")["locked"])
soul.ask("reload")
time.sleep(1)
check("Super+R keeps the desktops", there_again)
for wrong in ({"x": 99}, {"x": 0}, {"place": "new", "name": "none"}):
    try:
        soul.ask("desktop", **wrong)
        check(f"refused: {wrong}", lambda: False, 0.1)
    except RuntimeError:
        check(f"refused: {wrong}", lambda: True)
soul.end()
with open(soul.log, encoding="utf-8", errors="replace") as f:
    log = f.read()
check_log = "Traceback" not in log
print("PASS" if check_log else "FAIL", "no error in the log")
print(len(failed) + (not check_log), "failed")
if failed or not check_log:
    print(log[-3500:])
sys.exit(bool(failed) or not check_log)

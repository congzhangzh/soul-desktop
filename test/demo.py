"""The README's films: a real Soul, used by a hand.
  python3 test/demo.py SOUL_COMMAND FOLDER      writes FOLDER/demo.webp and the other films, one for each function
                                                below (or only those named), and one picture of each scene

Every step of the hand is one picture, and the film's clock counts pictures: it is smooth on a slow machine too, and
the time an app needs to start is not in it."""
import os
import subprocess
import sys
import time

from hands import SHOTS, Soul, circle, dots, rows, tiles, wait

STEP = 50               # milliseconds for each picture while something moves
OVERVIEW, FILES, TERMINAL, EDITOR = range(4)        # the dock
film = []               # [file, milliseconds]
shots = 0
soul = Soul("demo", "headless")
frames = f"{soul.state}/frames"
os.makedirs(frames)
at = [640, 400]


def grab(ms=STEP):
    global shots
    shots += 1
    name = f"{frames}/{shots:04}.png"
    env = os.environ | {"WAYLAND_DISPLAY": soul.display()}
    subprocess.run(["grim", "-c", "-l", "1", name], env=env, check=True)
    film.append([name, ms])


def scene(name, ms):
    """Let the screen come to rest, and look at it for a while."""
    time.sleep(0.7)
    grab(ms)
    subprocess.run(["cp", film[-1][0], f"{SHOTS}/demo-{name}.png"], check=True)
    print(name, sum(ms for _, ms in film) / 1000, "s", flush=True)


def glide(x, y):
    """As a hand moves: slow, fast, slow."""
    x0, y0 = at
    steps = max(8, min(18, int(((x - x0) ** 2 + (y - y0) ** 2) ** 0.5 / 40)))
    for n in range(1, steps + 1):
        t = n / steps
        t = t * t * (3 - 2 * t)
        at[:] = round(x0 + (x - x0) * t), round(y0 + (y - y0) * t)
        soul.ask("point", x=at[0], y=at[1])
        time.sleep(0.03)
        grab()


def click(x, y):
    glide(x, y)
    film[-1][1] = 250
    soul.click(x, y)


def write(text, together=1):
    env = os.environ | {"WAYLAND_DISPLAY": soul.display()}
    for n in range(0, len(text), together):
        subprocess.run(["wtype", "--", text[n:n + together]], env=env, check=True)
        time.sleep(0.05)
        grab()


def key(name):
    subprocess.run(["wtype", "-k", name], env=os.environ | {"WAYLAND_DISPLAY": soul.display()}, check=True)


def windows():
    return soul.ask("windows")


def opened(number):
    if not wait(lambda: len(windows()) == number, 20):
        sys.exit(f"no window number {number}: {windows()}")
    time.sleep(1.5)         # its first picture may still be empty


def drag(win, x, y):
    """Take the window by its title bar to the place x, y."""
    left, top, wide, _ = win["box"]
    grip = wide // 3, 16
    glide(left + grip[0], top + grip[1])
    soul.ask("press")
    glide(x + grip[0], y + grip[1])
    soul.ask("release")
    grab(300)


def front():
    return next(w for w in windows() if w["focused"])


def app(number):
    return tiles(soul)[number][:2]


def cut(name):
    """What was filmed since the last cut is one film."""
    lengths = [part for picture, ms in film for part in ("-d", str(ms), picture)]
    subprocess.run(["img2webp", "-loop", "0", "-mixed", "-q", "80", "-m", "4", *lengths, "-o", f"{SHOTS}/{name}.webp"],
                   check=True, stdout=subprocess.DEVNULL)
    print(name, len(film), "pictures,", sum(ms for _, ms in film) / 1000, "s,",
          os.stat(f"{SHOTS}/{name}.webp").st_size, "bytes", flush=True)
    film.clear()


def two_apps():
    """What the hand finds when a film starts: the editor, and the terminal in front."""
    if not windows():
        for number, one in enumerate((EDITOR, TERMINAL), 1):
            click(*app(one))
            opened(number)
        drag(front(), 40, 60)
        drag(next(w for w in windows() if not w["focused"]), 520, 130)
    click(*app(TERMINAL))
    glide(640, 420)
    film.clear()


def circle_rows(number):
    """The circle's menu, opened by the hand: its rows without the heading."""
    click(*circle(soul))
    time.sleep(0.7)
    if not (found := rows(soul, circle(soul)[0] + 22 - 6, number + 1)[1:]):
        sys.exit("the circle's menu is not there")
    return found


def demo():
    scene("desktop", 1000)
    click(*app(TERMINAL))
    opened(1)
    scene("terminal", 400)
    write("soul rules | grep SUPER,", 2)
    key("Return")
    scene("rules", 1200)
    for name in ("maximized", "normal"):
        click(87, 14)           # the app's name in the bar
        time.sleep(0.4)
        menu = rows(soul, 75, 4)
        scene(f"menu-{name}", 500)
        click(menu[1][0] + 60, menu[1][1])
        scene(name, 700)
    drag(front(), 40, 60)

    click(*app(EDITOR))
    opened(2)
    scene("editor", 300)
    write("Soul is a small desktop in Python.\n\n", 2)
    write("Its rules are one file: change it, save it, and it is live.", 2)
    drag(front(), 520, 130)
    scene("two-windows", 1000)

    click(*app(FILES))
    opened(3)
    scene("files", 900)

    click(*app(OVERVIEW))
    scene("overview", 1400)
    _, top, wide, high = soul.ask("usable")
    click(wide * 3 // 4, top + high // 4)       # the second picture: the editor
    scene("chosen", 2000)
    print(len(dots(soul)), "apps run")


def rules():
    """A line saved in your own file is in Soul's menu at once."""
    two_apps()
    scene("rules-terminal", 500)
    write("clear; mkdir -p ~/.config/soul; cd ~/.config/soul", 4)
    key("Return")
    write("echo 'from soul_rules import *' > rules.py", 2)
    key("Return")
    write("""echo 'MENU.append(("My messages", lambda soul: soul.messages()))' >> rules.py""", 2)
    scene("rules-line", 1200)
    key("Return")
    time.sleep(1.5)
    scene("rules-saved", 600)
    click(30, 14)               # Soul's menu
    time.sleep(0.4)
    scene("rules-menu", 1500)
    x, y = rows(soul, 6, 5)[0]
    click(x + 60, y)
    scene("rules-chosen", 1500)
    soul.ask("messages")
    time.sleep(0.5)


def themes():
    """The circle's list of them, with the keys."""
    two_apps()
    menu = circle_rows(7)
    scene("themes-menu", 900)
    click(*menu[6])
    glide(at[0] - 330, at[1])
    scene("themes-list", 900)
    for name in ("dos", "win31", "win95", "win2000", "winxp", "solaris"):
        key("Down")
        key("Return")
        if not wait(lambda name=name: soul.ask("dock")["theme"] == name, 5):
            sys.exit(f"no theme {name}: {soul.ask('dock')}")
        scene(f"theme-{name}", 1600)
    soul.ask("dock", theme="soul")
    scene("theme-soul", 1200)
    key("Escape")


def dock():
    """Small, large, left, right, and back; the menu stays open."""
    two_apps()
    menu = circle_rows(7)
    scene("dock-menu", 700)
    for row, number, name in ((4, 0, "small"), (4, 2, "large"), (4, 1, "medium"), (5, 0, "left"), (5, 2, "right"),
                              (5, 1, "bottom")):
        click(circle(soul)[0] - 87 + 34 * number, menu[row][1])     # the menu makes room for a dock beside it
        scene(f"dock-{name}", 1000)
    key("Escape")


def debug():
    """Numbers about Soul, and a Soul inside this one."""
    two_apps()
    soul.ask("inspect")
    time.sleep(1.5)
    scene("debug-inspector", 1500)
    drag(front(), 420, 200)
    time.sleep(1)
    scene("debug-drag", 1500)
    before = len(windows())
    click(*circle_rows(7)[0])
    opened(before + 1)
    scene("debug-nest", 3000)
    soul.ask("inspect")


wait(lambda: len(tiles(soul)) == 4, 20)
time.sleep(1)
soul.ask("point", x=at[0], y=at[1])
for one in (demo, rules, themes, dock, debug):
    if one.__name__ in (sys.argv[3:] or one.__name__):
        one()
        cut(one.__name__)
soul.end()

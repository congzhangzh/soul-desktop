"""The README's demo: a real Soul, used by a hand, as one moving picture.
  python3 test/demo.py SOUL_COMMAND FOLDER      writes FOLDER/demo.webp, and one picture of each scene

Every step of the hand is one picture, and the film's clock counts pictures: it is smooth on a slow machine too, and
the time an app needs to start is not in it."""
import os
import subprocess
import sys
import time

from hands import SHOTS, Soul, dots, rows, tiles, wait

STEP = 50               # milliseconds for each picture while something moves
film = []               # [file, milliseconds]
soul = Soul("demo", "headless")
frames = f"{soul.state}/frames"
os.makedirs(frames)
at = [640, 400]


def grab(ms=STEP):
    name = f"{frames}/{len(film):04}.png"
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


wait(lambda: len(tiles(soul)) == 4, 20)
time.sleep(1)
soul.ask("point", x=at[0], y=at[1])
scene("desktop", 1000)
OVERVIEW, FILES, TERMINAL, EDITOR = range(4)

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

soul.end()
lengths = [part for name, ms in film for part in ("-d", str(ms), name)]
subprocess.run(["img2webp", "-loop", "0", "-mixed", "-q", "80", "-m", "4", *lengths, "-o", f"{SHOTS}/demo.webp"],
               check=True, stdout=subprocess.DEVNULL)
print(len(film), "pictures,", sum(ms for _, ms in film) / 1000, "s,", os.stat(f"{SHOTS}/demo.webp").st_size, "bytes")

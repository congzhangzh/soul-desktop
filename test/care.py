"""How Soul keeps and looks after itself: the lock, your own rules, new code while it runs, the doctor, the messages,
the programs that the dock keeps, a Soul in a Soul. In a window of an invisible outer Soul, as clicks.py.
  python3 test/care.py SOUL_COMMAND [PICTURE_FOLDER]      exit 1 when one check fails"""
import glob
import os
import subprocess
import time

programs = os.path.expanduser("~/.local/share/applications")
os.makedirs(programs, exist_ok=True)
with open(f"{programs}/kept.desktop", "w", encoding="utf-8") as own:
    own.write("[Desktop Entry]\nType=Application\nName=Kept\nExec=foot --app-id=kept\nIcon=utilities-terminal\n")
with open(f"{programs}/broken.desktop", "w", encoding="utf-8") as own:
    own.write("nothing that a program could read\n")

from hands import DARK, GREY, RUN, after, bar_menu, circle, circle_menu, pick, rows, still, tiles, wait  # noqa: E402
from pair import Pair, app, check, end, inner, keys, state, terminal  # noqa: E402

wait(lambda: tiles(inner), 10)
still(inner)
places = len(tiles(inner))
terminal()
terminal()


def unread():
    with open(f"{inner.state}/unread", encoding="utf-8") as f:
        return f.read()


password = os.environ.get("SOUL_TEST_PASSWORD")
if password:            # only where the user is made for this test: never try passwords on a real account
    inner.ask("lock")
    check("the lock hides everything", lambda: state()["locked"] and not tiles(inner))

    def field():
        """Is the lock's field there?"""
        pixel, wide, high = inner.picture()
        return any(pixel(wide // 2, y) == GREY for y in range(high // 2, high))

    def wrong():
        """Its red words below the field, when the password was checked."""
        pixel, wide, high = inner.picture()
        return any(r - b > 60 for y in range(high // 2, high - 40) for x in range(wide // 2 - 60, wide // 2 + 60)
                   for r, _, b in [pixel(x, y)])

    def locker():
        return subprocess.run(["pgrep", "-f", "/lock[.]py"], capture_output=True).stdout.split()

    wait(field, 10)
    still(inner)
    inner.shot("lock")
    keys("touch", "-k space", "typed", "-k Return", "-k Super_L")
    wait(wrong, 10)
    inner.shot("lock-wrong")
    check("a wrong password does not open it, no key goes past it",
          lambda: state()["locked"] and not state()["overview"] and not os.path.exists(os.path.expanduser("~/typed")))
    first = locker()
    subprocess.run(["pkill", "-f", "/lock[.]py"], check=True)
    wait(lambda: locker() not in ([], first) and field(), 10)
    check("without its program it stays locked", lambda: state()["locked"] and not tiles(inner))
    still(inner)
    keys(password, "-k Return")
    check("the password opens it", lambda: not state()["locked"] and len(tiles(inner)) > 0, 8)

    # a Soul that starts locked: what does it show, from its first picture on?
    os.environ["SOUL_LOCKED"] = "1"
    early = Pair("care-early", "headless")
    del os.environ["SOUL_LOCKED"]
    seen_first, until = [], time.monotonic() + 4
    while time.monotonic() < until:
        seen_first.append(state(early)["locked"] and not tiles(early))
    early.shot("lock-early")
    check("started locked, no picture shows the dock", lambda: len(seen_first) > 3 and all(seen_first))
    env = os.environ | {"WAYLAND_DISPLAY": early.display()}
    subprocess.run(["wtype", password, "-k", "Return"], env=env, check=True)
    check("and the password opens it", lambda: not state(early)["locked"] and len(tiles(early)) > 0, 8)
    early.end()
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
    wait(lambda: len(tiles(inner)) == places)       # it has drawn itself: so it knows how old its code is
    first = dock()[0]
    built = os.stat(f"{folder}/compositor.py")
    os.utime(f"{folder}/compositor.py")
    os.utime(f"{folder}/dock.py")
    time.sleep(1.5)     # it looks every 0.7 seconds
    check("but not with an older compositor", lambda: dock()[0] == first)
    menu = bar_menu(inner, 0, 5)
    inner.shot("new-version")
    check("then Soul's menu says that a new version waits", lambda: len(menu) == 5 and menu[4][1] - menu[0][1] > 100)
    inner.click(500, 400)

    # a theme that is saved shows at once: the title bars, which the compositor draws, and the bar, a part of its own
    with open(f"{folder}/theme.py", encoding="utf-8") as f:
        themes = f.read()

    def save_themes(text):
        with open(f"{folder}/theme.py", "w", encoding="utf-8") as f:
            f.write(text)

    def shows(*colours):
        """Are they all in the picture? Every fourth row is enough for a title bar."""
        pixel, wide, high = inner.picture()
        found = {pixel(x, y) for y in range(0, high, 4) for x in range(0, wide, 16)}
        return set(colours) <= found

    os.utime(f"{folder}/compositor.py", ns=(built.st_atime_ns, built.st_mtime_ns))
    check("with the old compositor.py back, the saved dock starts again", lambda: dock()[0] not in (None, first))
    inner.ask("dock", theme="win95")
    wait(lambda: len(tiles(inner)) == places, 10)
    time.sleep(1.5)     # the circle and the messages looked too
    pid = dock()[0]
    save_themes(themes + "\nTHEMES['win95'] |= {'title': '#123456', 'face': '#345612'}\n"
                "THEMES['own'] = THEMES['win95']\n")
    check("a saved theme shows at once, in title bars and in the bar",
          lambda: shows((0x12, 0x34, 0x56), (0x34, 0x56, 0x12)) and dock()[0] not in (None, pid), 10)
    inner.shot("theme-saved")
    check("a new theme can be chosen", lambda: inner.ask("dock", theme="own")["theme"] == "own")
    time.sleep(1.5)
    save_themes(themes + "\nthis does not load\n")
    pid = dock()[0]
    check("a theme with a mistake changes nothing",
          lambda: "this does not load" in open(inner.log, encoding="utf-8").read())
    time.sleep(1.5)
    check("and the dock stays", lambda: inner.ask("dock")["theme"] == "own" and dock()[0] == pid)
    save_themes(themes)
    check("without it, Soul's own look is back", lambda: inner.ask("dock")["theme"] == "soul")
    inner.ask("dock", theme="soul")
    time.sleep(1.5)     # the dock, the circle and the messages start again
    wait(lambda: len(tiles(inner)) == places, 10)
    still(inner)

    # the doctor in the circle's menu
    with open(f"{folder}/doctor.py", encoding="utf-8") as f:
        doctor = f.read()

    def doctors():
        return subprocess.run(["pgrep", "-f", f"{folder}/doctor.py"], stdout=subprocess.DEVNULL).returncode == 0

    def is_well(picture, code=doctor):
        """Open its page; is a row lit, so one that copies a command?"""
        with open(f"{folder}/doctor.py", "w", encoding="utf-8") as f:
            f.write(code)
        pick(inner, circle_menu(inner, 16), 12)
        hangs = code is HANGS and wait(doctors, 3)
        hangs = not wait(lambda: not doctors(), 1 if hangs else 12)
        still(inner)
        inner.shot(picture)
        pixel, _, height = inner.picture()
        x = circle(inner)[0] + 16
        dark = [y for y in range(inner.ask("usable")[1], height) if pixel(x, y) == DARK]
        return hangs, len(dark) > 45        # the heading alone, or with a lit row under it

    HANGS = "import time\ntime.sleep(60)\n"
    check("the doctor in the menu: something needs a look", lambda: is_well("doctor-look")[1], 0.1)
    keys("-k Return")
    inner.shot("doctor-copied")
    keys("-k Escape")
    check("Escape closes its page", lambda: not rows(inner, circle(inner)[0] + 16, 8))
    pasted, windows = f"{RUN}/pasted", len(inner.ask("windows"))
    inner.ask("launch", command=f"foot sh -c 'cat > {pasted}'")
    wait(lambda: len(inner.ask("windows")) > windows)
    still(inner)
    keys("-M ctrl -M shift -k v -m shift -m ctrl", "-k Return")
    wait(lambda: os.path.getsize(pasted))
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
    pick(inner, circle_menu(inner, 16), 13)
    check("the circle loads it", lambda: "never heard of" in door("nothing"))
    check("the windows are the same, in the same process", lambda: windows and inner.ask("state") == own
          and [(w["id"], w["box"]) for w in inner.ask("windows")] == windows and os.path.exists(f"/proc/{pid}"))
    check("Soul says so", lambda: os.path.exists(said) and "new code" in open(said, encoding="utf-8").read())
    still(inner)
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
    first = dock()[0]
    check("Soul loads again", lambda: door("reload") == "ok")
    time.sleep(1.5)
    check("and a dock that is not newer goes on", lambda: dock()[0] == first)
    check("and its last error goes", lambda: unread() == "0", 12)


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
    after(inner, lambda: inner.ask("point", x=300, y=300))


def tile_menu(number, *more):
    away()
    wait(lambda: tiles(inner)[number])      # the dock moves when a window went, a little after the window
    still(inner)
    x, y, _ = tiles(inner)[number]
    after(inner, lambda: inner.ask("click", x=x, y=y, side="right"), 2)
    if more:
        inner.shot(more[0])


for win in inner.ask("windows"):
    inner.ask("close", id=win["id"])
wait(lambda: not inner.ask("windows"))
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
tile_menu(-1, "dock-keep")
keys("-k Down", "-k Down", "-k Return")
check("right click, Keep in the dock", lambda: (kept() or [])[-1:] == ["kept.desktop"] and len(kept()) == places)
away()
inner.shot("dock-kept")
check("its window belongs to that tile", lambda: len(tiles(inner)) == places + 1 and tiles(inner)[-1][2])


def carry(start, goal):
    """A tile of the dock, by hand, from one place to another."""
    inner.ask("point", x=start[0], y=start[1])
    time.sleep(0.1)
    inner.ask("press")
    for step in range(1, 11):
        inner.ask("point", **{k: a + (b - a) * step // 10 for k, a, b in zip("xy", start, goal, strict=True)})
        time.sleep(0.03)
    inner.shot("dock-carried")
    inner.ask("release")


still(inner)
order, open_now = kept(), len(inner.ask("windows"))
carry(tiles(inner)[-1][:2], tiles(inner)[1][:2])
check("a tile dragged to the first place stays there", lambda: kept() == [order[-1], *order[:-1]])
away()
check("the dock shows it there, and nothing was clicked", lambda: [t[2] for t in tiles(inner)].index(True) == 1
      and len(inner.ask("windows")) == open_now)
inner.ask("dock", side="left")
time.sleep(1)
top = inner.ask("usable")[1]
at = [(32, top + (600 - top) // 2 + 64 * n - 32 * places) for n in range(places + 1)]
carry(at[1], (32, 590))
check("at a side too, and beyond the last place it is the last", lambda: kept() == order)
inner.ask("dock", side="bottom")
away()
wait(lambda: len(tiles(inner)) == places + 1)
still(inner)
inner.ask("close", id=app()["id"])
check("and it stays when the window is gone", lambda: not inner.ask("windows")
      and len(tiles(inner)) == places + 1 and not tiles(inner)[-1][2])
inner.click(*tiles(inner)[-1][:2])
check("a click opens it", lambda: [w["app"] for w in inner.ask("windows")] == ["kept"])
new = subprocess.run(["pgrep", "-nf", "app-id=kept"], capture_output=True).stdout.decode().strip()
with open(f"/proc/{new}/environ", "rb") as own:
    given = own.read()
check("and hands on nothing that is the dock's alone", lambda: b"HOME=" in given and b"LD_PRELOAD=" not in given)
away()
inner.ask("dock", theme="dos")
inner.ask("dock", theme="soul")
check("a new theme leaves the list alone", lambda: (kept() or [])[-1:] == ["kept.desktop"])
saved = os.path.expanduser("~/.config/soul/dock.json")
with open(saved, encoding="utf-8") as own:
    text = own.read()
check("the list is in your own file", lambda: "kept.desktop" in text)
with open(saved, "w", encoding="utf-8") as own:
    own.write(text.replace('"kept.desktop"', '"gone.desktop", "broken.desktop", 5, "kept.desktop"'))


class Nested(type(inner)):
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


def nest(soul, how=None):
    before = nested()
    how() if how else pick(soul, circle_menu(soul, 16), 14)
    if not wait(lambda: nested() - before, 10):
        return None
    new = Nested((nested() - before).pop())

    def ready():
        x, y = circle(new)
        new.ask("point", x=x, y=y)
        return tiles(new) and new.ask("under")["part"] == "soul-circle"

    wait(ready, 10)
    return new


apps = len(inner.ask("windows"))
first = nest(inner)
check("the circle starts a Soul inside this one", lambda: first and len(inner.ask("windows")) == apps + 1)
check("a new start has it too, and passes over what is gone or broken", lambda: len(tiles(first)) == places + 1)
first.shot("dock-new-start")
with open(saved, "w", encoding="utf-8") as own:
    own.write(text)
deeper = first and nest(first)
check("and that one a Soul inside itself", lambda: deeper and len(first.ask("windows")) == 1)
deepest = deeper and nest(deeper, lambda: deeper.ask("nest"))      # so low that its menu scrolls
check("three levels deep too", lambda: deepest and len(deeper.ask("windows")) == 1)
for soul in filter(None, (deepest, deeper, first)):
    soul.ask("quit")
    wait(lambda soul=soul: soul.state not in nested())
check("and they are gone again", lambda: len(inner.ask("windows")) == apps)
check("their tile too", lambda: len(tiles(inner)) == places + 1)
tile_menu(places, "dock-remove")
keys("-k Down", "-k Down", "-k Return")
away()
check("Remove from the dock: it moves behind the line", lambda: "kept.desktop" not in kept()
      and len(tiles(inner)) == places + 1)
inner.ask("close", id=app()["id"])
check("and goes with its window", lambda: len(tiles(inner)) == places)
end()

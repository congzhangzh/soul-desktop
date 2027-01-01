"""The title bar that Soul draws, its three buttons, and the menu of layouts, by mouse and on real pixels.
  python3 test/titlebar.py SOUL_COMMAND [PICTURE_FOLDER]      exit 1 when one check fails"""
import socket
import struct
import sys
import time

from hands import RUN, Soul, bar_menu, wait

failed = []
# The three buttons, and the one under the pointer; in the title bar of another window they are PALE.
LOOKS = {"soul": ("a6a6b0",) * 3 + ("dcdce2",) * 3, "dos": ("aaaaaa",) * 3 + ("55ffff",) * 3,
         "win95": ("c0c0c0",) * 3 + ("cccccc",) * 3, "winxp": ("ece9d8",) * 3 + ("c1d2ee",) * 3,
         "win7": ("d2624b",) + ("c5d9ee",) * 2 + ("f08a6c",) + ("e9f4ff",) * 2,
         "vista": ("c4452f",) + ("b9cccf",) * 2 + ("ee7a5c",) + ("e2f4f7",) * 2,
         "win8": ("c75050",) + ("6fb4f2",) * 2 + ("e04343",) + ("a5d2fa",) * 2,
         "win10": ("ffffff",) * 3 + ("f1707a",) + ("e5e5e5",) * 2,
         "win11": ("f3f3f3",) * 3 + ("e0665c",) + ("dcdcde",) * 2,
         "next": ("aaaaaa",) * 3 + ("d0d0d0",) * 3, "motif": ("c4c4c4",) * 3 + ("d6d6d6",) * 3,
         "wmaker": ("aaaaaa",) * 3 + ("c4c4cc",) * 3,
         "gnome": ("d6d6da",) * 3 + ("f8f8fa",) * 3,
         "mac": ("e8604f", "e9b23a", "4db35a", "f59a8d", "f6d27c", "8ad394")}
PALE = "8a8a94"
BAR, FACE = (0xCC, 0xCC, 0xD4), (0xB4, 0xB4, 0xBC)      # the active title bar; a menu
OWN = ("import gi; gi.require_version('Gtk', '4.0'); from gi.repository import Gtk, GLib; w = Gtk.Window(title='own',"
       " default_width=500, default_height=300); w.set_titlebar(Gtk.HeaderBar()) if {} else None; w.present();"
       " GLib.MainLoop().run()")


def check(what, ready, seconds=5):
    good = wait(ready, seconds)
    print("PASS" if good else "FAIL", what, flush=True)
    if not good:
        failed.append(what)


soul = Soul("titlebar", "headless")
wait(lambda: soul.ask("usable")[1] > 0 and soul.ask("usable")[3] < 690, 8)       # the bar and the dock are there
area = soul.ask("usable")


def win(number=-1):
    return soul.ask("windows")[number]


def opened(command):
    count = len(soul.ask("windows"))
    soul.ask("launch", command=command)
    wait(lambda: len(soul.ask("windows")) == count + 1, 10)
    time.sleep(0.4)


def lights(number=-1, theme="soul"):
    """What each of the three buttons is on the screen: a "disc", a "lighter" one, "pale", or its colours."""
    x, y = win(number)["box"][:2]
    pixel = soul.picture()[0]

    def like(seen, wanted):
        return all(abs(a - b) <= 4 for a, b in zip(seen, bytes.fromhex(wanted), strict=True))

    def one(i):
        middle = x + 14 + 20 * i
        seen = pixel(middle, y + 9)             # above the sign
        if any(pixel(middle + a, y + b) != pixel(middle + 10, y + b) for a in (-7, 6) for b in (7, 20)):
            return "not round"                  # there is the bar in the four corners
        looks = {"disc": LOOKS[theme][i], "lighter": LOOKS[theme][i + 3], "pale": PALE}
        return next((name for name, wanted in looks.items() if like(seen, wanted)), seen)
    return [one(i) for i in range(3)]


def signs():
    """How dark the cross, the line and one of the two corners are."""
    x, y = win()["box"][:2]
    pixel = soul.picture()[0]
    return [max(pixel(x + dx, y + dy)) for dx, dy in ((14, 14), (34, 14), (56, 11))]


def point(dx, dy):
    x, y = win()["box"][:2]
    soul.ask("point", x=x + dx, y=y + dy)


def click(dx, dy, times=1):
    point(dx, dy)
    for _ in range(times):
        soul.ask("press")
        soul.ask("release")


def menu():
    """Is the menu of layouts under the active window's green button?"""
    x, y = win()["box"][:2]
    return soul.picture()[0](x + 40 + 4, y + 28 + 4) == FACE


def open_menu():
    """The pointer comes to the green button from somewhere else."""
    point(400, 200)
    point(54, 14)
    wait(menu, 2)


def cell(number):
    return 40 + 6 + 50 * (number % 4) + 25, 28 + 6 + 38 * (number // 4) + 19


opened("foot -o resize-by-cells=no")
first = win()["id"]
check("a terminal leaves its title bar to Soul", lambda: win()["bar"] and lights() == ["disc"] * 3)
check("each button has its sign, without the pointer", lambda: max(signs()) < 0x60)
normal = win()["box"]
words = [soul.picture()[0](normal[0] + x, normal[1] + 14) for x in range(200, normal[2] - 200)]
check("with its title in the middle", lambda: any(pixel != BAR for pixel in words))
soul.shot("titlebar")
click(300, 14, times=2)
check("a double click on the bar fills the screen", lambda: win()["mode"] == "maximized" and win()["box"] == area)
time.sleep(0.5)
click(300, 14, times=2)
check("another brings it back", lambda: win()["mode"] == "normal" and win()["box"] == normal)
point(14, 14)
check("the button under the pointer is lighter, only that one", lambda: lights() == ["lighter", "disc", "disc"])
time.sleep(0.8)
check("no menu over the red one", lambda: not menu())
point(54, 14)
check("over the green one the menu of layouts opens", menu)
point(*cell(1))
time.sleep(0.2)
soul.shot("layout-menu")
point(400, 300)
check("and goes when the pointer leaves it", lambda: not menu())
for number, place in enumerate(("left", "right", "top", "bottom", "top left", "top right", "bottom left",
                                "bottom right", "maximized")):
    open_menu()
    click(*cell(number))
    check(f"one click in it: {place}", lambda place=place: place in (win()["tile"], win()["mode"]) and not menu(), 2)
    soul.ask("tile", id=first, place="normal")
    wait(lambda: win()["box"] == normal, 2)
x, y, w, h = area
soul.ask("tile", id=first, place="top")
check("the upper half", lambda: win()["box"] == [x + 8, y + 8, w - 16, (h - 24) // 2])
soul.ask("tile", id=first, place="normal")
wait(lambda: win()["box"] == normal, 2)
click(54, 14)
check("a click on the green button is full screen, without a bar", lambda: win()["mode"] == "fullscreen"
      and win()["box"] == [0, 0, 1280, 720] and lights()[0] != "disc")
time.sleep(0.6)
check("and brings no menu", lambda: soul.picture()[0](45, 33) != FACE)
soul.ask("fullscreen", id=first)
check("the bar comes back after it, under the pointer", lambda: win()["box"] == normal
      and lights() == ["disc", "disc", "lighter"])
open_menu()
click(*cell(9))
check("the menu has full screen too", lambda: win()["mode"] == "fullscreen")
soul.ask("fullscreen", id=first)
click(34, 14)
check("the yellow button minimizes", lambda: win()["minimized"])
soul.ask("focus", id=first)

opened("foot -o resize-by-cells=no")
second = win()["id"]
soul.ask("move", id=second, x=600, y=300)
check("the pointer raises the buttons of another window", lambda: lights(0) == ["disc", "lighter", "disc"])
point(400, 200)
check("else they are pale", lambda: lights(0) == ["pale"] * 3 and lights() == ["disc"] * 3)
open_menu()
click(*cell(10))
check("left & right: this one and the one used before it", lambda: [(win(i)["id"], win(i)["tile"]) for i in (-1, -2)]
      in ([(second, "left"), (first, "right")], [(first, "right"), (second, "left")]))
time.sleep(0.4)
soul.shot("left-right")
soul.ask("focus", id=second)
opened("foot -o resize-by-cells=no")
opened("foot -o resize-by-cells=no")
soul.ask("tile", place="quarters")
check("four quarters", lambda: sorted(win(i)["tile"] for i in range(4))
      == ["bottom left", "bottom right", "top left", "top right"])
time.sleep(0.4)
soul.shot("quarters")
rows = bar_menu(soul, 1, 4)
soul.shot("menu-app-layouts")
if rows:                # the second picture, in the first row of them
    soul.click(rows[3][0] + 10, rows[3][1] + 14 + 4 + 19)
check("the app's menu in the bar has the same pictures", lambda: win()["tile"] == "right")
click(14, 14)
check("the red button closes", lambda: len(soul.ask("windows")) == 3)


def bars():
    """On the screen, in the newest window's own place: how many bars of Soul, and how many lines with the title."""
    x, y, w, _ = win()["box"]
    pixel = soul.picture()[0]

    def runs(rows):
        return sum(now and not before for before, now in zip([False, *rows], rows, strict=False))

    beside = [pixel(x + w // 4, y + down) == BAR for down in range(80)]
    middle = [any(max(pixel(across, y + down)) < 0x70 for across in range(x + w // 2 - 16, x + w // 2 + 16))
              for down in range(4, 80)]
    return runs(beside), runs(middle)


for header, bar in ((True, False), (False, True)):
    opened(f'/usr/bin/python3 -c "{OWN.format(header)}"')
    check(f"a GTK program {'with a header bar of its own keeps it' if header else 'without one gets ours'}",
          lambda bar=bar: win()["title"] == "own" and win()["bar"] == bar)
    soul.shot(f"gtk-{'own' if header else 'ours'}")
    check("and the screen shows one bar, not two and not none", lambda bar=bar: bars() == (1 if bar else 0, 1))

for wish, mode in (("maximize", "maximized"), ("fullscreen", "fullscreen")):        # before its window is open
    opened(f'/usr/bin/python3 -c "{OWN.format(False).replace("w.present()", f"w.{wish}(); w.present()")}"')
    check(f"a program that opens with the wish {wish}", lambda mode=mode: win()["mode"] == mode)
    soul.ask(wish, id=win()["id"])
    check("and it has a size to come back to", lambda: win()["mode"] == "normal" and 100 < win()["box"][2] < 900)
    soul.ask("close", id=win()["id"])
    time.sleep(0.5)


def answers():
    """"Who draws the bar here?", asked twice by one program: 2 is Soul, 1 the program. In Wayland's own words."""
    def say(to, what, body):
        door.sendall(struct.pack("<II", to, 8 + len(body) << 16 | what) + body)

    def heard(last):
        """(from, what, body) of each word up to the answer to last"""
        while True:
            who, head = struct.unpack("<II", door.recv(8, socket.MSG_WAITALL))
            if who == last:
                door.recv((head >> 16) - 8, socket.MSG_WAITALL)
                return
            yield who, head & 0xFFFF, door.recv((head >> 16) - 8, socket.MSG_WAITALL) if head >> 16 > 8 else b""

    with socket.socket(socket.AF_UNIX) as door:
        door.settimeout(5)
        door.connect(f"{RUN}/{soul.display()}")
        say(1, 1, struct.pack("<I", 2))         # the registry, then "done?"
        say(1, 0, struct.pack("<I", 3))
        kind = b"org_kde_kwin_server_decoration_manager\0"
        number = next(body[:4] for who, what, body in list(heard(3)) if who == 2 and kind in body)
        for new in 4, 5:
            say(2, 0, number + struct.pack("<I", len(kind)) + kind.ljust(-(-len(kind) // 4) * 4, b"\0")
                + struct.pack("<II", 1, new))
        say(1, 0, struct.pack("<I", 6))
        return {who: struct.unpack("<I", body)[0] for who, what, body in heard(6) if who in (4, 5)}


check("GTK hears that Soul draws the bar, and a program that asks itself, as Ghostty does, keeps its own",
      lambda: answers() == {4: 2, 5: 1})
for name in ("dos", "win95", "winxp", "vista", "win7", "win8", "win10", "win11", "motif", "next",
             "mac", "gnome", "wmaker", "soul"):
    soul.ask("dock", theme=name)
    time.sleep(0.5)
    soul.shot(f"theme-{name}")
    check(f"the buttons in the colours of {name}", lambda name=name: lights(theme=name) == ["disc"] * 3)
soul.ask("overview")
time.sleep(0.4)
soul.shot("overview-bars")
soul.ask("overview")
soul.ask("reload")
check("Super+R keeps them", lambda: lights() == ["disc"] * 3)
open_menu()
check("and the menu", menu)
soul.end()
with open(soul.log, encoding="utf-8", errors="replace") as f:
    log = f.read()
check("no error in the log", lambda: "Traceback" not in log, 0.1)
print(len(failed), "failed")
if failed:
    print(log[-2500:])
sys.exit(bool(failed))

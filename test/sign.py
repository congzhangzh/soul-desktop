"""The sign that something records: on every monitor, above whatever a program or Soul itself shows, the lock too. Grey
for the remote desktop's server alone, red for all else, also for a program that only says it is that server. Seen on
the screen's own pixels, on two monitors.
  python3 test/sign.py SOUL_COMMAND [PICTURE_FOLDER]      exit 1 when one check fails"""
import json
import os
import subprocess
import sys
import time

from hands import DARK, GREY as MENU, RUN, Soul, circle, wait

RED, GREY, WHITE = (0xE6, 0x1E, 0x1E), (0x8A, 0x8A, 0x92), (0xFF, 0xFF, 0xFF)
WIDE = 1280         # each monitor
COVER = f"{RUN}/sign-cover.py"
with open(COVER, "w", encoding="utf-8") as program:
    program.write('''
import sys
import gi
gi.require_version("Gdk", "4.0")
gi.require_version("Gtk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
from gi.repository import Gdk, GLib, Gtk, Gtk4LayerShell as Layer
how = sys.argv[1]
def show(app, monitor):
    window = Gtk.Window(application=app)
    if how == "layer":          # as a panel or a screen locker does: above all windows, on all of the monitor
        Layer.init_for_window(window)
        Layer.set_layer(window, Layer.Layer.OVERLAY)
        Layer.set_monitor(window, monitor)
        Layer.set_exclusive_zone(window, -1)
        for edge in Layer.Edge.TOP, Layer.Edge.LEFT, Layer.Edge.RIGHT, Layer.Edge.BOTTOM:
            Layer.set_anchor(window, edge, True)
    else:
        window.fullscreen_on_monitor(monitor)
    window.present()
    if how == "menu":
        face = Gtk.Box()
        window.set_child(face)
        menu = Gtk.Popover(child=Gtk.Box(width_request=300, height_request=200), has_arrow=False, autohide=False)
        menu.set_parent(face)
        at = Gdk.Rectangle()
        at.x, at.y, at.width, at.height = 1130, 0, 1, 1
        menu.set_pointing_to(at)
        GLib.timeout_add(700, menu.popup)
def up(app):
    css = Gtk.CssProvider()
    css.load_from_string("window { background: #00ff00; } "
                         "popover > contents { background: #0000ff; border: none; border-radius: 0; }")
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, 800)
    one, two = Gdk.Display.get_default().get_monitors()
    show(app, two)          # the main one last: a new window opens there, and its full screen window would step aside
    GLib.timeout_add(1000, show, app, one)
app = Gtk.Application(application_id="soul.test.cover")
app.connect("activate", up)
app.run()
''')
failed = []


def check(what, ready, seconds=3.0):
    good = wait(ready, seconds)
    print("PASS" if good else "FAIL", what, flush=True)
    if not good:
        failed.append(what)
        soul.shot(f"sign-failed-{len(failed)}")
    return good


told = f"{RUN}/sign-told"       # what PipeWire says
os.makedirs(f"{RUN}/sign-fake", exist_ok=True)
open(told, "w", encoding="utf-8").close()
with open(f"{RUN}/sign-fake/pw-dump", "w", encoding="utf-8") as script:
    script.write(f"#!/bin/sh\nexec tail -n +1 -f {told}\n")
os.chmod(f"{RUN}/sign-fake/pw-dump", 0o755)
os.environ["PATH"] = f"{RUN}/sign-fake:{os.environ['PATH']}"
os.environ["WLR_HEADLESS_OUTPUTS"] = "2"
soul = Soul("sign", "desktop")
wait(lambda: soul.ask("usable")[1] >= 28 and soul.ask("usable")[3] < 690, 10)
TOP = soul.ask("usable")[1]      # 28, or more with a taller font: then the sign in the bar is as much lower


def sign(monitor, pixel):
    """What the corner of this monitor shows: the dot's colour with its light ring around it, else None."""
    x = WIDE * monitor + WIDE - 16
    for y in {14, TOP - 14}:
        if all(pixel(x + a, y + b) == WHITE for a, b in ((-6, 0), (5, 0), (0, -6), (0, 5))):
            return {RED: "red", GREY: "grey"}.get(pixel(x, y))
    return None


def signs():
    pixel, width, _ = soul.picture()
    return [sign(i, pixel) for i in range(width // WIDE)]


def both(colour):
    return lambda: signs() == [colour] * 2


def watcher(*how, name=sys.executable):
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "watcher.py")
    return subprocess.Popen([name, path, *how], executable=sys.executable,
                            env=os.environ | {"WAYLAND_DISPLAY": soul.display()})


def end(process):
    process.kill()
    process.wait()


def covered(monitor):
    """What a program shows beside the sign: green its window, blue its menu."""
    return {(0, 255, 0): "window", (0, 0, 255): "menu"}.get(soul.picture()[0](WIDE * monitor + WIDE - 4, 14))


def tell(*objects):
    with open(told, "a", encoding="utf-8") as f:
        f.write(json.dumps(objects) + "\n")


def sound(number, pid, name):
    """A program that hears the computer's sound: PipeWire knows its process, the name is its own word."""
    return [{"id": number, "type": "PipeWire:Interface:Client", "info": {"props": {
                "application.name": name, "application.process.binary": name, "pipewire.sec.pid": pid}}},
            {"id": number + 1, "type": "PipeWire:Interface:Node", "info": {"state": "running", "props": {
                "media.class": "Stream/Input/Audio", "client.id": number}}},
            {"id": number + 2, "type": "PipeWire:Interface:Link", "info": {
                "output-node-id": 10, "input-node-id": number + 1}}]


# who has it grey
time.sleep(1.5)
check("nothing records: no sign", both(None))
server = watcher("new", "server")
check("the remote desktop's server alone: grey on both monitors", both("grey"))
time.sleep(0.5)             # the bar makes room for it
soul.shot("sign-grey")
speaker = {"id": 10, "type": "PipeWire:Interface:Node", "info": {"props": {"media.class": "Audio/Sink"}}}
tell(speaker, *sound(20, server.pid, "server"))
check("it takes the sound too", lambda: list(soul.ask("state")["watched"].values()).count(["sound"]) == 1)
time.sleep(0.6)
check("still grey", both("grey"), 0.1)
tell(*sound(30, server.pid + 100000, "server"))
check("another program under its name takes the sound: red", both("red"), 2)
tell(*({"id": number, "info": None} for number in (30, 31, 32)))
check("without that one grey again", both("grey"))
began = time.monotonic()
recorder = watcher("new", name="freerdp-shadow-cli")
if check("a second recorder: red", both("red"), 5):
    took = time.monotonic() - began
    check(f"within 2 seconds: {took:.1f}", lambda: took < 2, 0.1)
end(recorder)
check("after it grey again", both("grey"), 5)
liar = watcher("none", "server")
check("a second one that says it is the server: red, for one of them is not", both("red"))
end(liar)
check("without it grey again", both("grey"))
tell(*({"id": number, "info": None} for number in (20, 21, 22)))
end(server)
check("the server ended: no sign", both(None), 5)

# what lies above it: nothing
recorder = watcher("old")
check("a recorder: red on both monitors", both("red"))
soul.shot("sign-red")
place = WIDE - 16, 14
soul.ask("point", x=place[0], y=place[1])
check("the pointer meets the bar below it", lambda: soul.ask("under")["part"] == "soul-menubar")
time.sleep(0.5)             # the bar makes room for it
soul.click(*place)
check("a click there opens the list", lambda: soul.picture()[0](place[0] - 10, 36) in (MENU, DARK)
      and both("red")())
soul.shot("sign-list")
soul.click(300, 400)


def there(how):
    """Soul puts every panel on its main monitor."""
    return [covered(0), covered(1)] == {"layer": ["window", None]}.get(how, [how] * 2)


def cover(how, what):
    before = len(soul.ask("windows"))
    program = subprocess.Popen([sys.executable, COVER, how], env=os.environ | {
        "WAYLAND_DISPLAY": soul.display(), "LD_PRELOAD": "libgtk4-layer-shell.so.0", "GSK_RENDERER": "cairo"})
    check(f"{what} is there", lambda: there(how), 8)
    time.sleep(0.5)
    check(f"{what}: red above it", lambda: there(how) and both("red")())
    soul.shot(f"sign-{how}")
    if how == "window":
        soul.ask("point", x=2 * WIDE - 16, y=14)
        check("the pointer meets the window below it", lambda: soul.ask("under")["window"])
    end(program)
    wait(lambda: len(soul.ask("windows")) == before)


cover("window", "a full screen window on each monitor")
cover("menu", "a program's menu in the corner")
cover("layer", "a program's panel over everything")
for do in ("overview", "circle", "messages"):
    if do == "circle":
        soul.click(*circle(soul))
    else:
        soul.ask(do)
    time.sleep(1)
    check(f"the {do}: red", both("red"))
    soul.shot(f"sign-{do}")
    if do == "circle":
        soul.click(300, 400)
    else:
        soul.ask(do)
    time.sleep(0.4)
soul.ask("inspect")
soul.ask("launch", command="foot")
wait(lambda: soul.ask("windows"), 10)
soul.ask("fullscreen")
time.sleep(1.5)
check("the inspector's frame: red", both("red"))
soul.ask("fullscreen")
soul.ask("inspect")


def bare():
    """Is the bar gone, and is the sign there all the same?"""
    seen = soul.picture()[0]
    return min(seen(WIDE - 60, 4)) < 0x90 and [sign(i, seen) for i in (0, 1)] == ["red"] * 2


# Soul starts it again after half a second, which a slow computer misses: without its file it stays away
code = next(word for line in subprocess.run(["pgrep", "-af", "/dock[.]py"], capture_output=True, text=True,
            encoding="utf-8").stdout.splitlines() for word in line.split() if word.endswith("/dock.py"))
os.rename(code, f"{code}.away")
subprocess.run(["pkill", "-KILL", "-f", "/dock[.]py"])
check("the dock was ended, the bar is gone: red", bare, 5)
os.rename(f"{code}.away", code)
check("the dock is back: red over its bar", lambda: soul.ask("usable")[1] == TOP and both("red")(), 10)
soul.ask("lock")
wait(lambda: subprocess.run(["pgrep", "-f", "/lock[.]py"], capture_output=True).returncode == 0)
time.sleep(1)
check("the lock: red", both("red"))
soul.shot("sign-lock")
subprocess.run(["pkill", "-f", "/lock[.]py"], check=True)
check("the lock without its program: red", both("red"))
password = os.environ.get("SOUL_TEST_PASSWORD")
if password:
    wait(lambda: subprocess.run(["pgrep", "-f", "/lock[.]py"], capture_output=True).returncode == 0)
    time.sleep(1)
    env = os.environ | {"WAYLAND_DISPLAY": soul.display()}
    subprocess.run(["wtype", password, "-k", "Return"], env=env, check=True)
    check("the lock opens", lambda: not soul.ask("state")["locked"], 8)

# monitors change, and the code
soul.ask("monitors", name="HEADLESS-2", place="main")
check("the other monitor is the main one: red on both", both("red"))
soul.ask("monitors", name="HEADLESS-1", place="main")
subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "viewer.py"), "output",
                "HEADLESS-2", "unplug"], check=True, stdout=subprocess.DEVNULL)
check("one monitor went: red on the other", lambda: signs() == ["red"])
subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "viewer.py"),
                "create_output"], check=True, stdout=subprocess.DEVNULL)
check("a new one has it too", both("red"))
soul.ask("reload")
time.sleep(1)
check("after Super+R: red", both("red"))
end(recorder)
check("the recorder ended: no sign", both(None), 5)
soul.end()
with open(soul.log, encoding="utf-8", errors="replace") as f:
    log = f.read()
check_log = "Traceback" not in log
print("PASS" if check_log else "FAIL", "no error in the log")
print(len(failed) + (not check_log), "failed")
if not check_log or failed:
    print(log[-2500:])
sys.exit(bool(failed) or not check_log)

"""Drag and drop: from a program to itself, to its other window, to another program.
  python3 test/drag.py SOUL_COMMAND [PICTURE_FOLDER]      exit 1 when one check fails"""
import json
import os
import subprocess
import sys
import time

DONE = os.path.expanduser("~/dropped")

if sys.argv[1:2] == ["program"]:        # the program itself: this file again, with its name; a source, a target, a text
    import gi
    gi.require_version("Gdk", "4.0")
    gi.require_version("Gtk", "4.0")
    from gi.repository import Gdk, Gio, GLib, GObject, Gtk

    def did(what):
        with open(DONE, "a", encoding="utf-8") as f:
            f.write(json.dumps(what) + "\n")

    def label(words, colour):
        style = Gtk.CssProvider()
        style.load_from_data(f".{words} {{ background: {colour}; }}", -1)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), style, 800)
        return Gtk.Label(label=words, css_classes=[words], width_request=100, height_request=160)

    def window(title):
        line = Gtk.Box()
        files = Gdk.FileList.new_from_list([Gio.File.new_for_path("/etc/passwd")])
        for words, value in (("text", "a word"), ("file", files)):
            source, box = Gtk.DragSource(), label(words, "#d0e0ff")
            source.connect("prepare", lambda *_, value=value: Gdk.ContentProvider.new_for_value(value))
            source.connect("drag-end", lambda *_: did([title, "over"]))
            click = Gtk.GestureClick()
            click.connect("released", lambda *_, words=words: did([title, "click", words]))
            box.add_controller(source)
            box.add_controller(click)
            line.append(box)
        target, box = Gtk.DropTarget(actions=Gdk.DragAction.COPY), label("target", "#d0ffd0")
        target.set_gtypes([Gdk.FileList, GObject.TYPE_STRING])
        target.connect("drop", lambda _, value, x, y: did(
            [title, "drop", value if isinstance(value, str) else [f.get_path() for f in value.get_files()]]) or True)
        box.add_controller(target)
        line.append(box)
        text = Gtk.TextView(width_request=100)
        text.get_buffer().set_text("one two three four")
        text.get_buffer().connect("notify::has-selection", lambda b, _: did([title, "selected", b.props.has_selection]))
        line.append(text)
        Gtk.Window(title=title, child=line).present()

    for title in sys.argv[2:]:
        window(title)
    GLib.MainLoop().run()

from hands import Soul, wait  # noqa: E402

failed = []


def check(what, ready, seconds=5):
    good = wait(ready, seconds)
    print("PASS" if good else "FAIL", what, flush=True)
    if not good:
        failed.append(what)
        print(done(), flush=True)


def done():
    """Everything that the programs said."""
    if not os.path.exists(DONE):
        return []
    with open(DONE, encoding="utf-8") as f:
        return [json.loads(line) for line in f]


soul = Soul("drag", "headless")
env = os.environ | {"WAYLAND_DISPLAY": soul.display(), "GSK_RENDERER": "cairo"}   # as Soul's parts: no GL needed
for titles in (["One", "Two"], ["Three"]):
    subprocess.Popen([sys.executable, __file__, "program", *titles], env=env)
check("two programs, three windows", lambda: len(soul.ask("windows")) == 3, 20)
time.sleep(1)
at = {}
for win in soul.ask("windows"):
    at[win["title"]] = 40 + 420 * ["One", "Two", "Three"].index(win["title"]), 100
    soul.ask("move", id=win["id"], x=at[win["title"]][0], y=100)
time.sleep(0.5)
SPOTS = {"text": 50, "file": 150, "target": 250, "words": 306}


def spot(title, part):
    return at[title][0] + SPOTS[part], at[title][1] + (36 if part == "words" else 110)


def drag(start, to, end=True):
    """As a hand does it, in small steps."""
    if os.path.exists(DONE):
        os.remove(DONE)
    soul.ask("point", x=start[0], y=start[1])
    time.sleep(0.2)
    soul.ask("press")
    for step in range(1, 13):
        soul.ask("point", x=start[0] + (to[0] - start[0]) * step // 12, y=start[1] + (to[1] - start[1]) * step // 12)
        time.sleep(0.04)
    time.sleep(0.4)
    if end:
        soul.ask("release")


for what, value in (("text", "a word"), ("file", ["/etc/passwd"])):
    for to, where in (("One", "the same window"), ("Two", "its other window"), ("Three", "another program")):
        drag(spot("One", what), spot(to, "target"))
        check(f"a {what} to {where}", lambda to=to, value=value: [to, "drop", value] in done())
        check("and it is over for the program", lambda: done().count(["One", "over"]) == 1)
drag(spot("One", "text"), spot("Three", "target"), end=False)
x, y = spot("Three", "target")
soul.shot("drag")
soul.ask("release")
wait(lambda: ["One", "over"] in done())


def clicks(why):
    os.remove(DONE)
    soul.click(*spot("Two", "text"))
    check(f"a click after {why}", lambda: ["Two", "click", "text"] in done())


drag(spot("One", "text"), (640, 500))
check("let go over nothing: over, and nobody got it", lambda: done() == [["One", "over"]])
clicks("that")
drag(spot("One", "text"), spot("Two", "target"), end=False)
subprocess.run(["wtype", "-k", "Escape"], env=env, check=True)
check("Escape: over, with the button still down", lambda: done() == [["One", "over"]])
soul.ask("release")
time.sleep(0.3)
check("and nobody got it", lambda: done() == [["One", "over"]])
clicks("Escape")
drag(spot("One", "text"), spot("Two", "target"), end=False)
soul.ask("lock")
check("the lock ends it", lambda: done() == [["One", "over"]] and soul.ask("state")["locked"])
soul.ask("release")
soul.end()

soul = Soul("drag-2", "headless")
env["WAYLAND_DISPLAY"] = soul.display()
subprocess.Popen([sys.executable, __file__, "program", "One", "Two"], env=env)
wait(lambda: len(soul.ask("windows")) == 2, 20)
time.sleep(1)
for win in soul.ask("windows"):
    soul.ask("move", id=win["id"], x=at[win["title"]][0], y=100)
time.sleep(0.5)
drag(spot("One", "words"), (at["One"][0] + 700, 400))
check("selecting beyond the window's edge goes on", lambda: ["One", "selected", True] in done())
before = next(w["box"] for w in soul.ask("windows") if w["title"] == "One")
drag((at["One"][0] + 200, 112), (at["One"][0] + 230, 212))
check("the title bar moves a window", lambda: next(
    w["box"] for w in soul.ask("windows") if w["title"] == "One")[:2] == [before[0] + 30, before[1] + 100])
soul.end()
with open(soul.log, encoding="utf-8", errors="replace") as f:
    text = f.read()
check("no error in the log", lambda: "Traceback" not in text, 0.1)
sys.exit(1 if failed else 0)

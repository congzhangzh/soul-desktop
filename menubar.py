"""The bar at the top, as on a Mac: Soul's menu, the active app's, and the clock.

The compositor writes the active window to the file "focus"; the bar watches it."""
import json
import os
import time

import cairo
from gi.repository import Gio, GLib, Gtk, Gtk4LayerShell as Layer, Pango

from apps import app_name, new_version_waits
from door import ask

CSS = """
.menubar { background: linear-gradient(180deg, #d4d4da, #b4b4bc); color: #1f1f24; border-bottom: 1px solid #5c5c66;
  min-height: 27px; }
.menubar button { background: none; border: none; border-radius: 0; box-shadow: none; padding: 0 10px; margin: 0;
  min-height: 0; color: #1f1f24; font-weight: 400; }
.menubar .app button { font-weight: 700; }
.menubar button:hover, .menubar button:checked { background: #1f1f24; color: #ffffff; }
.menubar .clock { padding: 0 12px; }
window.watched { background: none; }
.watched label { background: #c81e1e; color: #ffffff; font-weight: 700; font-size: 12px; padding: 2px 9px; }
.watched label.dot { background: none; color: #ff2d2d; font-size: 18px; padding: 0 4px; }
popover.menu > contents { background: #b4b4bc; border: 2px solid; border-color: #dcdce2 #5c5c66 #5c5c66 #dcdce2;
  border-radius: 0; box-shadow: none; padding: 0; margin: 0; }
popover.menu button { background: none; border: none; border-radius: 0; box-shadow: none; padding: 6px 12px;
  min-height: 0; }
popover.menu button label { color: #1f1f24; font-weight: 400; }
popover.menu button:hover, popover.menu button:focus { background: #1f1f24; outline: none; }
popover.menu button:hover label, popover.menu button:focus label { color: #ffffff; }
"""


def popover(rows):
    """[(words, call, details)]: call is a word for the compositor's door, or a function."""
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    pop = Gtk.Popover(child=box, has_arrow=False, halign=Gtk.Align.START, css_classes=["menu"])

    def chosen(_, call, details):
        pop.popdown()
        call(**details) if callable(call) else ask(call, **details)

    for words, call, details in rows:
        label = Gtk.Label(label=words, xalign=0, ellipsize=Pango.EllipsizeMode.END, max_width_chars=40)
        row = Gtk.Button(child=label)
        row.connect("clicked", chosen, call, details)
        box.append(row)
    box.set_size_request(200, -1)
    return pop


def menu(name, rows, css=None):
    """A button whose rows() are asked for each time it opens."""
    button = Gtk.MenuButton(label=name, css_classes=[css] if css else [])

    button.set_create_popup_func(lambda button: button.set_popover(popover(rows())))
    return button


def watched(win):
    """The red sign while a program records or shares the screen: in the bar with its name, over a full screen app only
    the dot. Clicks go through."""
    label = Gtk.Label()
    win.set_child(label)
    win.connect("map", lambda w: w.get_surface().set_input_region(cairo.Region()))
    state = Gio.File.new_for_path(f"{os.environ['SOUL_STATE']}/watched")

    def follow(*_):
        now = json.loads(state.load_contents()[1]) if state.query_exists() else {"who": []}
        if now["who"]:
            label.set_label("●" if now["full"] else f"●  Your screen is seen by {', '.join(now['who'])}")
            label.set_css_classes(["dot"] if now["full"] else [])
            Layer.set_margin(win, Layer.Edge.TOP, 2 if now["full"] else max(0, now["top"] - 25))
        win.set_visible(bool(now["who"]))

    win.watch = state.monitor_file(Gio.FileMonitorFlags.WATCH_MOVES)
    win.watch.connect("changed", follow)
    follow()


def menubar():
    bar = Gtk.CenterBox(css_classes=["menubar"])
    left = Gtk.Box()
    now = {}

    def app_rows():
        win = next((w for w in ask("windows") if w["focused"]), None)
        if not win:
            return []
        return [("Minimize", "minimize", {"id": win["id"]}),
                ("Back to normal size" if win["mode"] == "maximized" else "Maximize", "maximize", {"id": win["id"]}),
                ("Full screen", "fullscreen", {"id": win["id"]}),
                ("Close", "close", {"id": win["id"]})]

    def soul_rows():
        new = {"": [], "reload": [("A new version waits: load it    Super+R", "reload", {})],
               "log out": [("A new version waits: log out, start again", log_out, {})]}[new_version_waits()]
        several = [("Monitors…", monitors, {})] if len(ask("monitors")) > 1 else []
        return [*new, *((name, "menu", {"id": i}) for i, name in enumerate(ask("menu"))), *several,
                ("Preferences…", "preferences", {}),
                ("Soul's own controls    Ctrl+Alt+0", "circle", {}),
                ("Lock    Super+L", "lock", {}),
                ("Log out…", log_out, {})]

    def monitors():
        """Which one is the main one, and on which side of it the others are."""
        rows, found = [], ask("monitors")
        for m in found:
            inside = m["name"].startswith(("eDP", "LVDS", "DSI"))
            words = f"{'Built-in' if inside else m['model'] or 'Monitor'} ({m['name']})"
            rows.append((("✓  " if m["main"] else "     ") + f"{words}: main", "monitors",
                         {"name": m["name"], "place": "main"}))
            for side in ("left", "right", "above", "below") if not m["main"] else ():
                where = side if side in ("above", "below") else f"{side} of"
                rows.append((("     ✓  " if m["side"] == side else "          ") + f"{where} the main one", "monitors",
                             {"name": m["name"], "place": side}))
        show(popover(rows))

    def show(pop):
        pop.set_parent(soul)
        pop.connect("closed", lambda pop: GLib.idle_add(pop.unparent))
        pop.popup()

    def log_out():
        """Its windows would close with it, so ask first."""
        count = len(ask("windows"))
        if not count:
            return ask("quit")
        words = "1 window" if count == 1 else f"{count} windows"
        show(popover([("No, stay", lambda: None, {}), (f"Yes, close {words} and log out", "quit", {})]))

    soul = menu("Soul", soul_rows)
    left.append(soul)
    app = menu("", app_rows, "app")
    left.append(app)
    bar.set_start_widget(left)

    clock = Gtk.Button(css_classes=["clock"], tooltip_text="Messages (Super+N)")
    clock.connect("clicked", lambda _: ask("messages"))
    bar.set_end_widget(clock)
    unread = Gio.File.new_for_path(f"{os.environ['SOUL_STATE']}/unread")

    def tick(*_):
        new = unread.load_contents()[1].decode() if unread.query_exists() else "0"
        clock.set_label(("" if new == "0" else f"● {new}    ") + time.strftime("%a %d %b  %H:%M"))
        return True

    bar.unread = unread.monitor_file(Gio.FileMonitorFlags.WATCH_MOVES)
    bar.unread.connect("changed", tick)

    tick()
    GLib.timeout_add_seconds(5, tick)

    state = Gio.File.new_for_path(f"{os.environ['SOUL_STATE']}/focus")

    def follow(*_):
        now.clear()
        if state.query_exists():
            now.update(json.loads(state.load_contents()[1]))
        app.set_visible(bool(now.get("app")))
        app.set_label(app_name(now["app"]) if now.get("app") else "")

    bar.watch = state.monitor_file(Gio.FileMonitorFlags.WATCH_MOVES)
    bar.watch.connect("changed", follow)
    follow()
    return bar

"""The circle: always on top, over full screen windows too, like AssistiveTouch on an iPhone.
Click it for the menu; drag it anywhere, and it goes to the nearest side."""
import os

import gi

gi.require_version("Gdk", "4.0")
gi.require_version("Gtk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Gtk4LayerShell as Layer, Pango  # noqa: E402

from door import ask  # noqa: E402

SIZE, WIDTH, GAP = 44, 230, 14
CSS = f"""
window {{ background: transparent; }}
.circle {{
  min-width: {SIZE - 4}px; min-height: {SIZE - 4}px; border-radius: {SIZE}px; opacity: 0.5;
  border: 2px solid; border-color: #dcdce2 #5c5c66 #5c5c66 #dcdce2;
  background: radial-gradient(circle at 35% 30%, #cdcdd6, #6d6d78);
}}
.circle:hover {{ opacity: 1; }}
.menu {{ background: #b4b4bc; border: 2px solid; border-color: #dcdce2 #5c5c66 #5c5c66 #dcdce2; }}
.menu label {{ color: #1f1f24; }}
.menu .head {{ background: #1f1f24; color: #ffffff; font-weight: 700; padding: 6px 10px; }}
.menu button {{ background: none; border: none; border-radius: 0; box-shadow: none; padding: 7px 10px; min-height: 0; }}
.menu button:hover {{ background: #1f1f24; }}
.menu button:hover label {{ color: #ffffff; }}
.menu separator {{ background: #7c7c86; min-height: 1px; }}
"""
E = Layer.Edge


def overlay(app, edges):
    win = Gtk.Window(application=app)
    Layer.init_for_window(win)
    Layer.set_namespace(win, "soul-circle")
    Layer.set_layer(win, Layer.Layer.OVERLAY)
    for edge in edges:
        Layer.set_anchor(win, edge, True)
    return win


class Circle:
    def __init__(self, app):
        self.app, self.menu = app, None
        self.right, self.bottom = GAP, 60
        self.win = overlay(app, (E.RIGHT, E.BOTTOM))
        dot = Gtk.Box(css_classes=["circle"])
        self.win.set_child(dot)
        drag = Gtk.GestureDrag()
        drag.connect("drag-begin", self.pressed)
        drag.connect("drag-update", self.dragged)
        drag.connect("drag-end", self.dropped)
        dot.add_controller(drag)
        self.place()
        self.win.present()

    def place(self):
        Layer.set_margin(self.win, E.RIGHT, self.right)
        Layer.set_margin(self.win, E.BOTTOM, self.bottom)

    def pressed(self, *_):
        self.start, self.moved = (self.right, self.bottom), False
        self.room = ask("usable")[2:]

    def dragged(self, _, dx, dy):
        # Soul keeps the surface's place of the press while the button is down, so dx, dy are the whole way
        if self.moved or abs(dx) + abs(dy) > 8:
            self.moved = True
            self.right = min(max(0, self.start[0] - int(dx)), self.room[0] - SIZE)
            self.bottom = min(max(0, self.start[1] - int(dy)), self.room[1] - SIZE)
            self.place()

    def dropped(self, *_):
        if self.moved:
            self.right = GAP if self.right < (self.room[0] - SIZE) / 2 else self.room[0] - SIZE - GAP
            self.place()
        else:
            self.open()

    def close(self):
        if self.menu:
            self.menu.destroy()
            self.menu = None

    def open(self):
        """The menu's window fills the screen, so a click beside the menu closes it."""
        if self.menu:       # a double click: one menu is enough, a second would stay for good
            return self.close()
        self.menu = overlay(self.app, (E.TOP, E.BOTTOM, E.LEFT, E.RIGHT))
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["menu"])
        away = SIZE + 6
        if self.right > self.room[0] / 2:       # the circle is on the left: open to the right
            box.props.halign, box.props.margin_start = Gtk.Align.START, self.room[0] - self.right - SIZE
        else:
            box.props.halign, box.props.margin_end = Gtk.Align.END, self.right
        if self.bottom > self.room[1] / 2:      # it is high: open downwards
            box.props.valign, box.props.margin_top = Gtk.Align.START, self.room[1] - self.bottom + 6
        else:
            box.props.valign, box.props.margin_bottom = Gtk.Align.END, self.bottom + away
        box.set_size_request(WIDTH, -1)

        def text(words, **more):
            return Gtk.Label(label=words, xalign=0, ellipsize=Pango.EllipsizeMode.END, max_width_chars=24, **more)

        def item(words, do, **what):
            button = Gtk.Button(child=text(words))
            button.connect("clicked", lambda _: (self.close(), ask(do, **what)))
            box.append(button)

        def head(words):
            box.append(text(words, css_classes=["head"]))

        windows, host = ask("windows"), ask("host")
        now = next((w for w in windows if w["focused"]), None)
        if now:
            head(now["title"] or now["app"])
            item("Minimize", "minimize", id=now["id"])
            item("Back to normal size" if now["mode"] == "maximized" else "Maximize", "maximize", id=now["id"])
            item("Leave full screen" if now["mode"] == "fullscreen" else "Full screen", "fullscreen", id=now["id"])
            item("Close", "close", id=now["id"])
            box.append(Gtk.Separator())
        elif not host:
            head("Soul")
        for win in reversed(windows):
            if win is not now:
                item(("▫ " if win["minimized"] else "▪ ") + (win["title"] or win["app"]), "focus", id=win["id"])
        for i, name in enumerate(ask("menu")):
            item(name, "menu", id=i)
        if host:                                # Soul is a window itself: the same for that one
            head("Soul's own window")
            item("Minimize", "host", command="minimize")
            item("Back to normal size" if host == "maximized" else "Maximize", "host", command="maximize")
            item("Leave full screen" if host == "fullscreen" else "Full screen", "host", command="fullscreen")
            item("Quit Soul", "host", command="close")
        self.menu.set_child(box)
        outside = Gtk.GestureClick()
        outside.connect("released", lambda _, n, x, y: self.menu and self.menu.pick(x, y, 0) in (None, self.menu)
                        and self.close())
        self.menu.add_controller(outside)
        self.menu.present()


def activate(app):
    css = Gtk.CssProvider()
    css.load_from_string(CSS)
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_USER)
    app.circle = Circle(app)
    started = os.stat(__file__).st_mtime_ns
    GLib.timeout_add(500, lambda: os.stat(__file__).st_mtime_ns == started or app.quit() or False)


app = Gtk.Application(application_id="org.soul.Circle", flags=Gio.ApplicationFlags.NON_UNIQUE)
app.connect("activate", activate)
app.run()

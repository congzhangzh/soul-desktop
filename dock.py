"""Soul's dock, at the bottom or at a side: square tiles after Window Maker, dots after macOS."""
import json
import os

import cairo
import gi

gi.require_version("Gdk", "4.0")
gi.require_version("Gtk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
from gi.repository import Gio, GLib, Gtk, Gtk4LayerShell as Layer  # noqa: E402

import apps  # noqa: E402
import menubar  # noqa: E402
import rules  # noqa: E402
from apps import DesktopAppInfo, app_icon, app_id, app_name  # noqa: E402
from door import ask  # noqa: E402
from theme import wear  # noqa: E402

SIZES = {"small": 48, "medium": 64, "large": 84}
CSS = """
window.desk { background: linear-gradient(160deg, #4b5678, #23273a); }
window.dock { background: transparent; }
.tile {
  padding: 0; margin: 0;
  border-radius: 0; border: 2px solid; border-color: #dcdce2 #5c5c66 #5c5c66 #dcdce2;
  background: linear-gradient(135deg, #b9b9c2, #85858f); color: #1f1f24; box-shadow: none;
}
button.tile:hover { background: linear-gradient(135deg, #cdcdd6, #9a9aa5); }
button.tile:active { border-color: #5c5c66 #dcdce2 #dcdce2 #5c5c66; }
button.tile.held { border-color: #5c5c66 #dcdce2 #dcdce2 #5c5c66; opacity: 0.75; }
.dot { background: #1f1f24; min-width: 6px; min-height: 6px; border-radius: 3px; margin-bottom: 1px; }
.line { background: #dcdce2; min-width: 2px; min-height: 2px; margin: 8px 9px; }
.line.across { margin: 9px 8px; }
.bar { background: #1f1f24; color: #ffffff; border: 2px solid; border-color: #5c5c66 #000000 #000000 #5c5c66; }
.bar .name { font-weight: 700; }
.bar button {
  min-width: 22px; min-height: 22px; padding: 0; margin: 0 2px; border-radius: 13px; box-shadow: none;
  border: 2px solid; border-color: #dcdce2 #5c5c66 #5c5c66 #dcdce2;
  background: linear-gradient(135deg, #b9b9c2, #85858f); color: #1f1f24;
}
.bar button:hover { background: linear-gradient(135deg, #cdcdd6, #9a9aa5); }
"""


def layer_window(app, name, layer, edges):
    win = Gtk.Window(application=app, css_classes=[name])
    Layer.init_for_window(win)
    Layer.set_namespace(win, f"soul-{name}")
    Layer.set_layer(win, layer)
    for edge in edges:
        Layer.set_anchor(win, edge, True)
    return win


def corners():
    """The full screen sign, drawn: GTK brings the three others itself, this one only with an icon theme."""
    def draw(_, c, w, h):
        c.set_source_rgb(0.12, 0.12, 0.14)
        for x, y, out in ((w - 1, 1, -1), (1, h - 1, 1)):
            c.move_to(x + 6 * out, y)
            c.line_to(x, y)
            c.line_to(x, y - 6 * out)
            c.move_to(x, y)
            c.line_to(x + 5 * out, y - 5 * out)
        c.set_line_width(1.6)
        c.stroke()

    area = Gtk.DrawingArea(content_width=12, content_height=12, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
    area.set_draw_func(draw)
    return area


def title_bar(app):
    """Soul's own window on another desktop has no title bar there, so Soul draws one; full screen hides it."""
    state = Gio.File.new_for_path(f"{os.environ['SOUL_STATE']}/host")
    if not state.query_exists():
        return
    win = layer_window(app, "title", Layer.Layer.TOP, (Layer.Edge.TOP, Layer.Edge.LEFT, Layer.Edge.RIGHT))
    Layer.auto_exclusive_zone_enable(win)
    name = Gtk.Label(label="Soul", hexpand=True, css_classes=["name"])
    bar = Gtk.Box(css_classes=["bar"])
    bar.append(name)
    for sign, tip, what in (("window-minimize-symbolic", "Minimize", "minimize"),
                            ("window-maximize-symbolic", "Maximize", "maximize"),
                            (None, "Full screen", "fullscreen"),
                            ("window-close-symbolic", "Quit Soul", "close")):
        button = Gtk.Button(icon_name=sign, tooltip_text=tip) if sign else Gtk.Button(child=corners(), tooltip_text=tip)
        button.connect("clicked", lambda _, what=what: ask("host", command=what))
        bar.append(button)
    drag = Gtk.GestureDrag()        # on the name, so a press on a button is never a drag
    drag.connect("drag-update", lambda g, x, y: abs(x) + abs(y) > 8 and (g.reset(), ask("host", command="move")))
    name.add_controller(drag)
    twice = Gtk.GestureClick()
    twice.connect("pressed", lambda _, n, x, y: n == 2 and ask("host", command="maximize"))
    name.add_controller(twice)
    win.set_child(bar)

    def follow(*_):
        win.set_visible(state.load_contents()[1] != b"fullscreen")

    app.watch = state.monitor_file(Gio.FileMonitorFlags.WATCH_MOVES)
    app.watch.connect("changed", follow)
    follow()


def tile(icon, tip):
    """A square with an icon, and room for the dot that says "it runs"."""
    dot = Gtk.Box(css_classes=["dot"], halign=Gtk.Align.CENTER, valign=Gtk.Align.END, visible=False, can_target=False)
    face = Gtk.Overlay(child=Gtk.Image(gicon=icon))
    face.add_overlay(dot)
    button = Gtk.Button(child=face, css_classes=["tile"], tooltip_text=tip)
    button.dot = dot
    return button


def windows_sign():
    """Two windows, one before the other: the overview."""
    def draw(_, c, w, h):
        c.scale(w / 40, h / 36)
        for x, y, shade in ((2, 2, 0.45), (12, 14, 0.12)):
            c.set_source_rgb(shade, shade, shade + 0.03)
            c.rectangle(x, y, 26, 20)
            c.fill()
            c.set_source_rgb(0.86, 0.86, 0.89)
            c.rectangle(x + 2, y + 6, 22, 12)
            c.fill()

    area = Gtk.DrawingArea(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
    area.set_draw_func(draw)
    return area


def on_button(widget, number, what):
    click = Gtk.GestureClick(button=number)
    click.connect("released", lambda *_: what())
    widget.add_controller(click)


class Dock(Gtk.Box):
    """Your apps, each with a dot while it runs; after a line, the windows of the apps that have no place here."""

    def __init__(self, win):
        super().__init__(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER, css_classes=["front"])
        self.win, self.css, self.now, self.names = win, Gtk.CssProvider(), None, None
        Gtk.StyleContext.add_provider_for_display(win.get_display(), self.css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
        self.apps, self.others = {}, {}
        self.sign = windows_sign()
        all_windows = Gtk.Button(child=self.sign, css_classes=["tile"], tooltip_text="All windows (Super)")
        all_windows.connect("clicked", lambda _: ask("overview"))
        self.append(all_windows)
        self.line = Gtk.Box(css_classes=["line"], visible=False)
        self.append(self.line)
        self.state = Gio.File.new_for_path(f"{os.environ['SOUL_STATE']}/windows")
        self.watch = self.state.monitor_file(Gio.FileMonitorFlags.WATCH_MOVES)
        self.watch.connect("changed", self.follow)
        self.wish = Gio.File.new_for_path(f"{os.environ['SOUL_STATE']}/dock")
        self.wish_watch = self.wish.monitor_file(Gio.FileMonitorFlags.WATCH_MOVES)
        self.wish_watch.connect("changed", self.follow)
        self.held = None
        drag = Gtk.GestureDrag(propagation_phase=Gtk.PropagationPhase.CAPTURE)      # before the tile's own click
        drag.connect("drag-begin", self.take)
        drag.connect("drag-update", self.move)
        drag.connect("drag-end", self.drop)
        drag.connect("cancel", lambda *_: self.drop())
        self.add_controller(drag)
        self.follow()

    def take(self, _, x, y):
        """Which of your apps is under the pointer; it is no drag yet, a click begins the same way."""
        at = self.pick(x, y, Gtk.PickFlags.DEFAULT)
        self.held = next((n for n, b in self.apps.items() if at and (at == b or at.is_ancestor(b))), None)
        self.before = list(self.apps)

    def move(self, drag, dx, dy):
        """The tile goes along with the pointer, from place to place, and the others make room."""
        if self.held not in self.apps:
            return
        button = self.apps[self.held]
        if not button.has_css_class("held"):
            if abs(dx) + abs(dy) <= 8:
                return
            drag.set_state(Gtk.EventSequenceState.CLAIMED)      # from here on it is no click
            button.add_css_class("held")
        upright = self.get_orientation() == Gtk.Orientation.VERTICAL
        _, x, y = drag.get_start_point()
        _, box = next(iter(self.apps.values())).compute_bounds(self)
        along = y + dy - box.get_y() if upright else x + dx - box.get_x()
        names = [n for n in self.apps if n != self.held]
        place = int(along // (box.get_height() if upright else box.get_width()))
        names.insert(max(0, min(place, len(names))), self.held)
        self.order(names)

    def drop(self, *_):
        """It stays where it is let go: the list is Soul's own from here on, as in keep()."""
        held, self.held = self.held, None
        if held in self.apps and self.apps[held].has_css_class("held"):
            self.apps[held].remove_css_class("held")
            if list(self.apps) != self.before:
                ask("dock", keep=list(self.apps))

    def order(self, names):
        """The tiles in this order, after the first one, which opens the overview."""
        if names != list(self.apps):
            self.apps = {n: self.apps[n] for n in names}
            last = self.get_first_child()
            for button in self.apps.values():
                self.reorder_child_after(button, last)
                last = button

    def fill(self, names):
        """The tiles before the line: those that stay are only moved."""
        now = {}
        for name in names:
            try:
                info = DesktopAppInfo.new(name)
            except TypeError:
                print("no such app:", name, flush=True)
                continue
            if button := self.apps.pop(info.get_id(), None):
                now[info.get_id()] = button
            elif info.get_id() not in now:
                now[info.get_id()] = button = tile(info.get_icon(), info.get_display_name())
                button.connect("clicked", lambda _, info=info: self.clicked(info))
                on_button(button, 2, lambda info=info: self.launch(info))
                on_button(button, 3, lambda button=button, info=info: self.choices(button, info.get_id()))
                self.insert_child_after(button, self.line.get_prev_sibling())
        for button in self.apps.values():
            self.remove(button)
        self.apps = {}
        for name, button in now.items():
            self.reorder_child_after(button, list(self.apps.values())[-1] if self.apps else self.get_first_child())
            self.apps[name] = button

    def keep(self, name, on):
        """From here on the list is Soul's own, beginning with what stands here now; GNOME's is only read."""
        ask("dock", keep=[*(n for n in self.apps if n != name), *([name] if on else [])])
        GLib.idle_add(self.follow)      # once the menu is off its tile, which may go now

    def arrange(self, wish):
        """The side and the size you chose; smaller when the tiles would not fit on that side."""
        side, (_, _, *room) = wish["side"], ask("usable")
        upright = side != "bottom"
        tile = max(32, min(SIZES[wish["size"]], (room[upright] - 30) // (1 + len(self.apps) + len(self.others))))
        if (side, tile) == self.now:
            return
        self.now = side, tile
        E = Layer.Edge
        for edge, on in ((E.LEFT, side != "right"), (E.RIGHT, side != "left"), (E.BOTTOM, True), (E.TOP, upright)):
            Layer.set_anchor(self.win, edge, on)        # a whole edge, or no space is kept
        self.set_orientation(Gtk.Orientation.VERTICAL if upright else Gtk.Orientation.HORIZONTAL)
        self.line.set_css_classes(["line", "across"] if upright else ["line"])
        self.sign.set_content_width(tile * 40 // 64)
        self.sign.set_content_height(tile * 36 // 64)
        self.css.load_from_string(f".tile {{ min-width: {tile - 4}px; min-height: {tile - 4}px; }}"
                                  f".tile image {{ -gtk-icon-size: {tile * 44 // 64}px; }}")
        self.win.set_default_size(1, 1)         # or it stays as thick as it was

    def follow(self, *_):
        wish = json.loads(self.wish.load_contents()[1])
        if self.names is None or wish.get("apps", self.names) != self.names:
            # without a list of your own the same favourites as in GNOME, so there is nothing to set up
            self.names = wish["apps"] if "apps" in wish else favourites()
            self.fill(self.names)
        windows = json.loads(self.state.load_contents()[1]) if self.state.query_exists() else []
        running = {app_id(w["app"]) for w in windows}
        for name, button in self.apps.items():
            button.dot.set_visible(name in running)
        others = {w["id"]: w for w in windows if app_id(w["app"]) not in self.apps}
        for number in [n for n in self.others if n not in others]:
            self.remove(self.others.pop(number)[0])
        for number, w in others.items():
            if number in self.others and self.others[number][1] != w["app"]:     # it got its name after it opened
                self.remove(self.others.pop(number)[0])
            if number not in self.others:
                button = tile(app_icon(w["app"]), "")
                button.dot.set_visible(True)
                button.connect("clicked", lambda _, number=number: ask("focus", id=number))
                on_button(button, 3, lambda button=button, app=w["app"]: self.choices(button, app_id(app)))
                self.others[number] = button, w["app"]
                self.append(button)
            self.others[number][0].set_tooltip_text(w["title"] or app_name(w["app"]))
        self.line.set_visible(bool(others))
        self.arrange(wish)

    def launch(self, info):
        info.launch([], self.get_display().get_app_launch_context())

    def windows(self, name):
        return [w for w in ask("windows") if app_id(w["app"]) == name]      # the front one is last

    def clicked(self, info):
        """As on a Mac: a running app comes to the front; a click again brings its next window."""
        mine = self.windows(info.get_id())
        if mine:
            ask("focus", id=mine[0 if mine[-1]["focused"] else -1]["id"])
        else:
            self.launch(info)

    def choices(self, button, name):
        rows = [(w["title"] or w["app"], "focus", {"id": w["id"]}) for w in reversed(self.windows(name))]
        try:
            rows.append(("New window", self.launch, {"info": DesktopAppInfo.new(name)}))
            kept = name in self.apps
            rows += None, ("Remove from the dock" if kept else "Keep in the dock", self.keep,
                           {"name": name, "on": not kept})
        except TypeError:       # not an installed app: nothing to start it by
            pass
        pop = menubar.popover(rows)
        pop.set_position({"left": Gtk.PositionType.RIGHT, "right": Gtk.PositionType.LEFT}.get(
            self.now[0], Gtk.PositionType.TOP))
        pop.set_parent(button)
        pop.connect("closed", lambda pop: GLib.idle_add(pop.unparent))
        pop.popup()


def only_tiles(win):
    """The window is as long as the edge of the screen; a click beside the tiles goes to what is behind it."""
    was = []

    def look(_):
        _, box = win.get_child().compute_bounds(win)
        now = [int(box.get_x()), int(box.get_y()), int(box.get_width()), int(box.get_height())]
        if now != was:
            was[:] = now
            win.get_surface().set_input_region(cairo.Region(cairo.RectangleInt(*now)))

    win.connect("realize", lambda _: win.get_frame_clock().connect_after("layout", look))


def favourites():
    """GNOME's favourites; without GNOME, one app of each kind that is installed: of the terminals the one Soul opens
    too, else the shortest name, for foot comes with foot-server and footclient, in any order."""
    schemas = Gio.SettingsSchemaSource.get_default()
    if schemas and schemas.lookup("org.gnome.shell", True):
        return Gio.Settings.new("org.gnome.shell").get_strv("favorite-apps")

    def order(info):
        return os.path.basename(info.get_executable() or "") != rules.TERMINAL, len(info.get_id()), info.get_id()

    found = {}
    for info in sorted(Gio.AppInfo.get_all(), key=order):
        if info.should_show():
            for kind in (DesktopAppInfo.get_categories(info) or "").split(";"):
                found.setdefault(kind, info.get_id())
    kinds = ("WebBrowser", "FileManager", "TerminalEmulator", "TextEditor")
    return list(dict.fromkeys(found[kind] for kind in kinds if kind in found))


def activate(app):
    wear(CSS + menubar.CSS)
    E = Layer.Edge

    desk = layer_window(app, "desk", Layer.Layer.BACKGROUND, (E.TOP, E.BOTTOM, E.LEFT, E.RIGHT))
    Layer.set_exclusive_zone(desk, -1)
    # Clicks fall through the backdrop, so the right button opens the compositor's menu.
    desk.connect("map", lambda w: w.get_surface().set_input_region(cairo.Region()))
    desk.present()

    dock = layer_window(app, "dock", Layer.Layer.TOP, ())
    Layer.auto_exclusive_zone_enable(dock)
    dock.set_child(Dock(dock))
    only_tiles(dock)
    dock.present()

    # The newest takes its edge first: the title bar is made last, so it is above the menu bar.
    top = layer_window(app, "menubar", Layer.Layer.TOP, (E.TOP, E.LEFT, E.RIGHT))
    Layer.auto_exclusive_zone_enable(top)
    top.set_child(menubar.menubar())
    top.present()
    title_bar(app)

    apps.follow_code(app, __file__, menubar.__file__, apps.__file__)


app = Gtk.Application(application_id="org.soul.Dock", flags=Gio.ApplicationFlags.NON_UNIQUE)
app.connect("activate", activate)
app.run()

"""Soul's dock: a column of square tiles on the right edge, after Window Maker."""
import os
import time

import cairo
import gi

gi.require_version("Gdk", "4.0")
gi.require_version("Gtk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
from gi.repository import Gdk, Gio, GioUnix, GLib, Gtk, Gtk4LayerShell as Layer  # noqa: E402

from door import ask  # noqa: E402

TILE = 64
CSS = f"""
window.desk {{ background: linear-gradient(160deg, #4b5678, #23273a); }}
window.dock {{ background: transparent; }}
.tile {{
  min-width: {TILE - 4}px; min-height: {TILE - 4}px; padding: 0; margin: 0;
  border-radius: 0; border: 2px solid; border-color: #dcdce2 #5c5c66 #5c5c66 #dcdce2;
  background: linear-gradient(135deg, #b9b9c2, #85858f); color: #1f1f24; box-shadow: none;
}}
button.tile:hover {{ background: linear-gradient(135deg, #cdcdd6, #9a9aa5); }}
button.tile:active {{ border-color: #5c5c66 #dcdce2 #dcdce2 #5c5c66; }}
.time {{ font-weight: 700; font-size: 17px; }}
.date {{ font-size: 11px; }}
"""


def layer_window(app, name, layer, edges):
    win = Gtk.Window(application=app, css_classes=[name])
    Layer.init_for_window(win)
    Layer.set_namespace(win, f"soul-{name}")
    Layer.set_layer(win, layer)
    for edge in edges:
        Layer.set_anchor(win, edge, True)
    return win


def clock_tile():
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["tile"], valign=Gtk.Align.START)
    now, day = Gtk.Label(css_classes=["time"], vexpand=True, valign=Gtk.Align.END), Gtk.Label(
        css_classes=["date"], vexpand=True, valign=Gtk.Align.START)
    box.append(now)
    box.append(day)

    def tick():
        now.set_text(time.strftime("%H:%M"))
        day.set_text(time.strftime("%a %d"))
        return True

    tick()
    GLib.timeout_add_seconds(5, tick)
    return box


def app_tile(info):
    image = Gtk.Image(gicon=info.get_icon(), pixel_size=44)
    button = Gtk.Button(child=image, css_classes=["tile"], tooltip_text=info.get_display_name())

    def clicked(_):
        app = info.get_id().removesuffix(".desktop")
        for win in ask("windows"):      # a minimized window of this app comes back first
            if win.get("minimized") and win["app"] == app:
                return ask("focus", id=win["id"])
        info.launch([], button.get_display().get_app_launch_context())

    button.connect("clicked", clicked)
    return button


def favourites():
    """GNOME's favourites; without GNOME, one app of each kind that is installed."""
    schemas = Gio.SettingsSchemaSource.get_default()
    if schemas and schemas.lookup("org.gnome.shell", True):
        return Gio.Settings.new("org.gnome.shell").get_strv("favorite-apps")
    found = {}
    for info in Gio.AppInfo.get_all():
        if info.should_show():
            for kind in (info.get_categories() or "").split(";"):
                found.setdefault(kind, info.get_id())
    kinds = ("WebBrowser", "FileManager", "TerminalEmulator", "TextEditor")
    return list(dict.fromkeys(found[kind] for kind in kinds if kind in found))


def activate(app):
    css = Gtk.CssProvider()
    css.load_from_string(CSS)
    Gtk.StyleContext.add_provider_for_display(
        Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_USER)
    E = Layer.Edge

    desk = layer_window(app, "desk", Layer.Layer.BACKGROUND, (E.TOP, E.BOTTOM, E.LEFT, E.RIGHT))
    Layer.set_exclusive_zone(desk, -1)
    # Clicks fall through the backdrop, so the right button opens the compositor's menu.
    desk.connect("map", lambda w: w.get_surface().set_input_region(cairo.Region()))
    desk.present()

    dock = layer_window(app, "dock", Layer.Layer.TOP, (E.TOP, E.BOTTOM, E.RIGHT))    # a whole edge, or no space is kept
    Layer.auto_exclusive_zone_enable(dock)
    column = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.START)
    column.append(clock_tile())
    # The same favourites as in GNOME, so there is nothing to set up.
    for name in favourites():
        try:
            column.append(app_tile(GioUnix.DesktopAppInfo.new(name)))
        except TypeError:
            print("no such app:", name, flush=True)
    dock.set_child(column)
    dock.present()

    started = os.stat(__file__).st_mtime_ns
    GLib.timeout_add(500, lambda: os.stat(__file__).st_mtime_ns == started or app.quit() or False)


app = Gtk.Application(application_id="org.soul.Dock", flags=Gio.ApplicationFlags.NON_UNIQUE)
app.connect("activate", activate)
app.run()

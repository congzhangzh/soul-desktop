"""The bar at the top, as on a Mac: Soul's menu, the active app's, the windows, and the clock.

The compositor writes the active window to the file "focus"; the bar watches it."""
import json
import os
import time

from gi.repository import Gio, GioUnix, GLib, Gtk, Pango

from door import ask

CSS = """
.menubar { background: linear-gradient(180deg, #d4d4da, #b4b4bc); color: #1f1f24; border-bottom: 1px solid #5c5c66;
  min-height: 27px; }
.menubar button { background: none; border: none; border-radius: 0; box-shadow: none; padding: 0 10px; margin: 0;
  min-height: 0; color: #1f1f24; font-weight: 400; }
.menubar .app button { font-weight: 700; }
.menubar button:hover, .menubar button:checked { background: #1f1f24; color: #ffffff; }
.menubar .clock { padding: 0 12px; }
popover.menu > contents { background: #b4b4bc; border: 2px solid; border-color: #dcdce2 #5c5c66 #5c5c66 #dcdce2;
  border-radius: 0; box-shadow: none; padding: 0; margin: 0; }
popover.menu button { background: none; border: none; border-radius: 0; box-shadow: none; padding: 6px 12px;
  min-height: 0; }
popover.menu button label { color: #1f1f24; font-weight: 400; }
popover.menu button:hover, popover.menu button:focus { background: #1f1f24; outline: none; }
popover.menu button:hover label, popover.menu button:focus label { color: #ffffff; }
"""


def app_name(app_id):
    try:
        return GioUnix.DesktopAppInfo.new(app_id + ".desktop").get_display_name()
    except TypeError:       # no such file: some apps use another name for their window
        return app_id.rsplit(".", 1)[-1].capitalize()


def menu(name, rows, css=None):
    """A button whose rows() -> [(words, call, details)] are asked for each time it opens."""
    button = Gtk.MenuButton(label=name, css_classes=[css] if css else [])

    def fill(button):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        popover = Gtk.Popover(child=box, has_arrow=False, halign=Gtk.Align.START, css_classes=["menu"])
        for words, call, details in rows():
            label = Gtk.Label(label=words, xalign=0, ellipsize=Pango.EllipsizeMode.END, max_width_chars=40)
            row = Gtk.Button(child=label)
            row.connect("clicked", lambda _, call=call, details=details: (popover.popdown(), ask(call, **details)))
            box.append(row)
        box.set_size_request(200, -1)
        button.set_popover(popover)

    button.set_create_popup_func(fill)
    return button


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

    def window_rows():
        return [(("▫ " if w["minimized"] else "▪ ") + (w["title"] or w["app"]), "focus", {"id": w["id"]})
                for w in reversed(ask("windows"))] or [("No window is open", "windows", {})]

    left.append(menu("Soul", lambda: [(name, "menu", {"id": i}) for i, name in enumerate(ask("menu"))]
                     + [("Soul's own controls    Ctrl+Alt+0", "circle", {})]))
    app = menu("", app_rows, "app")
    left.append(app)
    left.append(menu("Windows", window_rows))
    bar.set_start_widget(left)

    clock = Gtk.Label(css_classes=["clock"])
    bar.set_end_widget(clock)

    def tick():
        clock.set_text(time.strftime("%a %d %b  %H:%M"))
        return True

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

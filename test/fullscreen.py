"""A window in full screen on the monitor NAME, at once or a moment later: python3 fullscreen.py NAME start|later"""
import sys

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk  # noqa: E402

name, how = sys.argv[1:]


def show(app):
    win = Gtk.ApplicationWindow(application=app, default_width=400, default_height=300)
    chosen, = [m for m in win.get_display().get_monitors() if m.get_connector() == name]
    if how == "start":
        win.fullscreen_on_monitor(chosen)
    else:
        GLib.timeout_add(500, lambda: win.fullscreen_on_monitor(chosen))
    win.present()


app = Gtk.Application(application_id="org.example.fullscreen")
app.connect("activate", show)
app.run()

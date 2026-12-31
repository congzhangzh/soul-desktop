"""A small program for systems without foot: what is typed into it, up to Return, goes into the file named."""
import sys

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk  # noqa: E402


def show(app):
    def typed(entry):
        with open(sys.argv[1], "w", encoding="utf-8") as f:
            f.write(entry.get_text())

    entry = Gtk.Entry()
    entry.connect("activate", typed)
    win = Gtk.ApplicationWindow(application=app, default_width=400, default_height=300, child=entry)
    win.present()
    entry.grab_focus()


GLib.set_prgname("org.example.typing")        # the window's name, also where no session bus answers
app = Gtk.Application(application_id="org.example.typing")
app.connect("activate", show)
app.run()

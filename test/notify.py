"""Send one message as an app does: python3 notify.py TITLE BODY [URGENCY]"""
import sys

from gi.repository import Gio, GLib

title, body, urgency = (sys.argv[1:] + ["1"])[:3]
bus = Gio.bus_get_sync(Gio.BusType.SESSION)
name = "org.freedesktop.Notifications"
bus.call_sync(name, "/org/freedesktop/Notifications", name, "Notify",
              GLib.Variant("(susssasa{sv}i)", ("Test", 0, "", title, body, ["yes", "Yes", "no", "No"],
                                               {"urgency": GLib.Variant("y", int(urgency))}, -1)),
              None, Gio.DBusCallFlags.NONE, 5000)

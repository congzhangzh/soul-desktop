"""The lock. The compositor hides everything else before it starts this, and opens again only when this program ends
with the code OPEN; when it ends in any other way, it is started again and Soul stays locked."""
import ctypes
import os
import pwd
import threading
import time

import gi

OPEN = 42
# only what the system's own login check needs; the password is asked of PAM and kept nowhere
SERVICE = b"login"


class Message(ctypes.Structure):
    _fields_ = [("style", ctypes.c_int), ("text", ctypes.c_char_p)]


class Response(ctypes.Structure):
    _fields_ = [("text", ctypes.c_void_p), ("code", ctypes.c_int)]


TALK = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.POINTER(Message)),
                        ctypes.POINTER(ctypes.POINTER(Response)), ctypes.c_void_p)


class Conversation(ctypes.Structure):
    _fields_ = [("talk", TALK), ("data", ctypes.c_void_p)]


def right(password):
    """Is it this user's password? PAM's own helper reads the shadow file, so no special rights are needed."""
    pam, libc = ctypes.CDLL("libpam.so.0"), ctypes.CDLL(None)
    libc.calloc.restype = libc.strdup.restype = ctypes.c_void_p
    libc.calloc.argtypes, libc.strdup.argtypes = [ctypes.c_size_t] * 2, [ctypes.c_char_p]
    pam.pam_start.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.POINTER(Conversation),
                              ctypes.POINTER(ctypes.c_void_p)]
    pam.pam_authenticate.argtypes = pam.pam_end.argtypes = [ctypes.c_void_p, ctypes.c_int]

    @TALK
    def talk(count, messages, responses, _):
        answers = ctypes.cast(libc.calloc(count, ctypes.sizeof(Response)), ctypes.POINTER(Response))    # PAM frees them
        for i in range(count):
            if messages[i].contents.style in (1, 2):        # a question
                answers[i].text = libc.strdup(password.encode())
        responses[0] = answers
        return 0

    handle = ctypes.c_void_p()
    user = pwd.getpwuid(os.getuid()).pw_name.encode()
    if pam.pam_start(SERVICE, user, ctypes.byref(Conversation(talk, None)), ctypes.byref(handle)):
        return False
    answer = pam.pam_authenticate(handle, 1)       # 1: no empty password
    pam.pam_end(handle, answer)
    return answer == 0


gi.require_version("Gdk", "4.0")
gi.require_version("Gtk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Gtk4LayerShell as Layer  # noqa: E402

CSS = """
window { background: linear-gradient(160deg, #2b3145, #14161f); }
label { color: #ffffff; }
.time { font-size: 72px; font-weight: 700; }
.day { font-size: 18px; }
.user { margin-top: 48px; font-weight: 700; }
.wrong { color: #ffb4a8; }
entry { border-radius: 0; min-width: 240px; min-height: 34px; background: #b4b4bc; color: #1f1f24; border: 2px solid;
  border-color: #5c5c66 #dcdce2 #dcdce2 #5c5c66; box-shadow: none; outline: none; }
"""


def activate(app):
    css = Gtk.CssProvider()
    css.load_from_string(CSS)
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_USER)
    win = Gtk.Window(application=app)
    Layer.init_for_window(win)
    Layer.set_namespace(win, "soul-lock")
    Layer.set_layer(win, Layer.Layer.OVERLAY)
    for edge in (Layer.Edge.TOP, Layer.Edge.BOTTOM, Layer.Edge.LEFT, Layer.Edge.RIGHT):
        Layer.set_anchor(win, edge, True)
    Layer.set_exclusive_zone(win, -1)
    Layer.set_keyboard_mode(win, Layer.KeyboardMode.EXCLUSIVE)

    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER, spacing=8)
    clock, day = Gtk.Label(css_classes=["time"]), Gtk.Label(css_classes=["day"])
    who = pwd.getpwuid(os.getuid())
    user = Gtk.Label(label=who.pw_gecos.split(",")[0] or who.pw_name, css_classes=["user"])
    entry, wrong = Gtk.PasswordEntry(placeholder_text="Password"), Gtk.Label(css_classes=["wrong"])
    for part in (clock, day, user, entry, wrong):
        box.append(part)
    win.set_child(box)

    def tick():
        clock.set_text(time.strftime("%H:%M"))
        day.set_text(time.strftime("%A, %d %B"))
        return True

    def answer(good):
        if good:
            os._exit(OPEN)
        entry.set_sensitive(True)
        entry.grab_focus()
        wrong.set_text("That is not your password")

    def entered(_):
        password = entry.get_text()
        entry.set_text("")
        if password:
            entry.set_sensitive(False)      # a wrong one takes PAM a few seconds, on purpose
            wrong.set_text("")
            threading.Thread(target=lambda: GLib.idle_add(answer, right(password)), daemon=True).start()

    entry.connect("activate", entered)
    tick()
    GLib.timeout_add_seconds(1, tick)
    win.present()
    entry.grab_focus()


if __name__ == "__main__":
    app = Gtk.Application(application_id="org.soul.Lock", flags=Gio.ApplicationFlags.NON_UNIQUE)
    app.connect("activate", activate)
    app.run()
    raise SystemExit(1)     # closed without the password: Soul stays locked

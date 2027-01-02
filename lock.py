"""The lock, and the login screen, which is the same with a choice of users. The compositor hides everything else before
it starts this, and opens again only when this program ends with the code OPEN; when it ends in any other way, it is
started again and Soul stays locked."""
import json
import os
import pwd
import socket
import threading
import time

import gi

import pam

OPEN = 42
SERVICE, WRONG = "login", "That is not your password"
LOGIN = os.environ.get("SOUL_LOGIN", "")        # the login screen: login.py listens there, and anybody may come in


def right(user, password):
    """"" when it is this user's password, or what to say. On the login screen it goes to login.py, which is root."""
    if not LOGIN:
        check = pam.Login(SERVICE, user)
        try:
            return "" if check.right(password) else WRONG
        finally:
            check.end()
    try:
        with socket.socket(socket.AF_UNIX) as door:
            door.connect(LOGIN)
            door.sendall(json.dumps({"user": user, "password": password}).encode() + b"\n")
            return json.loads(door.makefile(encoding="utf-8").readline())["no"]
    except (OSError, ValueError, KeyError):
        return "The login does not answer, try again"


def people():
    """Who can log in, by name: the accounts of persons, not those of the system's own programs."""
    found = [who for who in pwd.getpwall() if 1000 <= who.pw_uid < 60000
             and os.path.basename(who.pw_shell) not in ("nologin", "false", "")]
    return sorted(found, key=lambda who: who.pw_uid)


gi.require_version("Gdk", "4.0")
gi.require_version("Gtk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Gtk4LayerShell as Layer  # noqa: E402

from theme import wear  # noqa: E402

CSS = """
window { background: linear-gradient(160deg, #2b3145, #14161f); }
label { color: #ffffff; }
.time { font-size: 72px; font-weight: 700; }
.day { font-size: 18px; }
.user { margin-top: 48px; font-weight: 700; }
.wrong { color: #ffb4a8; }
.who { border-radius: 0; background: none; color: #ffffff; border: 2px solid transparent; box-shadow: none; }
.who:checked { background: #3b4564; border-color: #dcdce2 #5c5c66 #5c5c66 #dcdce2; }
entry { border-radius: 0; min-width: 240px; min-height: 34px; background: #b4b4bc; color: #1f1f24; border: 2px solid;
  border-color: #5c5c66 #dcdce2 #dcdce2 #5c5c66; box-shadow: none; outline: none; }
"""


def activate(app):
    wear(CSS)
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
    chosen = people() if LOGIN else [pwd.getpwuid(os.getuid())]
    names = [who.pw_gecos.split(",")[0] or who.pw_name for who in chosen]
    if len(chosen) > 1:
        user = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["user"])
        faces = []
        for who, name in zip(chosen, names, strict=True):
            button = Gtk.ToggleButton(label=name, css_classes=["who"], group=faces[0] if faces else None,
                                      active=not faces, focusable=False)
            button.connect("toggled", lambda button, who=who: button.get_active() and choose(who))
            user.append(button)
            faces.append(button)

        def other(_, key, *__):
            """Up and Down: another name, while the words still go into the field."""
            step = {Gdk.KEY_Up: -1, Gdk.KEY_Down: 1}.get(key)
            if step and user.get_sensitive():
                faces[(chosen.index(now[0]) + step) % len(faces)].set_active(True)
            return bool(step)

        arrows = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        arrows.connect("key-pressed", other)
        win.add_controller(arrows)
    else:
        user = Gtk.Label(label=names[0] if names else "No user can log in here", css_classes=["user"])
    now = chosen[:1]

    def choose(who):
        now[:] = [who]
        entry.set_text("")
        wrong.set_text("")
        entry.grab_focus()

    entry, wrong = Gtk.PasswordEntry(placeholder_text="Password"), Gtk.Label(css_classes=["wrong"])
    for part in (clock, day, user, entry, wrong):
        box.append(part)
    win.set_child(box)

    def tick():
        clock.set_text(time.strftime("%H:%M"))
        day.set_text(time.strftime("%A, %d %B"))
        return True

    def answer(no):
        if not no:
            os._exit(OPEN)
        user.set_sensitive(True)
        entry.set_sensitive(True)
        entry.grab_focus()
        wrong.set_text(no)

    def entered(_):
        password = entry.get_text()
        entry.set_text("")
        if password and now:
            name = now[0].pw_name
            user.set_sensitive(False)
            entry.set_sensitive(False)      # a wrong one takes PAM a few seconds, on purpose
            wrong.set_text("")
            threading.Thread(target=lambda: GLib.idle_add(answer, right(name, password)), daemon=True).start()

    entry.connect("activate", entered)
    tick()
    GLib.timeout_add_seconds(1, tick)
    win.present()
    entry.grab_focus()


if __name__ == "__main__":
    if "SOUL_PART" in os.environ:       # its name in the journal
        GLib.set_prgname(os.environ["SOUL_PART"])
    app = Gtk.Application(application_id="org.soul.Lock", flags=Gio.ApplicationFlags.NON_UNIQUE)
    app.connect("activate", activate)
    app.run()
    raise SystemExit(1)     # closed without the password: Soul stays locked

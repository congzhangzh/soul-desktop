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
from sessions import sessions

OPEN = 42
SERVICE, WRONG = "login", "That is not your password"
LOGIN = os.environ.get("SOUL_LOGIN", "")        # the login screen: login.py listens there, and anybody may come in


CHOICES = os.path.expanduser("~/desktops.json")          # of the login screen: who chose which desktop the last time


def right(user, password, desktop="soul"):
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
            door.sendall(json.dumps({"user": user, "password": password, "desktop": desktop}).encode() + b"\n")
            return json.loads(door.makefile(encoding="utf-8").readline())["no"]
    except (OSError, ValueError, KeyError):
        return "The login does not answer, try again"


def chosen_before():
    try:
        with open(CHOICES, encoding="utf-8") as f:
            return dict(json.load(f))
    except (OSError, ValueError, TypeError):
        return {}


def remember(user, desktop):
    try:
        with open(f"{CHOICES}.new", "w", encoding="utf-8") as f:
            json.dump(chosen_before() | {user: desktop}, f)
        os.replace(f"{CHOICES}.new", CHOICES)
    except OSError:         # no home to write to: Soul is offered first the next time
        pass


def people():
    """Who can log in, by name: the accounts of persons, not those of the system's own programs."""
    return sorted(filter(pam.person, pwd.getpwall()), key=lambda who: who.pw_uid)


gi.require_version("Gdk", "4.0")
gi.require_version("Gtk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Gtk4LayerShell as Layer  # noqa: E402

from theme import wear  # noqa: E402

CSS = """
window { background: linear-gradient(160deg, #2b3145, #14161f); }
label { color: #ffffff; }
.time { font-size: 54pt; font-weight: 700; }
.day { font-size: 13.5pt; }
.user { margin-top: 48px; font-weight: 700; }
.wrong { color: #ffb4a8; }
.who { border-radius: 0; background: none; color: #ffffff; border: 2px solid transparent; box-shadow: none; }
.who:checked { background: #3b4564; border-color: #dcdce2 #5c5c66 #5c5c66 #dcdce2; }
.desks { margin-top: 28px; }
.desks .who { font-size: 9.75pt; }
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

    def step_with(back, on, buttons, ready=lambda: True):
        """Two keys that choose the button before and after, while the words still go into the field."""
        def pressed(_, key, *__):
            step = {back: -1, on: 1}.get(key)
            if not step or not ready():
                return False
            if user.get_sensitive():
                active = next(i for i, button in enumerate(buttons) if button.get_active())
                buttons[(active + step) % len(buttons)].set_active(True)
            return True

        arrows = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        arrows.connect("key-pressed", pressed)
        win.add_controller(arrows)

    if len(chosen) > 1:
        user = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["user"])
        faces = []
        for who, name in zip(chosen, names, strict=True):
            button = Gtk.ToggleButton(label=name, css_classes=["who"], group=faces[0] if faces else None,
                                      active=not faces, focusable=False)
            button.connect("toggled", lambda button, who=who: button.get_active() and choose(who))
            user.append(button)
            faces.append(button)

        step_with(Gdk.KEY_Up, Gdk.KEY_Down, faces)
    else:
        user = Gtk.Label(label=names[0] if names else "No user can log in here", css_classes=["user"])
    now = chosen[:1]

    def choose(who):
        now[:] = [who]
        entry.set_text("")
        wrong.set_text("")
        show_desk()
        entry.grab_focus()

    entry, wrong = Gtk.PasswordEntry(placeholder_text="Password"), Gtk.Label(css_classes=["wrong"])
    for part in (clock, day, user, entry, wrong):
        box.append(part)

    # The other desktops of this computer, on its own screen only: they need one.
    known = sessions() if LOGIN and os.environ.get("XDG_SEAT") else {}
    desk, before = ["soul"], chosen_before()
    row, desks = Gtk.Box(halign=Gtk.Align.CENTER, spacing=4, css_classes=["desks"]), {}
    for name, about in known.items() if len(known) > 1 else ():
        desks[name] = button = Gtk.ToggleButton(label=about[0] if about else "Soul", css_classes=["who"],
                                                group=desks.get("soul"), active=not desks, focusable=False)
        button.connect("toggled", lambda button, name=name: button.get_active() and desk.__setitem__(0, name))
        row.append(button)
    if desks:
        box.append(row)
        step_with(Gdk.KEY_Left, Gdk.KEY_Right, [*desks.values()], lambda: not entry.get_text())

    def show_desk():
        """The desktop that this user had the last time."""
        if desks and now:
            desks.get(before.get(now[0].pw_name), desks["soul"]).set_active(True)

    show_desk()
    win.set_child(box)

    def tick():
        clock.set_text(time.strftime("%H:%M"))
        day.set_text(time.strftime("%A, %d %B"))
        return True

    def answer(no):
        if not no:
            if desks:
                remember(now[0].pw_name, desk[0])
            os._exit(OPEN)
        user.set_sensitive(True)
        row.set_sensitive(True)
        entry.set_sensitive(True)
        entry.grab_focus()
        wrong.set_text(no)

    def entered(_):
        password = entry.get_text()
        entry.set_text("")
        if password and now:
            name = now[0].pw_name
            user.set_sensitive(False)
            row.set_sensitive(False)
            entry.set_sensitive(False)      # a wrong one takes PAM a few seconds, on purpose
            wrong.set_text("")
            threading.Thread(target=lambda: GLib.idle_add(answer, right(name, password, desk[0])), daemon=True).start()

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

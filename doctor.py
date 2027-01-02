"""soul doctor: is everything here that Soul takes from the system? Exit 1 names what to install.
Then, does the desktop that runs work? Hints about what people miss without knowing why; they don't change the exit
code. It only looks: nothing is started, unlocked, installed or written. With --json: for the circle's menu."""
import json
import os
import shutil
import socket
import subprocess
import sys
import threading

import dm

INSTALL = {     # the first one that is here says which of the names below are right
    "apt": "sudo apt install", "dnf": "sudo dnf install", "zypper": "sudo zypper install", "pacman": "sudo pacman -S"}
NEEDS = {       # what: its packages in Debian, Fedora, openSUSE and Arch
    "gi": ("python3-gi", "python3-gobject", "python3-gobject", "python-gobject"),
    "cairo": ("python3-cairo", "python3-cairo", "python3-cairo", "python-cairo"),
    "gi with cairo": ("python3-gi-cairo", "python3-gobject", "python3-gobject-cairo", "python-gobject"),
    # Fedora has what GTK's description of itself needs in a package that nothing asks for
    "Gtk 4.0": ("gir1.2-gtk-4.0", "gtk4 gobject-introspection", "typelib-1_0-Gtk-4_0 python3-gobject-Gdk", "gtk4"),
    "Gtk4LayerShell 1.0": ("libgtk4-layer-shell0 gir1.2-gtk4layershell-1.0", "gtk4-layer-shell",
                           "libgtk4-layer-shell0 typelib-1_0-Gtk4LayerShell-1_0", "gtk4-layer-shell"),
    "GioUnix 2.0": ("gir1.2-glib-2.0", "glib2", "typelib-1_0-Gio-2_0", "glib2"),
    "dbus-run-session": ("dbus-daemon", "dbus-daemon", "dbus-1-daemon", "dbus"),
    "dconf": ("dconf-cli", "dconf", "dconf", "dconf"),
    "grim": ("grim",) * 4,
    "wtype": ("wtype",) * 4,
}
TRY = {         # used once, for a part of it can be missing
    "gi": "import gi",
    "cairo": "import cairo",
    "gi with cairo": "import gi; gi.require_foreign('cairo')",
    "Gtk 4.0": "import gi; gi.require_version('Gtk', '4.0'); from gi.repository import Gtk",
    "Gtk4LayerShell 1.0": "import gi; gi.require_version('Gtk4LayerShell', '1.0'); "
                          "from gi.repository import Gtk4LayerShell; Gtk4LayerShell.get_major_version()",
    "GioUnix 2.0": "import gi; gi.require_version('GioUnix', '2.0'); from gi.repository import GioUnix",
}
XWAYLAND = "xwayland", "xorg-x11-server-Xwayland", "xwayland", "xorg-xwayland"
KIND = next((i for i, tool in enumerate(INSTALL) if shutil.which(tool)), None)


def install(names):
    """The command for one of the names, in the order Debian, Fedora, openSUSE, Arch."""
    if KIND is None:
        return f"install it; Debian's name for it: {names[0]}"
    return f"{[*INSTALL.values()][KIND]} {names[KIND]}"


def there(what):
    if what not in TRY:
        return shutil.which(what) is not None
    return subprocess.run([sys.executable, "-c", TRY[what]], capture_output=True).returncode == 0


def running():
    """The environment of the Soul that runs: the shell here may belong to another desktop, or to ssh."""
    base = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    names = [f"{base}/soul-desktop", f"{base}/soul-session", f"{base}/soul"]
    for state in [os.environ["SOUL_STATE"]] if os.environ.get("SOUL_STATE") else names:
        try:
            with open(f"{state}/pid", encoding="utf-8") as f:
                process = f"/proc/{int(f.read())}"
            with open(f"{process}/cmdline", "rb") as f:         # the number may be another program's by now
                ours = b"compositor.py" in f.read() and os.stat(process).st_uid == os.getuid()
            with open(f"{process}/environ", encoding="utf-8", errors="replace") as f:
                if ours:
                    return dict(line.split("=", 1) for line in f.read().split("\0") if "=" in line)
        except (OSError, ValueError):
            pass
    return None


class Bus:
    """The running Soul's session bus. A question starts no program and waits two seconds at most."""
    def __init__(self, address):
        from gi.repository import Gio
        self.stop = Gio.Cancellable()
        timer = threading.Timer(2, self.stop.cancel)
        timer.start()
        try:
            self.bus = Gio.DBusConnection.new_for_address_sync(
                address, Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION,
                None, self.stop)
        finally:
            timer.cancel()

    def ask(self, name, path, interface, method, kind="()", *what):
        from gi.repository import Gio, GLib
        return self.bus.call_sync(name, path, interface, method, GLib.Variant(kind, what), None,
                                  Gio.DBusCallFlags.NO_AUTO_START, 2000, None).unpack()[0]

    def value(self, name, path, interface, what):
        return self.ask(name, path, "org.freedesktop.DBus.Properties", "Get", "(ss)", interface, what)

    def has(self, name):
        """"runs", "can" (it starts when a program needs it) or None"""
        me = "org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus"
        if self.ask(*me, "NameHasOwner", "(s)", name):
            return "runs"
        return "can" if name in self.ask(*me, "ListActivatableNames") else None


# Each check gives (what it saw,) when all is well, else (what the user notices, what repairs it).
def keychain(env, bus):
    name, why = "org.freedesktop.secrets", "programs forget their logins"
    there = bus.has(name)
    if there != "runs":
        return ("starts when a program needs it",) if there else (
            f"none is here: {why}", install(("gnome-keyring",) * 4))
    place = bus.ask(name, "/org/freedesktop/secrets", "org.freedesktop.Secret.Service", "ReadAlias", "(s)", "default")
    if place == "/":
        return f"it is empty yet: {why}", "the first program that saves a login asks you for a password for it"
    if bus.value(name, place, "org.freedesktop.Secret.Collection", "Locked"):
        return f"it is locked: {why}, or ask for its password", \
            "unlock it in Passwords and Keys; it opens by itself when its password is that of your login"
    return ("open",)


def screen(env, bus):
    name = "org.freedesktop.portal.Desktop"
    if bus.has("org.freedesktop.impl.portal.desktop.wlr"):      # installed, but it ended with an earlier desktop, say
        repair = ("systemctl --user restart xdg-desktop-portal",)
    else:
        repair = install(("xdg-desktop-portal-wlr slurp",) * 4), "then log out and in"
    there = bus.has(name)
    if there != "runs":
        return ("starts when a program needs it",) if there else (
            "nobody offers it: OBS and video calls find no screen", *repair)
    from gi.repository import GLib
    try:
        kinds = bus.value(name, "/org/freedesktop/portal/desktop", "org.freedesktop.portal.ScreenCast",
                          "AvailableSourceTypes")
    except GLib.Error as error:
        if error.matches(GLib.quark_from_string("g-io-error-quark"), 24):       # no answer in time
            raise
        kinds = 0
    return ("offered",) if kinds else ("no screen is offered: OBS and video calls find none", *repair)


def sound(env, bus):
    here = env.get("PIPEWIRE_RUNTIME_DIR") or env.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    with socket.socket(socket.AF_UNIX) as door:
        door.settimeout(2)
        try:
            door.connect(f"{here}/pipewire-0")
            missing = None if mine("wireplumber", "pipewire-media-") else "wireplumber"
        except OSError:
            missing = "pipewire"
    if not missing:
        return ("PipeWire runs",)
    repair = f"systemctl --user enable --now {missing}" if shutil.which(missing) else (
        install(("pipewire wireplumber",) * 4))
    return f"{missing} does not run: no sound, no microphone, no screen sharing", repair


def mine(*names):
    """The user's own processes with one of these names, or all of them."""
    found = []
    for number in filter(str.isdigit, os.listdir("/proc")):
        try:
            with open(f"/proc/{number}/comm", encoding="utf-8", errors="replace") as f:
                if os.stat(f"/proc/{number}").st_uid == os.getuid() and (not names or f.read().strip() in names):
                    found.append(number)
        except OSError:         # it ended just now
            pass
    return found


def x11(env, bus):
    if shutil.which("Xwayland", path=env.get("PATH")):
        return ("Xwayland is here",)
    return "no Xwayland: older programs don't open", install(XWAYLAND)


def watchers(env, bus):
    """Programs that follow files share a small number of watchers; those in containers count too, but are not seen."""
    used = 0
    for number in mine():
        try:
            for door in os.scandir(f"/proc/{number}/fd"):
                used += os.readlink(door.path) == "anon_inode:inotify"
        except OSError:
            pass
    with open("/proc/sys/fs/inotify/max_user_instances", encoding="utf-8") as f:
        limit = int(f.read())
    words = f"{used} of {limit} are used"
    if used < limit * 0.8:
        return (words,)
    return f"{words}: programs react late or fail without a clear reason", \
        f"echo fs.inotify.max_user_instances={max(1024, limit * 4)} | sudo tee /etc/sysctl.d/50-inotify.conf" \
        " && sudo sysctl --system"


def code(env, bus):
    os.environ.update({name: env[name] for name in ("SOUL_HOME", "SOUL_STATE", "SOUL_CORE")})
    import gi
    gi.require_version("Gtk", "4.0")
    from apps import new_version_waits
    return {"": ("the newest runs",), "reload": ("a new version waits", "press Super+R; your windows stay"),
            "log out": ("a new version waits", "log out and in")}[new_version_waits()]


HINTS = {"Keychain": keychain, "Screen sharing": screen, "Sound": sound, "X11 programs": x11, "File watchers": watchers,
         "Soul's code": code}


def hints(env):
    """For each of them: its name, what was seen, and what repairs it, a line or two, when it needs a look."""
    try:
        bus = Bus(env.get("DBUS_SESSION_BUS_ADDRESS", ""))
    except Exception:
        bus = None
    for name, look in HINTS.items():
        try:
            words, *repair = look(env, bus)
        except Exception:       # one broken answer is one line, never the end
            words, repair = "no answer", ["it hangs, or Soul's session bus does; log out and in"]
        yield name, words, repair


def for_menu(name, words, repair):
    """A line for the circle's menu: a first line of the repair that is a command is one to copy."""
    command = repair[0] if repair and repair[0].startswith(("sudo ", "soul ", "systemctl ", "echo ")) else None
    print(json.dumps({"name": name, "ok": not repair, "words": words, "command": command,
                      "then": repair[1:] if command else repair}), flush=True)


def line(name, words, repair):
    print(f"{'look' if repair else 'ok':8}{name}: {words}")
    for more in repair:
        print(f"{'':10}{more}")


def greets():
    if not shutil.which("systemctl"):
        return "this system has its own way", []
    words, *repair = dm.look()
    return words, repair


missing, menu, env = [], "--json" in sys.argv, running()
for what in NEEDS:
    if not there(what):
        missing.append(what)
    if not menu:
        print("missing" if what in missing else "ok     ", what)
packages = " ".join(dict.fromkeys(NEEDS[what][KIND or 0] for what in missing))
how = "" if KIND is None else [*INSTALL.values()][KIND]
if menu:
    for_menu("Packages", f"missing: {', '.join(missing)}" if missing else "all are here", missing and [
        f"{how} {packages}" if how else f"install them; Debian's names for them: {packages}"])
    for_menu("Display manager", *greets())
    for hint in hints(env) if env else ():
        for_menu(*hint)
    sys.exit(bool(missing))
if missing:
    print(f"\ninstall them with:\n  {how} {packages}" if how else
          f"\ninstall them; Debian's names for them:\n  {packages}")
print()
line("Display manager", *greets())
print("\nThe desktop that runs:" if env else
      "\nNo Soul runs now. Run this again while it does: it then looks at the desktop too.")
for hint in hints(env) if env else ():
    line(*hint)
sys.exit(bool(missing))

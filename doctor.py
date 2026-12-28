"""soul doctor: is everything here that Soul takes from the system? Exit 1 names what to install."""
import shutil
import sys

NEEDS = {   # what: (Debian package, Fedora package)
    "gi": ("python3-gi", "python3-gobject"),
    "cairo": ("python3-cairo", "python3-cairo"),
    "gi with cairo": ("python3-gi-cairo", "python3-gobject"),
    "Gtk 4.0": ("gir1.2-gtk-4.0", "gtk4"),
    "Gtk4LayerShell 1.0": ("libgtk4-layer-shell0 gir1.2-gtk4layershell-1.0", "gtk4-layer-shell"),
    "GioUnix 2.0": ("gir1.2-glib-2.0", "glib2"),
    "dbus-run-session": ("dbus-daemon", "dbus-daemon"),
    "dconf": ("dconf-cli", "dconf"),
    "grim": ("grim", "grim"),
    "wtype": ("wtype", "wtype"),
}


def there(what):
    if what == "gi with cairo":
        try:
            import gi
            gi.require_foreign("cairo")
            return True
        except (ImportError, AttributeError):
            return False
    if " " in what:
        try:
            import gi
            name, version = what.split()
            gi.require_version(name, version)
            if name == "Gtk4LayerShell":      # Debian's binding comes without its library: use it once
                from gi.repository import GLib, Gtk4LayerShell
                try:
                    Gtk4LayerShell.get_major_version()
                except GLib.Error:
                    return False
            return True
        except (ImportError, ValueError):
            return False
    if what in ("gi", "cairo"):
        try:
            __import__(what)
            return True
        except ImportError:
            return False
    return shutil.which(what) is not None


missing = [what for what in NEEDS if not there(what)]
for what in NEEDS:
    print("missing" if what in missing else "ok     ", what)
if missing:
    fedora = shutil.which("dnf") is not None
    packages = " ".join(dict.fromkeys(NEEDS[what][fedora] for what in missing))
    print(f"\ninstall them with:\n  sudo {'dnf' if fedora else 'apt'} install {packages}")
sys.exit(bool(missing))

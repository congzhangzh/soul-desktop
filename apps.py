"""What Soul's parts share: an app's name and icon, a menu's row, and when a part starts again."""
import functools
import os

from gi.repository import Gio, GioUnix, GLib, Gtk

if "SOUL_PART" in os.environ:       # GTK writes to the journal by itself, with this name
    GLib.set_prgname(os.environ.pop("SOUL_PART"))
    os.environ.pop("LD_PRELOAD", None)      # for this part alone, not for the programs it starts

# call its methods on the class: PyGObject 3.50 (Debian 13) does not know them on an app
DesktopAppInfo = GioUnix.DesktopAppInfo


@functools.lru_cache(maxsize=None)
def app_info(name):
    """The app for a window's app id, or None: most use their file's name, some only its StartupWMClass."""
    if not name:
        return None
    try:
        return DesktopAppInfo.new(name + ".desktop")
    except TypeError:       # no such file
        pass
    for info in Gio.AppInfo.get_all():
        # called on the class: PyGObject 3.50 (Debian 13) does not know it as a method
        names = DesktopAppInfo.get_startup_wm_class(info) or "", info.get_id().removesuffix(".desktop")
        if name.lower() in map(str.lower, names):
            return info
    return None


def app_id(name):
    info = app_info(name)
    return info.get_id() if info else name


def app_name(name):
    info = app_info(name)
    return info.get_display_name() if info else name.rsplit(".", 1)[-1].capitalize()


def app_icon(name):
    info = app_info(name)
    return (info and info.get_icon()) or Gio.ThemedIcon.new("application-x-executable")


def new_version_waits():
    """The code is newer than the compositor that runs. "reload": its Python part, which can be loaded while the windows
    stay; "log out": the core that holds the windows; "": it is not."""
    home, state = os.environ["SOUL_HOME"], os.environ["SOUL_STATE"]
    core = f"{home}/core.c" if os.path.exists(f"{home}/core.c") else os.environ["SOUL_CORE"]
    if os.stat(core).st_mtime > os.stat(f"{state}/pid").st_mtime:
        return "log out"
    with open(f"{state}/code", encoding="utf-8") as f:
        return "" if f.read() == str(os.stat(f"{home}/compositor.py").st_mtime_ns) else "reload"


def row(child, **more):
    """A button in a menu. The pointer takes the keyboard's place along, so one row is lit, never two; but only when it
    moved: a new theme moves the rows under a pointer that rests, while the keys go on."""
    button, pointer = Gtk.Button(child=child, **more), Gtk.EventControllerMotion()

    def moved(_, x, y):
        at = [round(n) for n in button.translate_coordinates(button.get_root(), x, y)]
        if at != row.pointer:
            row.pointer = at
            button.grab_focus()

    for signal in ("enter", "motion"):
        pointer.connect(signal, moved)
    button.add_controller(pointer)
    return button


row.pointer = None


def follow_code(app, *files):
    """A part ends when its code was saved, or the compositor took new themes, and is started again. Not when the
    compositor's code changed too: a new part with an old compositor is half a desktop."""
    def saved():
        try:
            with open(f"{os.environ['SOUL_STATE']}/themes", encoding="utf-8") as f:
                themes = f.read()
        except FileNotFoundError:       # a compositor from before it wrote this
            themes = ""
        return [themes, *(os.stat(path).st_mtime_ns for path in (*files, __file__))]

    started = saved()

    def look():
        if saved() != started and not new_version_waits():
            app.quit()
            return False
        return True

    GLib.timeout_add(700, look)

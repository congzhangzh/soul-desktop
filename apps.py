"""What Soul's parts share: which installed app a window belongs to, and when a part starts again."""
import functools
import os

from gi.repository import Gio, GioUnix, GLib


@functools.lru_cache(maxsize=None)
def app_info(name):
    """The app for a window's app id, or None: most use their file's name, some only its StartupWMClass."""
    if not name:
        return None
    try:
        return GioUnix.DesktopAppInfo.new(name + ".desktop")
    except TypeError:       # no such file
        pass
    for info in Gio.AppInfo.get_all():
        # called on the class: PyGObject 3.50 (Debian 13) does not know it as a method
        names = GioUnix.DesktopAppInfo.get_startup_wm_class(info) or "", info.get_id().removesuffix(".desktop")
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
    """The compositor's code is newer than the compositor that runs: only a new start of Soul brings it."""
    home, state = os.environ["SOUL_HOME"], os.environ["SOUL_STATE"]
    code = [path for path in (f"{home}/compositor.py", f"{home}/core.c") if os.path.exists(path)]
    return max(os.stat(path).st_mtime for path in code) > os.stat(f"{state}/pid").st_mtime


def follow_code(app, *files):
    """A part ends when its code was saved, and is started again. Not when the compositor's code changed too: a new part
    with an old compositor is half a desktop."""
    def saved():
        return [os.stat(path).st_mtime_ns for path in files]

    started = saved()

    def look():
        if saved() != started and not new_version_waits():
            app.quit()
            return False
        return True

    GLib.timeout_add(700, look)

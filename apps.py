"""Which installed app a window or a message belongs to."""
import functools

from gi.repository import Gio, GioUnix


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

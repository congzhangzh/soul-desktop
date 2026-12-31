"""How Soul's own parts look. Their style is written once, in Soul's colours; a theme says which colours stand for them.
The compositor writes the chosen theme to the file "dock", and a part changes while it runs."""
import json
import os
import re

SANS = '"Tahoma", "Helvetica", "Nimbus Sans", "Liberation Sans", sans-serif'
# face: menus, tiles and bars; light and dark: their edges; title: headings, the active window, the row under the
# pointer; on_title: the words there; over: a tile under the pointer; panel: behind the messages; mark: what is chosen
# now; back: the backdrop, best one colour, which is cheap over a slow line; dim: the backdrop of the lock; more: CSS
# of its own.
THEMES = {
    "soul": {"name": "Soul"},
    "dos": {"name": "DOS", "face": "#aaaaaa", "light": "#ffffff", "dark": "#555555", "title": "#00aaaa",
            "on_title": "#000000", "over": "#55ffff", "panel": "#0000aa", "mark": "#00aa00", "back": "#0000aa",
            "dim": "#000000", "font": '"Px437 IBM VGA8", "DejaVu Sans Mono", "Liberation Mono", monospace',
            "more": ".panel .none { color: #ffff55; } .front .line { background: #ffff55; }"},
    "win31": {"name": "Windows 3.1", "face": "#c0c0c0", "light": "#ffffff", "dark": "#808080", "title": "#000080",
              "on_title": "#ffffff", "over": "#d8d8d8", "panel": "#ffffff", "mark": "#808080", "back": "#9c9c9c",
              "dim": "#404040", "font": SANS,
              "more": ".menubar, .menu, popover.menu > contents { background: #ffffff; }"
                      " .menu label, .menubar button { font-weight: 700; }"},
    "win95": {"name": "Windows 95", "face": "#c0c0c0", "light": "#ffffff", "dark": "#808080", "title": "#000080",
              "on_title": "#ffffff", "over": "#cccccc", "panel": "#c0c0c0", "mark": "#808080", "back": "#008080",
              "dim": "#004040", "font": SANS, "more": ""},
    "win2000": {"name": "Windows 2000", "face": "#d4d0c8", "light": "#ffffff", "dark": "#808080", "title": "#0a246a",
                "on_title": "#ffffff", "over": "#dedbd5", "panel": "#d4d0c8", "mark": "#808080", "back": "#3a6ea5",
                "dim": "#1d3753", "font": SANS,
                "more": ".bar, .menu .head, .panel .head { background: linear-gradient(90deg, #0a246a, #a6caf0); }"},
    "winxp": {"name": "Windows XP", "face": "#ece9d8", "light": "#ffffff", "dark": "#aca899", "title": "#245edb",
              "on_title": "#ffffff", "over": "#c1d2ee", "panel": "#d6dff7", "mark": "#316ac5", "back": "#5a8edc",
              "dim": "#003399", "font": SANS,
              "more": """
window.desk { background: linear-gradient(180deg, #3f7fdc, #a9cbf5 62%, #7db53c 66%, #4c8a1f); }
.menubar { background: linear-gradient(180deg, #3f8cf3, #245edb 20%, #1941a5); border-color: #0f2c77; }
.menubar button { color: #ffffff; }
.bar, .menu .head, .panel .head { background: linear-gradient(180deg, #3f8cf3, #0054e3 25%, #0047c5); }
.front { background: linear-gradient(180deg, #3f8cf3, #245edb 12%, #1941a5); padding: 3px 6px; border-radius: 8px; }
.front .line { background: #0f2c77; }
.front .tile { background: none; border-color: transparent; border-radius: 4px; }
.front button.tile:hover { background: #4f95f7; }
.front .dot { background: #ffffff; }
.menu, popover.menu > contents { background: #ffffff; border-color: #aca899; }
"""},
    "solaris": {"name": "Solaris", "face": "#aeb2c3", "light": "#e4e7f0", "dark": "#5b5f70", "title": "#b24d7a",
                "on_title": "#ffffff", "over": "#c3c7d6", "panel": "#959ab0", "mark": "#7a7f94", "back": "#4d7088",
                "dim": "#2f4656", "font": '"Lucida Sans", "Helvetica", "Nimbus Sans", "Liberation Sans", sans-serif',
                "more": """
.front { background: #aeb2c3; border: 3px solid; border-color: #e4e7f0 #5b5f70 #5b5f70 #e4e7f0; padding: 4px; }
.front .line { background: #5b5f70; }
.inspector { background: #3c5a6e; }
"""},
}


def dress(css, name):
    t = THEMES.get(name) or THEMES["soul"]
    if "face" not in t:
        return css
    colours = {
        "background: #1f1f24; color: #ffffff": f"background: {t['title']}; color: {t['on_title']}",
        "background: #1f1f24": f"background: {t['title']}", "#1f1f24": "#000000",
        "#dcdce2": t["light"], "#5c5c66": t["dark"], "#8d8d98": t["panel"], "#7c7c86": t["mark"], "#6d6d78": t["dark"],
        "#4b5678": t["back"], "#23273a": t["back"], "#2b3145": t["dim"], "#14161f": t["dim"],
        **dict.fromkeys(("#b4b4bc", "#d4d4da", "#b9b9c2", "#85858f"), t["face"]),
        **dict.fromkeys(("#cdcdd6", "#9a9aa5"), t["over"])}
    css = re.sub("|".join(map(re.escape, colours)), lambda found: colours[found[0]], css)
    return (f"{css}\n* {{ font-family: {t['font']}; }}\n.menu button:hover label, .menu button:focus label,"
            f" popover.menu button:hover label, popover.menu button:focus label, .menubar button:hover,"
            f" .menubar button:checked, .panel .head > label {{ color: {t['on_title']}; }}\n{t['more']}")


def for_core(name):
    """The title bars that Soul draws: the active one, the others, the line below, the words on the active one and on
    the others, the light edge."""
    t = THEMES[name]
    if "face" not in t:
        return 0xCCCCD4, 0x9E9EA8, 0x666673, 0x212126, 0x212126, 0xCCCCD4
    return tuple(int(c[1:], 16) for c in (t["title"], t["face"], t["dark"], t["on_title"], "#000000", t["light"]))


def for_buttons(name):
    """The tiles in a title bar, as those in the dock: the face and the one under the pointer (two colours each), the
    light and the dark edge, the sign."""
    t = THEMES[name]
    if "face" not in t:
        return (0xB9B9C2, 0x85858F), (0xCDCDD6, 0x9A9AA5), 0xDCDCE2, 0x5C5C66, 0x1F1F24
    face, over, light, dark = (int(t[key][1:], 16) for key in ("face", "over", "light", "dark"))
    return (face, face), (over, over), light, dark, 0


def for_menu(name):
    """The menu over the green button: its face, light and dark edge, its pictures (and behind the chosen one), and the
    chosen one itself."""
    t = THEMES[name]
    if "face" not in t:
        return 0xB4B4BC, 0xDCDCE2, 0x5C5C66, 0x1F1F24, 0xFFFFFF
    return tuple(int(t[key][1:], 16) for key in ("face", "light", "dark", "title", "on_title"))


def wear(css):
    """Put this style on the program's windows, in the chosen theme, and follow the choice."""
    from gi.repository import Gdk, Gio, Gtk     # here: the compositor reads the themes too, and has no GTK
    provider = Gtk.CssProvider()
    state = Gio.File.new_for_path(f"{os.environ['SOUL_STATE']}/dock")

    def follow(*_):
        name = json.loads(state.load_contents()[1]).get("theme", "soul") if state.query_exists() else "soul"
        if name != wear.now:
            wear.now = name
            provider.load_from_string(dress(css, name))

    wear.now = None
    follow()
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_USER)
    wear.watch = state.monitor_file(Gio.FileMonitorFlags.WATCH_MOVES)
    wear.watch.connect("changed", follow)

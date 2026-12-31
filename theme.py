"""How Soul's own parts look. Their style is written once, in Soul's colours; a theme says which colours stand for them.
The compositor writes the chosen theme to the file "dock", and a part changes while it runs."""
import json
import os
import re

SANS = '"Tahoma", "Helvetica", "Nimbus Sans", "Liberation Sans", sans-serif'
# face: menus, tiles and bars; light and dark: their edges; title: headings, the active window, the row under the
# pointer; on_title: the words there; over: a tile under the pointer; panel: behind the messages; mark: what is chosen
# now; back: the backdrop, best one colour, which is cheap over a slow line; dim: the backdrop of the lock; more: CSS
# of its own. When these do not fit a title bar: bars, see for_core(); buttons: the three, also under the pointer.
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
    "next": {"name": "NeXTSTEP", "face": "#aaaaaa", "light": "#ffffff", "dark": "#555555", "title": "#000000",
             "on_title": "#ffffff", "over": "#d0d0d0", "panel": "#aaaaaa", "mark": "#555555", "back": "#54546c",
             "dim": "#000000", "font": SANS, "more": """
.menubar { border-color: #000000; }
box.menu, popover.menu > contents, .panel, .card { border-width: 1px; border-color: #ffffff #000000 #000000 #ffffff; }
.menu .head { border-bottom: 1px solid #ffffff; }
.menu button, popover.menu button { border: 1px solid; border-color: #ffffff #555555 #555555 #ffffff; }
.menu .choice button { border: none; }
.menu button:focus, popover.menu button:focus, .menubar button:hover, .menubar button:checked { background: #ffffff; }
.menu button:focus label, popover.menu button:focus label, popover.menu .layouts button:focus, .menubar button:hover,
.menubar button:checked { color: #000000; }
.front .tile { border-color: #ffffff #000000 #000000 #ffffff; }
.front .line { background: #000000; }
.dot { background: #ffffff; border: 1px solid #000000; border-radius: 0; min-width: 5px; min-height: 5px; }
"""},
    "mac": {"name": "macOS", "face": "#f2f2f4", "light": "#ffffff", "dark": "#c4c4ca", "title": "#1a6fe0",
            "on_title": "#ffffff", "over": "#e4e4e8", "panel": "#e9e9ed", "mark": "#8e8e96", "back": "#4f7fb8",
            "dim": "#1c3458", "font": '"Inter", "Cantarell", "Helvetica", "Nimbus Sans", sans-serif',
            "bars": ("#e6e6ea", "#f6f6f8", "#c4c4ca", "#26262a", "#9a9aa2", "#ffffff"),
            "buttons": (("#e8604f", "#e9b23a", "#4db35a"), ("#f59a8d", "#f6d27c", "#8ad394")), "more": """
window.desk { background: linear-gradient(165deg, #86b6e4, #4f7fb8 45%, #6a5fa8); }
.menubar { background: rgba(246, 246, 249, 0.86); border-color: rgba(0, 0, 0, 0.12); }
.menubar button { border-radius: 5px; margin: 2px 0; }
.bar { background: #e6e6ea; color: #26262a; border-color: #ffffff #c4c4ca #c4c4ca #ffffff; }
box.menu, popover.menu > contents { background: #f6f6f8; border: 1px solid #c4c4ca; border-radius: 9px; padding: 5px; }
.menu .head { background: none; color: #77777f; font-size: 11px; }
.menu button, popover.menu button { border-radius: 5px; }
.front { background: rgba(246, 246, 249, 0.5); border: 1px solid rgba(255, 255, 255, 0.6); border-radius: 18px;
  padding: 4px 8px; margin-bottom: 6px; }
.front .tile, .front button.tile:hover, .front button.tile:active { background: none; border-color: transparent; }
.front button.tile:hover image { -gtk-icon-transform: scale(1.12); }
.front .line { background: rgba(0, 0, 0, 0.25); min-width: 1px; min-height: 1px; }
.dot { min-width: 4px; min-height: 4px; background: #26262a; }
.panel { border: none; }
.panel .head { background: none; }
.panel .head label { color: #26262a; }
.card { border: 1px solid #d4d4da; border-radius: 12px; background: #fbfbfd; }
.card button, .panel button { border: 1px solid #c4c4ca; border-radius: 6px; background: #ffffff; }
entry { border-radius: 8px; border: 1px solid #c4c4ca; }
.circle { background: rgba(246, 246, 249, 0.8); border-color: #ffffff; }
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
    return (f"{css}\n* {{ font-family: {t['font']}; }}\n.menu button:focus label, popover.menu button:focus label,"
            f" .menubar button:hover, .menubar button:checked, .panel .head > label {{ color: {t['on_title']}; }}\n"
            f"{t['more']}")


def numbers(colours):
    return tuple(int(colour[1:], 16) for colour in colours)


def for_core(name):
    """The title bars that Soul draws: the active one, the others, the line below, the words on the active one and on
    the others, the light edge."""
    t = THEMES[name]
    if "face" not in t:
        return 0xCCCCD4, 0x9E9EA8, 0x666673, 0x212126, 0x212126, 0xCCCCD4
    return numbers(t.get("bars") or (t["title"], t["face"], t["dark"], t["on_title"], "#000000", t["light"]))


def for_buttons(name):
    """The buttons in a title bar: the three, each of them under the pointer, their edge, their sign."""
    t = THEMES[name]
    if "face" not in t:
        return (0xA6A6B0,) * 3, (0xDCDCE2,) * 3, 0x5C5C66, 0x1F1F24
    faces, overs = t.get("buttons") or ((t["face"],) * 3, (t["over"],) * 3)
    return numbers(faces), numbers(overs), *numbers((t["dark"], "#000000"))


def for_menu(name):
    """The menu over the green button: its face, light and dark edge, its pictures (and behind the chosen one), and the
    chosen one itself."""
    t = THEMES[name]
    if "face" not in t:
        return 0xB4B4BC, 0xDCDCE2, 0x5C5C66, 0x1F1F24, 0xFFFFFF
    return numbers(t[key] for key in ("face", "light", "dark", "title", "on_title"))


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

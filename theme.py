"""How Soul's own parts look. Their style is written once, in Soul's colours; a theme says which colours stand for them.
The compositor writes the chosen theme to the file "dock", and a part changes while it runs."""
import json
import os
import re

SANS = '"Tahoma", "Helvetica", "Nimbus Sans", "Liberation Sans", sans-serif'
# What the two themes with round corners share.
ROUND = """
box.menu, popover.menu > contents { border: 1px solid #c4c4ca; border-radius: 9px; padding: 5px; }
.menu .head { background: none; color: #77777f; font-size: 11px; }
.menu button, popover.menu button { border-radius: 5px; }
.menubar button { border-radius: 5px; margin: 2px 0; }
.front { border-radius: 18px; padding: 4px 8px; margin-bottom: 6px; }
.front .tile, .front button.tile:hover, .front button.tile:active { background: none; border-color: transparent; }
.front button.tile:hover image { -gtk-icon-transform: scale(1.12); }
.front .line { min-width: 1px; min-height: 1px; }
.dot { min-width: 4px; min-height: 4px; }
.panel { border: none; }
.panel .head { background: none; }
.panel .head label { color: #26262a; }
.card { border: 1px solid #d4d4da; border-radius: 12px; background: #ffffff; }
.card button, .panel button { border: 1px solid #c4c4ca; border-radius: 6px; background: #ffffff; }
entry { border-radius: 8px; border: 1px solid #c4c4ca; }
"""
# face: menus, tiles and bars; light and dark: their edges; title: headings, the active window, the row under the
# pointer; on_title: the words there; over: a tile under the pointer; panel: behind the messages; mark: what is chosen
# now; back: the backdrop, best one colour, which is cheap over a slow line; dim: the backdrop of the lock; more: CSS
# of its own. When these do not fit a title bar: bars, see for_core(); buttons: the three, also under the pointer.
# They stand in the order of the circle's list; line: a new group begins with this one.
THEMES = {
    "soul": {"name": "Soul"},
    "mac": {"name": "macOS", "face": "#f2f2f4", "light": "#ffffff", "dark": "#c4c4ca", "title": "#1a6fe0",
            "on_title": "#ffffff", "over": "#e4e4e8", "panel": "#e9e9ed", "mark": "#8e8e96", "back": "#4f7fb8",
            "dim": "#1c3458", "font": '"Inter", "Cantarell", "Helvetica", "Nimbus Sans", sans-serif',
            "bars": ("#e6e6ea", "#f6f6f8", "#c4c4ca", "#26262a", "#9a9aa2", "#ffffff"),
            "buttons": (("#e8604f", "#e9b23a", "#4db35a"), ("#f59a8d", "#f6d27c", "#8ad394")), "more": ROUND + """
window.desk { background: linear-gradient(165deg, #86b6e4, #4f7fb8 45%, #6a5fa8); }
.menubar { background: rgba(246, 246, 249, 0.86); border-color: rgba(0, 0, 0, 0.12); }
box.menu, popover.menu > contents { background: #f6f6f8; }
.bar { background: #e6e6ea; color: #26262a; border-color: #ffffff #c4c4ca #c4c4ca #ffffff; }
.front { background: rgba(246, 246, 249, 0.5); border: 1px solid rgba(255, 255, 255, 0.6); }
.front .line { background: rgba(0, 0, 0, 0.25); }
.dot { background: #26262a; }
.circle { background: rgba(246, 246, 249, 0.8); border-color: #ffffff; }
"""},
    "gnome": {"name": "GNOME", "face": "#fafafa", "light": "#fafafa", "dark": "#c8c8cc", "title": "#e2e2e5",
              "on_title": "#2e2e32", "over": "#ededf0", "panel": "#f2f2f4", "mark": "#3584e4", "back": "#3b6d9c",
              "dim": "#1c2733", "font": '"Adwaita Sans", "Cantarell", "Helvetica", "Nimbus Sans", sans-serif',
              "bars": ("#ebebeb", "#fafafa", "#d0d0d4", "#2e2e32", "#86868c", "#ebebeb"),
              "buttons": (("#d6d6da",) * 3, ("#f8f8fa",) * 3), "more": ROUND + """
.menubar { background: #000000; border-color: #000000; }
.menubar button { color: #ffffff; }
.menubar button:hover, .menubar button:checked { background: #3a3a3e; color: #ffffff; }
box.menu, popover.menu > contents { background: #ffffff; border-radius: 12px; }
.menu separator, popover.menu separator { background: #c8c8cc; }
.bar { background: #ebebeb; color: #2e2e32; border-color: #ebebeb; }
.front { background: #2a2a2e; border: 1px solid #2a2a2e; }
.front .line { background: #6a6a70; }
.dot { background: #ffffff; }
.circle { background: #2a2a2e; border-color: #6a6a70; }
"""},
    "dos": {"name": "DOS", "face": "#aaaaaa", "light": "#ffffff", "dark": "#555555", "title": "#00aaaa",
            "on_title": "#000000", "over": "#55ffff", "panel": "#0000aa", "mark": "#00aa00", "back": "#0000aa",
            "dim": "#000000", "font": '"Px437 IBM VGA8", "DejaVu Sans Mono", "Liberation Mono", monospace',
            "line": True, "more": ".panel .none { color: #ffff55; } .front .line { background: #ffff55; }"},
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
    "motif": {"name": "Motif", "face": "#c4c4c4", "light": "#ffffff", "dark": "#6b6b6b", "title": "#5f9ea0",
              "on_title": "#000000", "over": "#d6d6d6", "panel": "#c4c4c4", "mark": "#6b6b6b", "back": "#2f4f4f",
              "dim": "#182828", "font": SANS, "line": True, "more": """
box.menu, popover.menu > contents, .panel, .card, .bar { border: 3px solid;
  border-color: #ffffff #6b6b6b #6b6b6b #ffffff; }
.menu button, popover.menu button { border: 2px solid #c4c4c4; padding: 4px 10px; }
.menubar button { border: 2px solid transparent; padding: 0 8px; }
.menu button:focus, popover.menu button:focus, .menubar button:hover, .menubar button:checked { background: #d6d6d6;
  border-color: #ffffff #6b6b6b #6b6b6b #ffffff; }
.menubar button:hover, .menubar button:checked { color: #000000; }
.menu .choice button, popover.menu .layouts button { padding: 4px 5px; }
.menubar { border-bottom: 2px solid #6b6b6b; }
.panel .head button, .panel .head button label { color: #000000; }
.dot { border-radius: 0; background: #5f9ea0; border: 1px solid #6b6b6b; }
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
             "on_title": "#ffffff", "over": "#d0d0d0", "panel": "#aaaaaa", "mark": "#555555", "back": "#555555",
             "dim": "#000000", "font": SANS, "line": True, "more": """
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
    "wmaker": {"name": "Window Maker", "face": "#aaaaaa", "light": "#ffffff", "dark": "#555555", "title": "#000000",
               "on_title": "#ffffff", "over": "#c4c4cc", "panel": "#aaaaaa", "mark": "#515561", "back": "#505075",
               "dim": "#000000", "font": SANS, "more": """
.tile, .menubar { background: linear-gradient(135deg, #a6a6b6, #515561); }
button.tile:hover { background: linear-gradient(135deg, #c4c4d2, #6d7280); }
.menubar button:hover, .menubar button:checked, .menu button:focus, popover.menu button:focus { background: #ffffff; }
.menubar button:hover, .menubar button:checked, .menu button:focus label, popover.menu button:focus label,
popover.menu .layouts button:focus { color: #000000; }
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

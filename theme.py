"""How Soul's own parts look. Their style is written once, in Soul's colours; a theme says which colours stand for them.
The compositor writes the chosen theme to the file "dock", and a part changes while it runs."""
import json
import os
import re

SANS = '"Tahoma", "Helvetica", "Nimbus Sans", "Liberation Sans", sans-serif'
# What the two themes with round corners share.
ROUND = """
box.menu, popover.menu > contents { border: 1px solid #c4c4ca; border-radius: 9px; padding: 5px; }
.menu .head { background: none; color: #77777f; font-size: 8.25pt; }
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
    "win98": {"name": "Windows 98", "face": "#c0c0c0", "light": "#ffffff", "dark": "#808080", "title": "#000080",
              "on_title": "#ffffff", "over": "#cccccc", "panel": "#c0c0c0", "mark": "#808080", "back": "#3a6ea5",
              "dim": "#1d3753", "font": SANS, "more": """
.bar, .menu .head, .panel .head { background: linear-gradient(90deg, #000080, #1084d0); }
.front .tile { background: none; border-color: transparent; }
.front button.tile:hover { border-color: #ffffff #808080 #808080 #ffffff; }
"""},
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
    "vista": {"name": "Windows Vista", "face": "#f0f0f0", "light": "#ffffff", "dark": "#7a8a8c", "title": "#2b5f66",
              "on_title": "#ffffff", "over": "#d5ecf0", "panel": "#e6eeee", "mark": "#3c9aa8", "back": "#1f6f6a",
              "dim": "#0a2a2c", "font": '"Segoe UI", "Open Sans", "Noto Sans", "DejaVu Sans", sans-serif',
              "bars": ("#9fb9bd", "#d3dddf", "#4a5c5f", "#000000", "#5a6668", "#dde8ea"),
              "buttons": (("#c4452f", "#b9cccf", "#b9cccf"), ("#ee7a5c", "#e2f4f7", "#e2f4f7")), "more": """
window.desk { background: linear-gradient(160deg, #0c3a44, #1f6f6a 40%, #7fb55a 62%, #14504e 82%, #08262e); }
.menubar, .front { background: linear-gradient(180deg, #5a6669, #1d2628 48%, #050809 52%, #1a2426); }
.menubar { border-color: #000000; }
.menubar button { color: #ffffff; border-radius: 3px; }
.menubar button:hover, .menubar button:checked { background: linear-gradient(180deg, #7f9094, #3c5054);
  color: #ffffff; }
.bar, .menu .head, .panel .head { background: linear-gradient(180deg, #6f8a8e, #2f4f54 48%, #1d3a3f 52%, #35595f); }
box.menu, popover.menu > contents { background: #f5f6f6; border: 1px solid #979797; }
.menu button, popover.menu button { border: 1px solid transparent; border-radius: 3px; }
.menu button:focus, popover.menu button:focus { background: linear-gradient(180deg, #eef8fa, #cde8ee);
  border-color: #a5d2dc; }
.menu button:focus label, popover.menu button:focus label, popover.menu .layouts button:focus { color: #000000; }
.front { border: 1px solid #000000; border-radius: 6px; padding: 3px 6px; }
.front .line { background: #6a7a7e; }
.front .tile { background: none; border: 1px solid transparent; border-radius: 4px; }
.front button.tile:hover { background: linear-gradient(180deg, rgba(255, 255, 255, 0.4), rgba(255, 255, 255, 0.1));
  border-color: rgba(255, 255, 255, 0.45); }
.front .dot { background: #bdf0f6; }
.circle { background: #1d2628; border-color: #9fb9bd; }
"""},
    "win7": {"name": "Windows 7", "face": "#f0f0f0", "light": "#ffffff", "dark": "#8ba0b8", "title": "#3273b8",
             "on_title": "#ffffff", "over": "#dcebfa", "panel": "#e4edf7", "mark": "#3399ff", "back": "#2a78b8",
             "dim": "#0c3a66", "font": '"Segoe UI", "Open Sans", "Noto Sans", "DejaVu Sans", sans-serif',
             "bars": ("#b9d1ea", "#dbe5f0", "#6f8cab", "#000000", "#5a6672", "#e6f0fa"),
             "buttons": (("#d2624b", "#c5d9ee", "#c5d9ee"), ("#f08a6c", "#e9f4ff", "#e9f4ff")), "more": """
window.desk { background: radial-gradient(circle at 50% 45%, #8fd0f0, #3a90cc 38%, #1d5f9e 72%, #0f3f74); }
.menubar { background: linear-gradient(180deg, #e3eef9, #bcd3eb 48%, #a5c3e2 52%, #bfd8f0); border-color: #6f8cab; }
.bar, .menu .head, .panel .head { background: linear-gradient(180deg, #e3eef9, #bcd3eb 48%, #a5c3e2 52%, #bfd8f0);
  color: #000000; }
.menu .head label, .panel .head > label { color: #000000; }
box.menu, popover.menu > contents { background: #f5f6f7; border: 1px solid #979797; }
.menu button, popover.menu button { border: 1px solid transparent; border-radius: 3px; }
.menu button:focus, popover.menu button:focus, .menubar button:hover, .menubar button:checked {
  background: linear-gradient(180deg, #eaf4fe, #cde4fb); }
.menu button:focus, popover.menu button:focus { border-color: #aecff7; }
.menu button:focus label, popover.menu button:focus label, popover.menu .layouts button:focus, .menubar button:hover,
.menubar button:checked { color: #000000; }
.menubar button { border-radius: 3px; }
.front { background: linear-gradient(180deg, #7fa6cf, #40699a 46%, #27507f 54%, #3b6797); border: 1px solid #16324f;
  border-radius: 6px; padding: 3px 6px; }
.front .line { background: #16324f; }
.front .tile { background: none; border: 1px solid transparent; border-radius: 4px; }
.front button.tile:hover { background: linear-gradient(180deg, rgba(255, 255, 255, 0.55), rgba(255, 255, 255, 0.2));
  border-color: rgba(255, 255, 255, 0.6); }
.front .dot { background: #d8f0ff; }
.circle { background: #40699a; border-color: #b9d1ea; }
"""},
    "win8": {"name": "Windows 8", "face": "#ffffff", "light": "#ffffff", "dark": "#b0b0b0", "title": "#2d89ef",
             "on_title": "#ffffff", "over": "#dfeefc", "panel": "#f4f4f4", "mark": "#2d89ef", "back": "#1f0068",
             "dim": "#12003d", "font": '"Segoe UI", "Open Sans", "Noto Sans", "DejaVu Sans", sans-serif',
             "bars": ("#6fb4f2", "#ebebeb", "#4a98e0", "#000000", "#8a8a8a", "#6fb4f2"),
             "buttons": (("#c75050", "#6fb4f2", "#6fb4f2"), ("#e04343", "#a5d2fa", "#a5d2fa")), "more": """
.menubar { background: #180052; border-color: #180052; }
.menubar button { color: #ffffff; }
.menubar button:hover, .menubar button:checked { background: #2d89ef; color: #ffffff; }
box.menu, popover.menu > contents { border: 1px solid #b0b0b0; padding: 2px 0; }
.bar, .menu .head, .panel .head { background: #2d89ef; color: #ffffff; }
.front { background: none; border: none; padding: 0; }
.front .line { background: #ffffff; }
.front .tile { border: 2px solid #1f0068; background: #2d89ef; }
.front .tile:nth-child(4n+2) { background: #00a300; }
.front .tile:nth-child(4n+3) { background: #da532c; }
.front .tile:nth-child(4n+4) { background: #7e3878; }
.front button.tile:hover { border-color: #ffffff; }
.dot { background: #ffffff; border-radius: 0; }
.card { border: 1px solid #b0b0b0; background: #ffffff; }
.circle { background: #2d89ef; border-color: #ffffff; }
"""},
    "win10": {"name": "Windows 10", "face": "#f2f2f2", "light": "#f2f2f2", "dark": "#cccccc", "title": "#0078d7",
              "on_title": "#ffffff", "over": "#e5e5e5", "panel": "#f2f2f2", "mark": "#0078d7", "back": "#0a4a8c",
              "dim": "#06264a", "font": '"Segoe UI", "Open Sans", "Noto Sans", "DejaVu Sans", sans-serif',
              "bars": ("#ffffff", "#ffffff", "#b4b4b4", "#000000", "#999999", "#ffffff"),
              "buttons": (("#ffffff",) * 3, ("#f1707a", "#e5e5e5", "#e5e5e5")), "more": """
window.desk { background: radial-gradient(circle at 68% 48%, #7fd0ff, #1a78c8 22%, #0a4a8c 52%, #041c3c); }
.menubar { background: #101010; border-color: #101010; }
.menubar button { color: #ffffff; }
.menubar button:hover, .menubar button:checked { background: #3a3a3a; color: #ffffff; }
box.menu, popover.menu > contents { border: 1px solid #a0a0a0; padding: 3px 0; }
.bar, .menu .head, .panel .head { background: #0078d7; color: #ffffff; }
.front { background: #101010; border: none; padding: 0 4px; }
.front .line { background: #4a4a4a; }
.front .tile { background: none; border-color: transparent; }
.front button.tile:hover { background: #3a3a3a; }
.dot { background: #76b9ed; border-radius: 0; min-width: 22px; min-height: 2px; }
.card { border: 1px solid #cccccc; background: #ffffff; }
.circle { background: #101010; border-color: #0078d7; }
"""},
    "win11": {"name": "Windows 11", "face": "#f9f9f9", "light": "#ffffff", "dark": "#d0d0d4", "title": "#0067c0",
              "on_title": "#ffffff", "over": "#eaeaec", "panel": "#f3f3f3", "mark": "#0067c0", "back": "#8fb8e0",
              "dim": "#1b3a5e", "font": '"Segoe UI", "Inter", "Open Sans", "Noto Sans", sans-serif',
              "bars": ("#f3f3f3", "#fafafa", "#d0d0d4", "#1a1a1a", "#8a8a8e", "#ffffff"),
              "buttons": (("#f3f3f3",) * 3, ("#e0665c", "#dcdcde", "#dcdcde")), "more": ROUND + """
window.desk { background: radial-gradient(circle at 50% 78%, #1f6fe0, #4f9bf0 24%, #a9cdf0 52%, #d3e3f2); }
.menubar { background: rgba(243, 243, 243, 0.92); border-color: #d8d8dc; }
.menubar button:hover, .menubar button:checked { background: #dfdfe2; color: #1a1a1a; }
box.menu, popover.menu > contents { background: #f9f9f9; border-radius: 8px; padding: 4px; }
.menu button, popover.menu button { border-radius: 4px; }
.menu button:focus, popover.menu button:focus { background: #e6e6e9; }
.menu button:focus label, popover.menu button:focus label, popover.menu .layouts button:focus { color: #1a1a1a; }
.bar { background: #f3f3f3; color: #1a1a1a; border-color: #ffffff #d0d0d4 #d0d0d4 #ffffff; }
.front { background: rgba(243, 243, 243, 0.92); border: 1px solid #d8d8dc; border-radius: 8px; }
.front .line { background: #c8c8cc; }
.front .tile, .front button.tile:hover { border-radius: 5px; }
.front button.tile:hover { background: rgba(255, 255, 255, 0.85); }
.front button.tile:hover image { -gtk-icon-transform: none; }
.dot { background: #0067c0; min-width: 14px; min-height: 3px; border-radius: 2px; }
.circle { background: rgba(243, 243, 243, 0.92); border-color: #0067c0; }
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


# The dark side of every theme comes from one rule: light surfaces become dark, dark words become light, and strong
# colours stay, as do themes' surfaces that are dark already.
def tone(red, green, blue):
    """How light it is, and how strong a colour, both 0 to 1."""
    return (max(red, green, blue) + min(red, green, blue)) / 510, (max(red, green, blue) - min(red, green, blue)) / 255


def to(light, *colour):
    """This colour, as light as that, with half of its tint."""
    was, _ = tone(*colour)
    return tuple(max(0, min(255, round(255 * light + (part - 255 * was) * 0.5))) for part in colour)


def surface(*colour):
    light, strong = tone(*colour)
    return to(0.11 + (1 - light) * 0.55, *colour) if light > 0.5 and strong < 0.35 else colour


def words(*colour):
    light, strong = tone(*colour)
    return to(0.93 - light * 0.3, *colour) if light < 0.5 and (strong < 0.35 or light < 0.3) else colour


def backdrop(*colour):
    return to(tone(*colour)[0] * 0.55, *colour)


def night(css):
    """The dark side of a style."""
    def rule(found):
        mark = re.search(r"\.(dot|line)\b|separator", found[1])        # seen against a surface, as words are

        def declaration(line):
            turn = (backdrop if "window.desk" in found[1] else
                    words if mark or line[1] == "color" else surface)

            def colour(c):
                if c[1]:
                    return "#%02x%02x%02x" % turn(*bytes.fromhex(c[1]))
                return "rgba(%d, %d, %d," % turn(*map(int, c.group(2, 3, 4)))

            return f"{line[1]}: {re.sub(r'#([0-9a-f]{6})|rgba[(]([0-9]+), ([0-9]+), ([0-9]+),', colour, line[2])}"

        return f"{found[1]}{{{re.sub(r'([a-z-]+): ([^;{}]+)', declaration, found[2])}}}"

    return re.sub(r"([^{}]+)\{([^{}]*)\}", rule, css)


def dress(css, name, dark=False):
    css = day(css, name)
    return night(css) if dark else css


def day(css, name):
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


def at_night(turn, number):
    red, green, blue = turn(number >> 16, number >> 8 & 255, number & 255)
    return red << 16 | green << 8 | blue


def for_core(name, dark=False):
    """The title bars that Soul draws: the active one, the others, the line below, the words on the active one and on
    the others, the light edge."""
    t, found = THEMES[name], (0xCCCCD4, 0x9E9EA8, 0x666673, 0x212126, 0x212126, 0xCCCCD4)
    if "face" in t:
        found = numbers(t.get("bars") or (t["title"], t["face"], t["dark"], t["on_title"], "#000000", t["light"]))
    return tuple(map(at_night, (surface, surface, surface, words, words, surface), found)) if dark else found


def for_buttons(name, dark=False):
    """The buttons in a title bar: the three, each of them under the pointer, their edge, their sign."""
    t, faces, overs, edge, sign = THEMES[name], (0xA6A6B0,) * 3, (0xDCDCE2,) * 3, 0x5C5C66, 0x1F1F24
    if "face" in t:
        faces, overs = map(numbers, t.get("buttons") or ((t["face"],) * 3, (t["over"],) * 3))
        edge, sign = numbers((t["dark"], "#000000"))
    if dark:
        before, faces, overs = faces, *(tuple(at_night(surface, one) for one in three) for three in (faces, overs))
        edge, sign = 0x8E8E96, at_night(words, sign) if faces[1] != before[1] else sign
    return faces, overs, edge, sign


def for_menu(name, dark=False):
    """The menu over the green button: its face, light and dark edge, its pictures (and behind the chosen one), and the
    chosen one itself."""
    t, found = THEMES[name], (0xB4B4BC, 0xDCDCE2, 0x5C5C66, 0x1F1F24, 0xFFFFFF)
    if "face" in t:
        found = numbers(t[key] for key in ("face", "light", "dark", "title", "on_title"))
    return tuple(map(at_night, (surface, surface, surface, words, surface), found)) if dark else found


def wear(css):
    """Put this style on the program's windows, in the chosen theme, and follow the choice."""
    from gi.repository import Gdk, Gio, Gtk     # here: the compositor reads the themes too, and has no GTK
    provider = Gtk.CssProvider()
    state = Gio.File.new_for_path(f"{os.environ['SOUL_STATE']}/dock")

    def follow(*_):
        wish = json.loads(state.load_contents()[1]) if state.query_exists() else {}
        now = wish.get("theme", "soul"), wish.get("light") == "dark"
        if now != wear.now:
            wear.now = now
            provider.load_from_string(dress(css, *now))
            Gtk.Settings.get_default().props.gtk_application_prefer_dark_theme = now[1]     # fields, sliders
        if scale := wish.get("scale"):      # GTK finds it itself only where the system's list of settings is installed
            settings, dots = Gtk.Settings.get_default(), round(96 * 1024 * scale)
            if settings.props.gtk_xft_dpi != dots:
                settings.props.gtk_xft_dpi = dots

    wear.now = None
    follow()
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_USER)
    wear.watch = state.monitor_file(Gio.FileMonitorFlags.WATCH_MOVES)
    wear.watch.connect("changed", follow)

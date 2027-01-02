"""How windows behave: Soul's own rules. Yours go in ~/.config/soul/rules.py (Preferences in Soul's menu)."""
import shutil

SUPER, ALT, CTRL, SHIFT, LEFT, RIGHT = 64, 8, 4, 1, 0x110, 0x111
TERMINALS = "gnome-terminal", "ptyxis", "kgx", "ghostty", "konsole", "foot", "kitty", "alacritty"
TERMINAL = next(filter(shutil.which, TERMINALS), "xterm")      # the first one you have; or name yours

KEYS = {
    (SUPER, "Return"): lambda soul: soul.launch(TERMINAL),
    (SUPER, "q"): lambda soul: soul.focused and soul.close(soul.focused),
    (SUPER, "Tab"): lambda soul: soul.stack and soul.focus(soul.stack[0]),
    (SUPER, "h"): lambda soul: soul.focused and soul.minimize(soul.focused),
    (SUPER, "f"): lambda soul: soul.focused and soul.fullscreen(soul.focused),
    (SUPER, "m"): lambda soul: soul.focused and soul.maximize(soul.focused),
    (SUPER, "n"): lambda soul: soul.messages(),
    (SUPER, "l"): lambda soul: soul.lock(),
    (SUPER, "i"): lambda soul: soul.inspect(),         # numbers about Soul itself, and what is under the pointer
    (SUPER, "r"): lambda soul: soul.reload(),          # Soul's own code, as it is saved now; the windows stay
    (SUPER, "Left"): lambda soul: soul.arrow("left"),
    (SUPER, "Right"): lambda soul: soul.arrow("right"),
    (SUPER, "Up"): lambda soul: soul.arrow("up"),
    (SUPER, "Down"): lambda soul: soul.arrow("down"),
    (CTRL | SUPER, "Left"): lambda soul: soul.beside(-1),       # the desktop beside, on the monitor with the pointer
    (CTRL | SUPER, "Right"): lambda soul: soul.beside(1),
    (CTRL | SHIFT | SUPER, "Left"): lambda soul: soul.beside(-1, along=True),       # and the active window goes along
    (CTRL | SHIFT | SUPER, "Right"): lambda soul: soul.beside(1, along=True),
    (0, "Super_L"): lambda soul: soul.overview(),       # the Super (Windows) key alone, when it is let go
    (SUPER, "space"): lambda soul: soul.language(),     # letters, Chinese, Japanese, Korean, with IBus
    (0, "XF86AudioRaiseVolume"): lambda soul: soul.volume(5),
    (0, "XF86AudioLowerVolume"): lambda soul: soul.volume(-5),
    (0, "XF86AudioMute"): lambda soul: soul.volume(0),  # silent, and back
    (CTRL | ALT, "0"): lambda soul: soul.circle(),      # Soul's own controls, also while the circle is hidden
}

GAP = 8             # around windows in a half or a quarter of the screen; 0: none
ARROWS = {          # Super + an arrow: what the active window is, and what it becomes by left, right, up, down
    "normal": ("left", "right", "maximized", "minimized"),
    "maximized": ("left", "right", "maximized", "normal"),      # normal: its old place and size
    "left": ("left", "normal", "top left", "bottom left"),
    "right": ("normal", "right", "top right", "bottom right"),
    "top left": ("top left", "top right", "maximized", "left"),
    "top right": ("top left", "top right", "maximized", "right"),
    "bottom left": ("bottom left", "bottom right", "left", "minimized"),
    "bottom right": ("bottom left", "bottom right", "right", "minimized"),
    "top": ("top left", "top right", "maximized", "normal"),
    "bottom": ("bottom left", "bottom right", "maximized", "minimized"),
}

IBUS = True         # Chinese, Japanese, Korean, where IBus has them; False: Soul never starts it (from the next login)

# Your own lines in Soul's menu at the top left: ("Words", what to do).
MENU = []

# What Preferences writes the first time.
MINE = '''"""Your Soul. Save this file: Soul loads it again at once, and your windows stay."""
from soul_rules import *  # all of Soul's own rules; below, only what you want different

# TERMINAL = "ghostty"
# KEYS[SUPER, "t"] = lambda soul: soul.launch(TERMINAL)
# KEYS[SUPER, "b"] = lambda soul: soul.launch("google-chrome")
# IBUS = False
# MENU.append(("Update the system", lambda soul: soul.launch(TERMINAL + " -- sudo apt upgrade")))
'''


def place(soul, win):
    """A new window: centred, each next one a step down and right, kept on the screen."""
    x, y, w, h = soul.usable
    step = 28 * ((len(soul.stack) - 1) % 8)
    win.x = max(x, min(x + (w - win.w) // 2 + step, x + w - win.w))
    win.y = max(y, min(y + (h - win.h) // 2 + step, y + h - win.h))
    soul.move(win, win.x, win.y)
    soul.focus(win)
    if win.w > w or win.h > h:      # too big for the screen: it fills it, and has a place to come back to
        soul.maximize(win)


def button(soul, win, code, mods):
    """True: the click is ours and the app never sees it."""
    if not win:
        return False
    soul.focus(win)
    if mods & SUPER and code == LEFT:
        soul.drag(win)
        return True
    if mods & SUPER and code == RIGHT:
        soul.drag(win, edges=2 | 8)     # bottom right corner
        return True
    return False

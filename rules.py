"""How windows behave: Soul's own rules. Yours go in ~/.config/soul/rules.py (Preferences in Soul's menu)."""
import shutil

SUPER, ALT, CTRL, LEFT, RIGHT = 64, 8, 4, 0x110, 0x111
TERMINALS = "gnome-terminal", "ptyxis", "kgx", "ghostty", "konsole", "foot", "kitty", "alacritty"
TERMINAL = next(filter(shutil.which, TERMINALS), "xterm")      # the first one you have; or name yours

CARRIERS = ("freerdp-shadow-cli",)      # they bring a screen without a monitor to you, and light no red dot there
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
    (0, "Super_L"): lambda soul: soul.overview(),       # the Super (Windows) key alone, when it is let go
    (CTRL | ALT, "0"): lambda soul: soul.circle(),      # Soul's own controls, also while the circle is hidden
}

# Your own lines in Soul's menu at the top left: ("Words", what to do).
MENU = []

# What Preferences writes the first time.
MINE = '''"""Your Soul. Save this file: Soul loads it again at once, and your windows stay."""
from soul_rules import *  # all of Soul's own rules; below, only what you want different

# TERMINAL = "ghostty"
# KEYS[SUPER, "t"] = lambda soul: soul.launch(TERMINAL)
# KEYS[SUPER, "b"] = lambda soul: soul.launch("google-chrome")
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

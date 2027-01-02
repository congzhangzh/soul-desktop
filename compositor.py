"""Soul's compositor: asyncio is the only main loop, core.c talks to wlroots."""
import asyncio
import ctypes
import importlib.util
import json
import os
import secrets
import shlex
import shutil
import signal
import socket
import stat
import struct
import sys
import time
import traceback
from dataclasses import dataclass

import desktops
import drawing
import languages
import monitors
import recording
import theme
from bridge import bridge

HOME = os.environ["SOUL_HOME"]
LOGIN = os.environ.get("SOUL_LOGIN", "")        # set for the login screen: the lock alone, no desktop behind it
DOCK = os.path.expanduser("~/.config/soul/dock.json")       # {"size": "small", "side": "left"}, from the menus
MINE = os.path.expanduser("~/.config/soul/rules.py")        # your own rules win; they start from Soul's, as soul_rules


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def load_rules():
    own = load("soul_rules", f"{HOME}/rules.py")
    return load("rules", MINE) if os.path.exists(MINE) else own


rules = load_rules()
STATE = os.environ["SOUL_STATE"]
CROSS = 26          # the close button on each picture of the overview
EDGE, CORNER = 8, 100       # so near to a monitor's edge a dragged window gets a place there; and so near to its corner
TILES = "left", "right", "top left", "top right", "bottom left", "bottom right", "top", "bottom"
MANY = {"left & right": TILES[:2], "quarters": TILES[2:6]}      # layouts for the last used windows
EVENT = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_char_p, *[ctypes.c_int] * 5, ctypes.c_char_p)
# PyDLL: calls are short, so keep the GIL. Code that is loaded again gets the core that runs, never a second one.
core = getattr(sys.modules["__main__"], "core", None) or ctypes.PyDLL(os.environ["SOUL_CORE"])


@dataclass(eq=False)
class Window:
    id: int
    title: str = ""
    app: str = ""
    x: int = 0
    y: int = 0
    w: int = 0
    h: int = 0
    mode: str = "normal"            # or "maximized", "fullscreen", "tiled"
    tile: str = ""                  # one of TILES; also in full screen, to come back to
    before: tuple = (0, 0, 0, 0)    # its own place, seen from its monitor's corner; a smaller monitor doesn't change it
    size: tuple | None = None       # of that monitor, and whether it was the main one
    since: float = 0.0              # when it became normal again: a program needs a moment to follow
    hidden: bool = False            # minimized
    desk: object = None             # its desktop, see desktops.py
    back: object = None             # while it is not normal: the desktop with its own place
    out: bool = True                # the core shows it now
    opener: object = None           # the full screen desktop it was opened from
    bus: tuple = ()                 # where a GTK program's commands are on the session bus, see on_bus


class Soul:
    warm = False        # night vision is on

    def __init__(self):
        self.windows, self.stack = {}, []       # stack: the focused window is last
        self.usable = self.screen = (0, 0, 1280, 720)
        self.grab = None
        self.look = "soul", False       # the theme, and is it dark
        self.text = 0       # how large words are, 1 as they were made; the system's own setting. 0: nobody chose
        self.menu = None        # the layout menu, while it is open: [its window, x, y, what is under the pointer]
        self.soon = None        # a timer: the menu opens, or closes
        self.over = None        # where the dragged window would go now: (place, the box of the monitor)
        self.host = None        # Soul's own window on another desktop: "normal", "maximized" or "fullscreen"
        self.told, self.listed, self.asked = None, None, 0
        self.desks = desktops.Desks()
        self.idle = True        # no window is active, as on an empty desktop
        self.looking = False    # the overview is open
        self.shown, self.chosen = [], 0         # its windows, and the one with the frame
        self.places, self.strips = {}, []       # their pictures, and those of the desktops: see draw_strip()
        self.start_of_drag, self.hold = None, None      # see drag() and wait_at_edge()
        self.locked = self.grabbed = False
        self.inspector = None                   # the task that keeps it running, while it is on
        self.busy = [0, 0.0, 0.0]               # this second, its longest dispatch, that of the second before
        self.tasks = set()
        self.done = asyncio.Event()
        self.loop = asyncio.get_running_loop()
        # Kept, or C would call freed memory. Looked up at each call, so that reload() can change what it does.
        self.callback = EVENT(lambda *what: self.event(*what))
        self.following = []
        self.engine, self.switched = False, 0       # the input method is there; how often the user switched it
        self.groups = {}        # the input method's processes
        self.hears = 0          # the bar's process: it is told at once
        self.watched = None     # the programs that take pictures of the screen all the time
        self.leaving = set()    # who wants to hear of a log out: see log_out()

    # -- the loop: wlroots hands over one fd, asyncio waits on it --
    def start(self):
        name = os.environ.pop("SOUL_SOCKET", "")
        fd = core.soul_start(self.callback, os.environ["SOUL_NAME"].encode(), name.encode() or None)
        if fd < 0 and os.environ.pop("SOUL_GPU", ""):      # the card chosen with 'soul gpu': rather another than none
            print(f"no display with the chosen graphics card ({os.environ.pop('WLR_DRM_DEVICES', '')}): automatic now",
                  flush=True)
            os.execv(sys.executable, [sys.executable, os.path.abspath(__file__)])
        if fd < 0:
            sys.exit("Soul could not start its display")
        self.loop.add_reader(fd, lambda: self.dispatch())
        self.kick()

    def kick(self):
        """After a change made from Python: let wlroots draw and send it now."""
        self.loop.call_soon(self.dispatch)

    def dispatch(self):
        """All of wlroots' work that waits: input, windows, drawing. Nothing else can happen until it is done."""
        start = time.monotonic()
        core.soul_dispatch()
        end = time.monotonic()
        self.next_second(int(end))
        self.busy[1] = max(self.busy[1], end - start)

    def next_second(self, now):
        if now != self.busy[0]:
            self.busy = [now, 0.0, self.busy[1] if now == self.busy[0] + 1 else 0.0]

    def publish(self, name, text):
        """A small file that the bars and the circle watch."""
        with open(f"{STATE}/{name}.new", "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(f"{STATE}/{name}.new", f"{STATE}/{name}")

    def on_engine(self, wid, there, hangs, *_):
        """The input method came or went; or it takes the keys and does nothing: then it ends, and starts again."""
        if hangs:
            print("IBus hangs: Soul ends it", flush=True)
            return self.end_group("ibus")
        self.engine = bool(there)
        self.language(False)

    def language(self, switch=True):
        """The next one: letters, Chinese, Japanese, Korean. The bar does it, it is connected to the input method."""
        self.switched += switch
        self.publish("language", json.dumps({"there": self.engine, "switched": self.switched}))
        if self.hears:
            os.kill(self.hears, signal.SIGUSR1)
        return self.engine

    def tell(self):
        win = self.focused
        now = {"id": win.id, "app": win.app, "title": win.title, "bus": win.bus} if win else {}
        if now != self.told:
            self.told = now
            self.publish("focus", json.dumps(now, ensure_ascii=False))
        now = [{"id": w.id, "app": w.app, "title": w.title} for w in sorted(self.stack, key=lambda w: w.id)]
        if now != self.listed:
            self.listed = now
            self.publish("windows", json.dumps(now, ensure_ascii=False))

    def circle(self):
        """Open the circle's menu, or close it."""
        self.asked += 1
        self.publish("circle", str(self.asked))

    def messages(self):
        """Open the messages on the right side, or close them."""
        self.asked += 1
        self.publish("messages", str(self.asked))

    def say(self, title, body, passing=False):
        """A message from Soul itself; a passing one is not kept."""
        self.asked += 1
        self.publish("say", json.dumps([self.asked, title, body, passing], ensure_ascii=False))

    # -- new code while it runs --
    def reload(self):
        """Go on with the code that is saved now. The core stays, and with it every window. Code that does not load
        changes nothing. The dock and the other parts follow by themselves, see follow_code in apps.py."""
        kept = {name: sys.modules.pop(name, None)
                for name in ("compositor", "desktops", "drawing", "monitors", "recording", "bridge", "theme")}
        try:
            built = f"{HOME}/core.c"
            if os.stat(built if os.path.exists(built) else os.environ["SOUL_CORE"]).st_mtime > os.stat(
                    f"{STATE}/pid").st_mtime:
                raise RuntimeError("the core changed too: log out and start again")
            saved = code_saved()
            new = load("compositor", f"{HOME}/compositor.py")
            fresh, window = new.Soul(), new.Window(0)
        except Exception as e:
            sys.modules.update({name: module for name, module in kept.items() if module})
            last = e if isinstance(e, SyntaxError) else traceback.extract_tb(e.__traceback__)[-1]
            self.say("Soul keeps its old code", f"{os.path.basename(last.filename)}, line {last.lineno}: "
                     f"{e.msg if isinstance(e, SyntaxError) else e}")
            raise
        for old, start in ((self, fresh), *((w, window) for w in self.windows.values()),
                           *((d, new.desktops.Desk("")) for d in self.desks.all), (self.desks, new.desktops.Desks())):
            old.__class__ = type(start)
            for name, value in vars(start).items():     # what the new code has and the old one had not
                vars(old).setdefault(name, value)
        self.watch()
        self.publish("code", saved)
        self.say("Soul runs its new code", "Your windows stayed open.", passing=True)
        print("code loaded again", flush=True)

    # -- the overview: all windows as small pictures --
    def overview(self):
        """Show it, or go back to the windows."""
        if self.looking:
            if self.grab:
                core.soul_grab(0)
                self.let_go()
            self.looking, self.shown = False, []
            return core.soul_overview(0)
        if not self.locked:
            self.close_menu()
            self.looking = True
            self.draw_overview()

    def draw_overview(self):
        """Each monitor shows the windows of its desktop, and above them all its desktops."""
        chosen = self.shown[self.chosen] if self.shown else self.focused
        now = self.desks.now.values()
        self.shown = sorted((w for w in self.stack if w.desk in now), key=lambda w: w.id)
        self.chosen = self.shown.index(chosen) if chosen in self.shown else max(
            0, min(self.chosen, len(self.shown) - 1))
        core.soul_overview(1)
        self.places, self.crosses, self.strips = {}, {}, []
        for name, box in self.desks.there.items():
            x, y, w, h = self.area(box)
            high = self.draw_strip(name, box, x, y, w, h)
            self.draw_windows([win for win in self.shown if win.desk.on == name], x, y + high, w, h - high)

    def draw_strip(self, name, box, x, y, w, h):
        """A small picture of each desktop, then a +. Their places are kept for the pointer."""
        desks, now = self.desks.of(name), self.desks.now[name]
        gap = 16
        high = max(24, min(h // 8, (w - 4 * gap) // (len(desks) + 1) * box[3] // box[2] - gap))
        wide = high * box[2] // box[3]
        left = (w - len(desks) * (wide + gap) - high) // 2
        boxes = [(left + i * (wide + gap), gap, wide, high) for i in range(len(desks))]
        plus = left + len(desks) * (wide + gap), gap, high, high
        core.soul_overview_picture(x, y, *pixels(drawing.strip(w, high + 2 * gap, boxes, desks.index(now), plus)))
        spots, normal = [], self.desks.of(name, False)
        for desk, (bx, by, _, _) in zip(desks, boxes, strict=True):
            bx, by = bx + x, by + y
            for win in self.stack:
                if win.desk is desk and not win.hidden:
                    wx, wy, ww, wh = self.box(win)
                    tw, th = min(wide, ww * wide // box[2]), min(high, wh * high // box[3])
                    left, up = bx + (wx - box[0]) * wide // box[2], by + (wy - box[1]) * high // box[3]
                    core.soul_thumb(win.id, max(bx, min(left, bx + wide - tw)), max(by, min(up, by + high - th)),
                                    max(tw, 1), max(th, 1), 0, 0)
            if desk.full or len(normal) > 1:
                core.soul_overview_picture(bx - 6, by - 6, *pixels(drawing.cross()))
                spots.append(((bx - 6, by - 6, drawing.CROSS, drawing.CROSS), "close", desk))
            spots.append(((bx, by, wide, high), "desk", desk))
        spots.append(((plus[0] + x, plus[1] + y, high, high), "new", name))
        spots.append(((x, y, w, high + 2 * gap), "strip", name))
        self.strips += spots
        return high + 2 * gap

    def spot(self, x, y):
        """What of the desktops' pictures is here: (its box, "close", "desk", "new" or "strip", which one)."""
        return next((s for s in self.strips if inside(s[0], x, y)), (None, "", None))

    def draw_windows(self, windows, x, y, w, h):
        """As many columns as make the pictures largest; none is larger than its window."""
        x, w = x + 44, w - 88       # the circle at the right covers no close button
        sizes = [self.box(win)[2:] for win in windows]
        gap, best = 36, (0, 1)
        for columns in range(1, len(sizes) + 1):
            rows = -(-len(sizes) // columns)
            wide, high = w // columns - gap, h // rows - gap
            best = max(best, (min(1, *(min(wide / max(ww, 1), high / max(wh, 1)) for ww, wh in sizes)), columns))
        scale, columns = best
        rows = -(-len(sizes) // columns)
        for i, (win, (ww, wh)) in enumerate(zip(windows, sizes, strict=True)):
            row, column = divmod(i, columns)
            in_row = min(columns, len(sizes) - row * columns)
            middle = x + (w - in_row * w // columns) // 2 + (2 * column + 1) * w // (2 * columns)
            tw, th = max(1, int(ww * scale)), max(1, int(wh * scale))
            left, up = middle - tw // 2, y + (2 * row + 1) * h // (2 * rows) - th // 2
            core.soul_thumb(win.id, left, up, tw, th, win is self.shown[self.chosen], CROSS)
            self.places[win.id] = left, up, tw, th
            self.crosses[win.id] = left + tw - CROSS, up, CROSS, CROSS

    def press_in_overview(self, win, x, y, code):
        _, what, which = self.spot(x, y)
        if what == "desk":
            self.overview()
            self.go(which)
        elif what == "close":
            self.close_desk(which)
        elif what == "new":
            self.desks.add(which)
            self.draw_overview()
        elif not win or what:       # beside the pictures
            self.overview()
        elif code != rules.LEFT:
            self.focus(win)
        elif inside(self.crosses[win.id], x, y):
            self.close_shown(win)
        else:                   # a click, or the beginning of a drag: see carry() and on_drop()
            self.grab = win, 0, (x, y), None
            core.soul_grab(win.id)

    def carry(self, x, y):
        """A window's picture on its way to a desktop, small under the pointer."""
        win, _, (px, py), carried = self.grab
        if not carried and max(abs(x - px), abs(y - py)) < 8 or win.mode == "fullscreen":
            return
        _, _, w, h = self.places[win.id]
        scale = min(1, 160 / max(w, h))
        w, h = int(w * scale) or 1, int(h * scale) or 1
        self.grab = win, 0, (px, py), (x, y)
        core.soul_carry(win.id, x - w // 2, y - h // 2, w, h)
        box, what, desk = self.spot(x, y)
        core.soul_outline(*(box if what == "new" or what == "desk" and not desk.full else (0, 0, 0, 0)))

    def put_down(self):
        """The picture was let go: on a desktop, on the +, or on another monitor."""
        win, _, _, at = self.grab
        self.let_go()
        if not at:
            return self.focus(win)          # it was a click
        _, what, which = self.spot(*at)
        desk = (which if what == "desk" else self.desks.add(which) if what == "new" else
                self.desks.normal(self.at(*at)) if not what else None)
        if desk and desk is not win.desk:
            self.bring(win, desk)
        self.draw_overview()

    def close_shown(self, win):
        """Close it from the overview, which stays. An app that is still there may be asking something: show it."""
        def look():
            if win in self.shown:
                self.focus(win)
                self.tell()
                self.kick()

        self.close(win)
        self.loop.call_later(1, look)

    def overview_key(self, sym):
        names = "Left", "Right", "Tab", "Up", "Down", "Return", "Escape", "Delete"
        name = next((n for n in names if core.soul_keysym(n.encode()) == sym), None)
        if name == "Escape" or name == "Return" and not self.shown:
            return self.overview()
        if not name or not self.shown:
            return None
        win = self.shown[self.chosen]
        if name == "Return":
            return self.focus(win)
        if name == "Delete":
            return self.close_shown(win)
        if name in ("Up", "Down"):          # the nearest picture above or below
            x, y, w, h = self.places[win.id]
            way, middle = (-1 if name == "Up" else 1), (x + w / 2, y + h / 2)
            far = []
            for i, other in enumerate(self.shown):
                ox, oy, ow, oh = self.places[other.id]
                down = way * (oy + oh / 2 - middle[1])
                if down > 1:
                    far.append((down, abs(ox + ow / 2 - middle[0]), i))
            self.chosen = min(far)[2] if far else self.chosen
        else:
            self.chosen = (self.chosen + (-1 if name == "Left" else 1)) % len(self.shown)
        return self.draw_overview()

    # -- several desktops: which there are is in desktops.py --
    def seen(self, win):
        return not win.hidden and self.desks.now.get(win.desk.on) is win.desk

    def refresh(self):
        """The core shows the windows of the desktops that are shown, and one of those is active."""
        for win in self.stack:
            if win.out != (on := self.seen(win)):
                win.out = on
                core.soul_show(win.id, on)
        if not self.idle and self.stack and not self.seen(self.stack[-1]):
            self.focus_next()

    def go(self, desk):
        """Show this desktop on its monitor. The overview stays when it is open."""
        self.desks.now[desk.on] = desk
        win = next((w for w in reversed(self.stack) if w.desk is desk and not w.hidden), None)
        self.idle = not win
        if win:
            self.stack.remove(win)
            self.stack.append(win)
        self.refresh()
        if win:
            core.soul_focus(win.id)
        else:
            core.soul_unfocus()
        if self.looking:
            self.draw_overview()

    def beside(self, step, along=False):
        """The desktop to the left (-1) or right (1) on the monitor with the pointer; along: with the active window, on
        its monitor."""
        win = self.focused if along else None
        if along and (not win or win.mode == "fullscreen"):
            return
        at = (ctypes.c_int * 2)()
        core.soul_under(at, ctypes.create_string_buffer(64), 64)
        desk = self.desks.beside(self.desks.now[win.desk.on if win else self.at(*at)], step, not along)
        if desk:
            if win:
                self.bring(win, desk)
                self.stack.remove(win)
                self.stack.append(win)
            self.go(desk)

    def bring(self, win, desk):
        """Put a window on a desktop; what is shown stays."""
        if win.mode == "fullscreen" or desk.full:
            raise ValueError("a window in full screen has its desktop for itself")
        win.desk = win.back = desk
        self.settle(win)
        self.refresh()

    def close_desk(self, desk):
        """Its windows go to the one beside it."""
        if desk.full:
            self.set_mode(desk.full, "normal")
        elif len(self.desks.of(desk.on, False)) < 2:
            raise ValueError("a monitor keeps its last desktop")
        else:
            shown, to = self.desks.now[desk.on] is desk, self.desks.remove(desk)
            for win in self.stack:
                win.desk = to if win.desk is desk else win.desk
                win.back = to if win.back is desk else win.back
            self.go(to) if shown else self.refresh()
        if self.looking:
            self.draw_overview()

    def follow_monitors(self):
        """A monitor came, went or changed: each desktop finds its place, and each window its own on it."""
        there = {name: box for name, _, box in self.monitors()}
        if there:
            main = next((name for name in there if there[name] == self.screen), next(iter(there)))
            self.desks.follow(there, main, {w.desk for w in self.stack})
        if self.desks.there:
            for win in self.stack:
                self.settle(win)
            self.refresh()

    def numbered(self):
        """All desktops as an agent counts them: those of the main monitor first, from left to right."""
        there = self.desks.there
        return [d for name in sorted(there, key=lambda name: there[name] != self.screen) for d in self.desks.of(name)]

    def at(self, x, y):
        """The name of the monitor here, or of the nearest one."""
        box = (ctypes.c_int * 4)(*self.screen)
        core.soul_monitor(x, y, box)
        there = self.desks.there
        return next((name for name in there if there[name] == tuple(box)), next(iter(there)))

    # -- the inspector: numbers about Soul itself; inspector.py shows them, an agent may ask for them --
    def inspect(self):
        """Open it, or close it."""
        if self.inspector:
            self.inspector.cancel()
            self.inspector = None
            core.soul_outline(0, 0, 0, 0)
        else:
            self.inspector = self.task(self.keep("inspector"))

    def stats(self):
        """Counts since the start (two answers give what happened between them); worst_ms and pause_ms are of now."""
        n, w = (ctypes.c_longlong * 5)(), (ctypes.c_int * 3)()
        software = core.soul_stats(n)
        self.next_second(int(time.monotonic()))
        windows = []
        for win in self.stack:
            core.soul_window_stats(win.id, w)
            windows.append({"id": win.id, "app": win.app, "title": win.title, "updates": w[0], "pid": w[1],
                            "x11": bool(w[2])})
        return {"time": time.monotonic(), "frames": n[0], "slow": n[1], "pixels": n[2], "draw_ms": n[3] / 1e6,
                "worst_ms": n[4] / 1e6, "pause_ms": 1000 * max(self.busy[1:]), "software": bool(software),
                "screens": [box for _, _, box in self.monitors()], "windows": windows}

    def under(self):
        """What the pointer is on; while the inspector is open, that window has a frame."""
        at, part = (ctypes.c_int * 2)(), ctypes.create_string_buffer(64)
        win = self.windows.get(core.soul_under(at, part, 64))
        if self.inspector and not self.over:
            seen = win and not self.looking and not self.locked
            core.soul_outline(*(self.box(win) if seen else (0, 0, 0, 0)))
        return {"x": at[0], "y": at[1], "window": win.id if win else 0, "part": part.value.decode(),
                "box": self.box(win) if win else None}

    # -- the dock's size, side and apps, and the theme; the parts follow the file --
    def dock(self, size="", side="", look="", keep=None, light="", night="", text=""):
        """What is chosen, after a new choice if there is one. Without "apps" in it the dock finds its own."""
        wish = {"size": "medium", "side": "bottom", "theme": "soul", "light": "light", "night": "off"}
        may = {"size": ("small", "medium", "large"), "side": ("left", "bottom", "right"),
               "theme": tuple(theme.THEMES), "light": ("light", "dark"), "night": ("off", "on")}
        try:
            with open(DOCK, encoding="utf-8") as f:
                saved = json.load(f)
            wish |= {k: v for k, v in saved.items() if v in may.get(k, ())}
            if isinstance(apps := saved.get("apps"), list):
                wish["apps"] = [name for name in apps if isinstance(name, str)]
        except FileNotFoundError:
            pass
        except (ValueError, AttributeError, TypeError) as e:       # a broken file must not take the desktop down
            print(f"{DOCK}: {e}", flush=True)
        for key, new in (("size", size), ("side", side), ("theme", look), ("light", light), ("night", night)):
            if new and new not in may[key]:
                raise ValueError(f"the {key} is one of {', '.join(may[key])}")
            wish[key] = new or wish[key]
        if keep is not None:
            wish["apps"] = [str(name) for name in keep]
        if size or side or look or light or night or keep is not None:
            os.makedirs(os.path.dirname(DOCK), exist_ok=True)
            with open(f"{DOCK}.new", "w", encoding="utf-8") as f:
                json.dump(wish, f)
            os.replace(f"{DOCK}.new", DOCK)
        if light:
            self.task(self.setting("color-scheme", "'prefer-dark'" if light == "dark" else "'default'"))
        if text:
            if text not in TEXT:
                raise ValueError(f"the text is one of {', '.join(TEXT)}")
            self.text = TEXT[text]
            self.task(self.setting("text-scaling-factor", str(self.text)))
        wish["text"] = next((name for name, scale in TEXT.items() if abs(scale - (self.text or 1)) < 0.01), "")
        self.publish("dock", json.dumps(wish | {"scale": self.text}))
        core.soul_colours((ctypes.c_int * 6)(*theme.for_core(wish["theme"], wish["light"] == "dark")))
        self.look = wish["theme"], wish["light"] == "dark"
        if (wish["night"] == "on") != self.warm:        # a core from before it knows nothing of it
            self.warm = not self.warm
            core.soul_warm(self.warm)
        self.draw_buttons()
        for win in self.windows.values():
            self.write_title(win)
        self.kick()
        return wish

    async def setting(self, key, value=""):
        """Read or write it where programs look for it: GTK's, Chrome, Firefox."""
        said = await asyncio.create_subprocess_exec(
            "dconf", "write" if value else "read", f"/org/gnome/desktop/interface/{key}", *([value] if value else []),
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
        return (await said.communicate())[0].decode().strip()

    async def read_text(self):
        """How large words are now: it may be the choice of another desktop."""
        try:
            self.text = float(await self.setting("text-scaling-factor"))
        except ValueError:
            return
        self.dock()

    # -- the title bars that Soul draws, and the menu of layouts over their green button --
    def write_title(self, win):
        if core.soul_has_bar(win.id):
            core.soul_words(win.id, *pixels(drawing.words(win.title or win.app, theme.for_core(*self.look)[3:5],
                                                       self.text or 1)))

    def draw_buttons(self, under=0):
        core.soul_buttons(*pixels(drawing.buttons(under, *theme.for_buttons(*self.look))))

    def on_bar(self, wid, *_):
        """The title bar came or went while the window was open."""
        if win := self.windows.get(wid):
            self.write_title(win)
            self.fill(win)

    def later(self, seconds, do, *what):
        """One thing at a time: the menu opens soon, or closes soon."""
        def now():
            self.soon = None
            do(*what)
            self.kick()

        self.stay()
        self.soon = self.loop.call_later(seconds, now)

    def stay(self):
        if self.soon:
            self.soon.cancel()
            self.soon = None

    def on_hover(self, wid, button, *_):
        """The pointer came to a button of a title bar (1 close, 2 minimize, 3 full screen), or left them."""
        self.draw_buttons(button)
        win = self.windows.get(wid)
        if button == 3 and win and not (self.menu and self.menu[0] is win):
            self.later(0.4, self.open_menu, win)
        elif not self.menu:
            self.stay()

    def open_menu(self, win):
        if win in self.stack and self.seen(win) and not (self.locked or self.looking or self.grab):
            (x, y, _, _), (mx, my, mw, mh) = self.box(win), self.monitor(win)
            x = max(mx, min(x + 40, mx + mw - drawing.MENU_W))
            y = max(my, min(y + drawing.BAR, my + mh - drawing.MENU_H))
            self.menu = [win, x, y, None]
            self.draw_menu()

    def draw_menu(self):
        _, x, y, chosen = self.menu
        core.soul_picture(x, y, *pixels(drawing.layout_menu(chosen, *theme.for_menu(*self.look))))

    def close_menu(self):
        self.stay()
        if self.menu:
            self.menu = None
            core.soul_picture(0, 0, None, 0, 0)

    def on_motion(self, wid, x, y, *_):
        """Only while the menu is open. It stays while the pointer is on it or on the title bar, and a bit longer."""
        if not self.menu:
            return
        win, left, top, before = self.menu
        chosen = drawing.layout_at(x - left, y - top)
        if chosen != before:
            self.menu[3] = chosen
            self.draw_menu()
        near = left - 4 <= x < left + drawing.MENU_W + 4 and top - drawing.BAR <= y < top + drawing.MENU_H + 4
        if near:
            self.stay()
        elif not self.soon:
            self.later(0.3, self.close_menu)

    # -- what Soul's menu does --
    def lock(self):
        if not self.locked:
            if self.looking:
                self.overview()
            self.locked = True
            self.let_go()
            self.close_menu()
            core.soul_outline(0, 0, 0, 0)
            core.soul_lock(1)
            self.task(self.wait_for_password())

    async def wait_for_password(self):
        began, quick = time.monotonic(), 0
        while (code := await self.run_part("lock")) != 42:      # 42: the password was right; see lock.py
            if self.done.is_set():      # Soul itself ends, and its parts with it
                return
            print(f"the lock ended with code {code}, it starts again", file=sys.stderr, flush=True)
            quick, began = quick + 1 if time.monotonic() - began < 5 else 0, time.monotonic()
            if LOGIN and quick == 3:        # nobody is in yet: login.py decides what comes instead
                return self.done.set()
            await asyncio.sleep(0.5)
        if LOGIN:       # the login screen has done its work; login.py starts the desktop of that user
            return self.done.set()
        self.locked = False
        core.soul_lock(0)
        self.kick()

    def preferences(self):
        """Open your own rules in your editor; the file is made the first time."""
        if not os.path.exists(MINE):
            os.makedirs(os.path.dirname(MINE), exist_ok=True)
            with open(MINE, "x", encoding="utf-8") as f:
                f.write(rules.MINE)
        self.launch(f"xdg-open {shlex.quote(MINE)}")

    def task(self, coro):
        task = self.loop.create_task(coro)
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)
        return task

    # -- events from the core --
    def event(self, name, wid, a, b, c, d, text):
        try:
            handler = getattr(self, "on_" + name.decode())
            answer = handler(wid, a, b, c, d, (text or b"").decode("utf-8", "replace"))
            self.tell()
            return int(bool(answer))
        except Exception:       # a broken rule must never take the desktop down
            traceback.print_exc()
            return 0

    def on_socket(self, wid, a, b, c, d, text):
        os.environ["WAYLAND_DISPLAY"] = text
        with open(f"{STATE}/display", "w", encoding="utf-8") as f:
            f.write(text)

    def on_x11(self, wid, a, b, c, d, text):
        os.environ["DISPLAY"] = text        # X11 programs come here too, not to the desktop outside

    def on_screen(self, wid, *box):
        self.screen = box[:4]

    def on_usable(self, wid, *box):
        self.usable = box[:4]
        self.follow_monitors()
        if self.looking:
            self.draw_overview()

    def monitors(self):
        """[(name, model, box)] of the monitors that are there."""
        found, name, model, box = [], *(ctypes.create_string_buffer(64) for _ in range(2)), (ctypes.c_int * 4)()
        while core.soul_monitor_info(len(found), name, model, 64, box):
            found.append((name.value.decode("utf-8", "replace"), model.value.decode("utf-8", "replace"), tuple(box)))
        return found

    def on_monitors(self, *_):
        """One came, or has a new size: put them all where you want them."""
        sizes = {name: box[2:] for name, _, box in self.monitors()}
        if len(sizes) > 1:
            main, at = monitors.places(monitors.load(), sizes)
            for name, (x, y) in at.items():
                core.soul_monitor_place(name.encode(), x, y)
            core.soul_monitor_main(main.encode())

    def on_output_gone(self, *_):
        self.done.set()         # the window on GNOME was closed

    def on_host(self, wid, maximized, fullscreen, *_):
        self.host = "fullscreen" if fullscreen else "maximized" if maximized else "normal"
        self.publish("host", self.host)

    def on_grab(self, wid, on, *_):
        self.grabbed = bool(on)

    def on_title(self, wid, a, b, c, d, text):
        win = self.windows.setdefault(wid, Window(wid))
        win.title = text
        self.write_title(win)

    def on_bus(self, wid, a, b, c, d, text):
        """(name, path of the window's commands, of the program's, of its menus), each "" when there is none"""
        self.windows.setdefault(wid, Window(wid)).bus = tuple(text.split("\n"))

    def on_map(self, wid, w, h, c, d, app):
        win = self.windows.setdefault(wid, Window(wid))
        win.app, win.w, win.h = app, w, h
        win.before = 0, 0, w, h
        if not win.title:
            self.write_title(win)
        main = self.at(*self.screen[:2])
        now = self.desks.now[main]
        win.desk, win.opener = self.desks.normal(main), now if now.full else None
        self.stack.append(win)
        rules.place(self, win)

    def on_unmap(self, wid, *_):
        win = self.windows.pop(wid, None)
        if self.grab and self.grab[0] is win:
            self.let_go()
        if self.menu and self.menu[0] is win:
            self.close_menu()
        if win in self.stack:
            self.stack.remove(win)
        if not win or not win.desk:
            return
        if win.desk.full is win:
            self.desks.remove(win.desk)
        if win.opener in self.desks.all and self.seen(win) and not self.looking:
            return self.go(win.opener)      # a dialog of a program in full screen: back to it
        if not self.looking:
            return self.focus_next()
        if not self.stack:                  # the overview stays while there is a window
            return self.overview()
        self.draw_overview()
        if self.focused:
            core.soul_focus(self.focused.id)

    def on_key(self, wid, mods, sym, *_):
        if self.locked:
            return False
        self.close_menu()
        for (want, name), action in rules.KEYS.items():
            if mods & 0x4D == want and core.soul_keysym(name.encode()) == sym:
                return action(self) is not False
        if self.looking:        # the windows are away: no key may reach them
            self.overview_key(sym)
            return True
        return False

    def on_button(self, wid, x, y, code, mods, text):
        self.pointer = (x, y)
        if self.locked:
            return False
        if self.menu:
            win, left, top, _ = self.menu
            self.close_menu()
            if 0 <= x - left < drawing.MENU_W and 0 <= y - top < drawing.MENU_H:
                if chosen := drawing.layout_at(x - left, y - top):
                    self.focus(win)
                    self.tile(win, chosen)
                return True
        self.stay()
        if self.looking and not text:       # the pictures, or beside them; the dock and the bars work as ever
            self.press_in_overview(self.windows.get(wid), x, y, code)
            return True
        return rules.button(self, self.windows.get(wid), code, mods)

    def on_move(self, wid, x, y, *_):
        self.pointer = (x, y)
        self.drag(self.windows[wid])

    def on_resize(self, wid, x, y, edges, *_):
        self.pointer = (x, y)
        self.drag(self.windows[wid], edges)

    def on_maximize(self, wid, on, *_):
        win = self.windows[wid]
        if on or win.mode != "tiled":       # a program knows nothing of tiles: "not maximized" is no wish to leave one
            self.set_mode(win, "maximized" if on else "normal")

    def on_fullscreen(self, wid, on, named, x, y, *_):
        win = self.windows[wid]
        if on or win.mode != "tiled":
            self.set_mode(win, "fullscreen" if on else "normal", (x, y) if on and named else None)

    def on_minimize(self, wid, *_):
        self.minimize(self.windows[wid])

    def on_drag(self, wid, x, y, *_):
        if self.looking:
            return self.carry(x, y)
        win, edges, (px, py), (wx, wy, ww, wh) = self.grab
        dx, dy = x - px, y - py
        if win.mode != "normal":
            if win.mode == "fullscreen" or max(abs(dx), abs(dy)) < 8:       # or a click, by a hand not quite still
                return
            if edges:       # it goes on from the place it has
                win.mode, win.tile, win.since = "normal", "", 0.0
            else:           # its old size, under the pointer
                win.back = win.desk
                self.set_mode(win, "normal")
                w, h = win.before[2:]
                wx, wy = x - (px - wx) * w // max(ww, 1), y - min(py - wy, h // 2)
                self.grab, dx, dy = (win, 0, (x, y), (wx, wy, w, h)), 0, 0
        if not edges:
            self.move(win, wx + dx, wy + dy)
            over = self.landing(x, y)
            if over != self.over:
                self.over = over
                core.soul_outline(*(self.place_box(*over) if over else (0, 0, 0, 0)))
                self.wait_at_edge()
            return
        # edges as in xdg-shell: 1 top, 2 bottom, 4 left, 8 right
        w = max(120, ww + (dx if edges & 8 else -dx if edges & 4 else 0))
        h = max(80, wh + (dy if edges & 2 else -dy if edges & 1 else 0))
        self.move(win, wx + ww - w if edges & 4 else wx, wy + wh - h if edges & 1 else wy)
        core.soul_size(win.id, w, h)

    def wait_at_edge(self):
        """A dragged window that stays at a side of the screen goes on to the next desktop there, as on a Mac."""
        if self.hold:
            self.hold.cancel()
            self.hold = None
        place, box = self.over or ("", None)
        step = -1 if "left" in place else 1 if "right" in place else 0
        if not step:
            return

        def go_on():
            self.hold = None
            win, name = self.grab[0], self.at(*box[:2])
            if desk := self.desks.beside(self.desks.now[name], step, False):
                win.desk = win.back = self.desks.now[name] = desk
                self.refresh()
                self.wait_at_edge()
                self.kick()

        self.hold = self.loop.call_later(1, go_on)

    def on_drop(self, *_):
        if not self.grab:
            return
        if self.looking:
            return self.put_down()
        (win, *_), over = self.grab, self.over
        self.let_go()
        if over:
            place, (x, y, w, h) = over
            self.set_mode(win, "maximized" if place == "maximized" else "tiled", (x + w // 2, y + h // 2), place)
            before, size, back = self.start_of_drag         # it comes back to where the drag began, not where it ended
            if back in self.desks.all:
                win.before, win.size, win.back = before, size, back

    def let_go(self):
        self.grab = None
        if self.looking:
            core.soul_carry(0, 0, 0, 0, 0)
            core.soul_outline(0, 0, 0, 0)
        if self.over:
            self.over = None
            self.wait_at_edge()
            core.soul_outline(0, 0, 0, 0)

    def landing(self, x, y):
        """What a window gets that is let go here: at a side its half, in a corner that quarter, at the top everything.
        The edge between two monitors counts too."""
        box = (ctypes.c_int * 4)(*self.screen)
        core.soul_monitor(x, y, box)
        mx, my, mw, mh = box = tuple(box)
        near = [name for name, far in (("left", x - mx), ("right", mx + mw - 1 - x)) if far < EDGE]
        up = y < max(my + EDGE, self.area(box)[1])          # all of the menu bar, as on a Mac
        if not (near or up or y >= my + mh - EDGE):
            return None
        side = "left" if x < mx + CORNER else "right" if x >= mx + mw - CORNER else ""
        end = "top" if y < my + CORNER else "bottom" if y >= my + mh - CORNER else ""
        place = f"{end} {side}" if side and end else near[0] if near else "maximized" if up else ""
        return (place, box) if place else None

    # -- what the rules and the agent may do --
    @property
    def focused(self):
        return self.stack[-1] if self.stack and not self.idle and self.seen(self.stack[-1]) else None

    def box(self, win):
        box = (ctypes.c_int * 4)()
        core.soul_geometry(win.id, box)
        win.x, win.y, win.w, win.h = box
        return tuple(box)

    def put(self, win, x, y):
        win.x, win.y = x, y
        core.soul_move(win.id, x, y)

    def move(self, win, x, y):
        """By hand, by a rule or an agent: a normal window's own place is here from now on, on the monitor with its
        middle."""
        self.put(win, x, y)
        if win.mode != "normal":
            return
        _, _, w, h = self.box(win)
        name = self.at(x + w // 2, y + h // 2)
        if name != win.desk.on:
            seen, win.desk = self.seen(win), self.desks.normal(name)
            if seen:
                self.desks.now[name] = win.desk
            self.refresh()
        mx, my, *size = box = self.desks.there[name]
        win.before, win.size = (x - mx, y - my, *win.before[2:]), (*size, box == self.screen)

    def focus(self, win):
        """You chose it: it is the active window, its desktop is shown, and the overview closes."""
        if self.looking:
            self.overview()
        self.activate(win)

    def activate(self, win):
        self.stack.remove(win)
        self.stack.append(win)
        win.hidden = self.idle = False
        self.desks.now[win.desk.on] = win.desk
        self.refresh()
        core.soul_focus(win.id)

    def focus_next(self):
        """The window under the one that left, or none. The overview stays when it is open."""
        for win in reversed(self.stack):
            if self.seen(win):
                return self.activate(win)
        self.idle = True
        core.soul_unfocus()

    def minimize(self, win):
        if win.mode == "fullscreen":        # its desktop goes
            self.set_mode(win, "normal")
        win.hidden = True
        self.stack.remove(win)
        self.stack.insert(0, win)
        self.refresh()
        self.focus_next()

    def close(self, win):
        core.soul_close(win.id)

    def maximize(self, win):
        self.set_mode(win, "normal" if win.mode == "maximized" else "maximized")

    def fullscreen(self, win):
        self.set_mode(win, "normal" if win.mode == "fullscreen" else "fullscreen")

    def tile(self, win, place):
        """Put it in one of the TILES, or make it "maximized", "fullscreen", "normal" (its old place) or "minimized".
        MANY places the last used windows of its monitor too, this one first."""
        if place in MANY:
            others = [w for w in reversed(self.stack)
                      if w is not win and w.desk is win.desk and not w.hidden and w.mode != "fullscreen"]
            for one, its in zip([win, *others], MANY[place], strict=False):
                self.tile(one, its)
        elif place == "minimized":
            self.minimize(win)
        elif place in TILES:
            self.set_mode(win, "tiled", tile=place)
        elif place in ("maximized", "fullscreen", "normal"):
            self.set_mode(win, place)
        else:
            raise ValueError(f"a place is one of {', '.join((*drawing.LAYOUTS, 'normal', 'minimized'))}")

    def arrow(self, way):
        """Super and an arrow: the active window goes one step this way, see ARROWS in rules.py."""
        win = self.focused
        if win and win.mode != "fullscreen" and not self.looking:
            steps = rules.ARROWS[win.tile or win.mode]
            self.tile(win, steps[("left", "right", "up", "down").index(way)])

    def remember(self, win):
        """Its place while it is normal. Just after it became so, the program may still have another size: then the one
        it was given counts, or two quick arrows would lose it."""
        w, h = self.box(win)[2:]
        if time.monotonic() - win.since < 2:
            w, h = win.before[2:]
        win.before, win.back = (*win.before[:2], w, h), win.desk

    def set_mode(self, win, mode, middle=None, tile=""):
        """middle: of the monitor to fill, when the program named one; else it is the one the window is on."""
        if mode == "normal" and win.mode == "fullscreen" and win.tile:
            mode, tile = "tiled", win.tile      # as on a Mac: full screen ends where it began
        was, seen, desks = win.mode, self.seen(win), self.desks
        on = self.at(*middle) if middle else win.desk.on
        if mode == was and (mode != "tiled" or tile == win.tile) and on == win.desk.on:
            return
        if was == "normal":
            self.remember(win)
        if mode == "normal":
            win.since = time.monotonic()
        if mode != "fullscreen":
            win.tile = tile if mode == "tiled" else ""
        win.mode = mode
        if was == "fullscreen":
            win.desk = desks.remove(win.desk)
        if mode == "fullscreen":
            lost = win.desk.lost if on == win.desk.on else None
            win.desk = desks.add(on, win.desk, full=win, back=win.desk, lost=lost)
        elif middle and on != win.desk.on:
            win.desk = desks.normal(on)
        elif mode == "normal" and win.back in desks.all:
            win.desk = desks.normal(win.back.on) if seen else win.back      # never out of sight
        if seen:
            desks.now[win.desk.on] = win.desk
        core.soul_maximize(win.id, mode == "maximized")
        core.soul_fullscreen(win.id, mode == "fullscreen")
        if mode == "normal":            # a program may have opened larger than the screen
            _, _, w, h = self.area(self.monitor(win))
            win.before = (*win.before[:2], min(win.before[2], w), min(win.before[3], h))
            core.soul_size(win.id, *win.before[2:])
        self.settle(win)
        if seen and mode == "fullscreen":
            self.focus(win)
        self.refresh()

    def monitor(self, win):
        """The box of its monitor."""
        return self.desks.there[win.desk.on]

    def area(self, box):
        """What windows may use of the monitor with this box: the bar and the dock are on the main one."""
        return self.usable if box == self.screen else box

    def place_box(self, place, box):
        """The box of a place on the monitor with this box."""
        x, y, w, h = self.area(box)
        if place == "maximized":
            return x, y, w, h
        gap = rules.GAP
        wide, high = (w - 3 * gap) // 2, (h - 3 * gap) // 2      # left and upper ones; the others get the rest
        if place in ("top", "bottom"):
            x, w = x + gap, w - 2 * gap
        else:
            x, w = (x + 2 * gap + wide, w - 3 * gap - wide) if "right" in place else (x + gap, wide)
        if "bottom" in place:
            return x, y + 2 * gap + high, w, h - 3 * gap - high
        return x, y + gap, w, high if "top" in place else h - 2 * gap

    def fill(self, win):
        """After its title bar came or went: what is not normal keeps its place."""
        if win.desk and win.mode != "normal":
            self.settle(win)

    def settle(self, win):
        """Where it is follows from its desktop's monitor and its own place there, whatever happened to the monitors."""
        x, y, w, h = box = self.monitor(win)
        if win.mode != "normal":
            x, y, w, h = box if win.mode == "fullscreen" else self.place_box(win.tile or "maximized", box)
            self.put(win, x, y)
            return core.soul_size(win.id, w, h)
        _, _, ww, wh = self.box(win)
        if time.monotonic() - win.since < 2:
            ww, wh = win.before[2:]
        to = x + win.before[0], y + win.before[1]
        if win.size != (w, h, box == self.screen):      # not the monitor it was put on: all of it must be there
            x, y, w, h = self.area(box)
            to = max(x, min(to[0], x + w - ww)), max(y, min(to[1], y + h - wh))
        if to != (win.x, win.y):
            self.put(win, *to)
        return None

    def drag(self, win, edges=0):
        if win.mode == "fullscreen" or edges and win.mode == "maximized":
            return
        if win.mode == "normal":
            self.remember(win)
        self.start_of_drag = win.before, win.size, win.back
        self.grab = (win, edges, self.pointer, self.box(win))
        core.soul_grab(win.id)

    def launch(self, command):
        async def run():
            process = await asyncio.create_subprocess_shell(command, start_new_session=True)
            await process.wait()
        self.task(run())

    def volume(self, by=0):
        self.task(self.recording.turn(by))

    # -- the agent's door: one JSON request per line, on a socket only this user can open --
    def ask(self, do, id=None, x=0, y=0, command="", name="", place="", size="", side="", theme="",
            keep=None, light="", night="", text=""):
        win = self.windows.get(id) or self.focused
        match do:
            case "windows":
                return [{"id": w.id, "app": w.app, "title": w.title, "box": self.box(w),
                         "mode": w.mode, "tile": w.tile, "minimized": w.hidden,
                         "desktop": self.numbered().index(w.desk) + 1, "bar": bool(core.soul_has_bar(w.id)),
                         "focused": w is self.focused} for w in self.stack]
            case "desktops":        # of all monitors, from 1 on
                return [{"number": i, "monitor": d.on, "shown": self.desks.now[d.on] is d, "full": bool(d.full),
                         "waits_for": d.lost.name if d.lost else None,
                         "windows": [w.id for w in self.stack if w.desk is d]}
                        for i, d in enumerate(self.numbered(), 1)]
            case "desktop":         # place: "new" (name: the monitor), "close", "left", "right"; else go to number x
                if place in ("left", "right"):
                    self.beside(-1 if place == "left" else 1, along=id is not None)
                elif place == "new":
                    name = name or self.at(*self.screen[:2])
                    if name not in self.desks.there:
                        raise ValueError(f"no monitor {name!r}")
                    self.desks.add(name)
                    if self.looking:
                        self.draw_overview()
                elif not 0 < x <= len(self.desks.all):
                    raise ValueError(f"no desktop number {x}")
                elif place == "close":
                    self.close_desk(self.numbered()[x - 1])
                elif id is not None and win:
                    self.bring(win, self.numbered()[x - 1])
                else:
                    self.go(self.numbered()[x - 1])
            case "usable":
                return self.usable
            case "monitors":
                found = self.monitors()
                if place:           # "main", or the side of the main one
                    monitors.save(monitors.choose(monitors.load(), name, place, [n for n, *_ in found]))
                    self.on_monitors()
                    found = self.monitors()
                wish = monitors.load()
                main = monitors.places(wish, {n: box[2:] for n, _, box in found})[0]
                return [{"name": n, "model": model, "box": box, "main": n == main,
                         "side": None if n == main else wish["sides"].get(n, "right")} for n, model, box in found]
            case "dock":
                return self.dock(size, side, theme, keep, light, night, text)
            case "point":
                core.soul_point(x, y)
            case "press" | "release":
                core.soul_button(rules.LEFT, do == "press")
            case "key":             # one key of a real keyboard, by its evdev code: 125 is Super
                core.soul_key(x, 1)
                core.soul_key(x, 0)
            case "launch":
                self.launch(command)
            case "terminal":
                self.launch(rules.TERMINAL)
            case "circle":
                self.circle()
            case "volume":          # x: percent more, or less; 0: silent, and back; place "to": as loud as x
                if place == "to":
                    self.task(self.recording.turn_to(x))
                else:
                    self.volume(x)
            case "overview" | "lock" | "preferences" | "language":
                getattr(self, do)()
            case "hears":
                self.hears = x
            case "writes":          # from the bar: 1 while a language is chosen, 0 with letters
                core.soul_writes(x)
            case "grab":            # all keys for Soul's own window, or back to the desktop outside
                core.soul_host(ord("k"))
            case "state":
                return {"overview": self.looking, "locked": self.locked, "grab": self.grabbed,
                        "inspect": bool(self.inspector), "watched": json.loads(self.watched or "{}").get("who", {}),
                        "sign": json.loads(self.watched or "{}").get("sign")}
            case "inspect":
                self.inspect()
            case "reload":
                self.reload()
            case "stats":
                return self.stats()
            case "under":
                return self.under()
            case "messages":
                self.messages()
            case "nest":
                self.launch('unset SOUL_SIZE; exec bash "$SOUL_HOME/soul" nest')
            case "menu":            # the shortcuts in Soul's menu, from the rules
                if id is None:
                    return [name for name, _ in getattr(rules, "MENU", [])]
                rules.MENU[id][1](self)
            case "host":
                if not command:
                    return self.host
                if command == "close":
                    self.done.set()
                else:
                    core.soul_host(ord({"minimize": "m", "maximize": "x", "fullscreen": "f", "move": "g"}[command]))
            case "click":
                core.soul_point(x, y)
                button = rules.RIGHT if side == "right" else rules.LEFT
                core.soul_button(button, 1)
                core.soul_button(button, 0)
            case "move" | "focus" | "close" | "maximize" | "minimize" | "fullscreen" if win:
                getattr(self, do)(win, *((x, y) if do == "move" else ()))
            case "tile" if win:     # place: see tile()
                self.tile(win, place)
            case "quit":
                self.task(self.log_out())
            case _:
                raise ValueError(f"cannot do {do!r}")
        return "ok"

    async def serve(self, reader, writer):
        async for line in reader:
            asked = {}
            try:
                asked = json.loads(line)
                answer = {"ok": self.ask(**asked)}
            except Exception as e:
                answer = {"error": f"{type(e).__name__}: {e}"}
            do = asked.get("do") if isinstance(asked, dict) else None
            if do == "key":         # which one stays out of the log: it may be a password
                print('agent: {"do": "key"}', flush=True)
            elif do not in ("stats", "under"):      # the inspector asks for these all the time
                print("agent:", line.decode("utf-8", "replace").strip(), flush=True)     # the log of what was asked
            self.tell()
            self.kick()
            writer.write(json.dumps(answer, ensure_ascii=False).encode() + b"\n")
            await writer.drain()
        writer.close()

    async def serve_viewer(self, reader, writer):
        """The remote desktop's server asks for a screen for each monitor of its viewer in the words it knows, sway's:
        "i3-ipc", length and kind (0: a command), then "create_output" or "output HEADLESS-2 unplug".
        Kind 2 with ["shutdown"]: it stays, to be told when the user logs out."""
        try:
            while head := await reader.readexactly(14):
                magic, length, kind = struct.unpack("<6sII", head)
                if magic != b"i3-ipc" or length > 4096:
                    break
                text = (await reader.readexactly(length)).decode("utf-8", "replace")
                if kind == 2 and "".join(text.split()) == '["shutdown"]':
                    self.leaving.add(writer)
                    writer.write(sway(kind, {"success": True}))
                    await writer.drain()
                    continue
                words = text.split()
                match words if kind == 0 else []:
                    case ["create_output"]:
                        done = bool(core.soul_monitor_add())
                    case ["output", name, "unplug"]:
                        done = bool(core.soul_monitor_remove(name.encode()))
                    case _:
                        done = False
                print("viewer:", *words, "-> done" if done else "-> refused", flush=True)
                self.tell()
                self.kick()
                writer.write(sway(kind, [{"success": done}]))
                await writer.drain()
        except (asyncio.IncompleteReadError, OSError):
            pass
        self.leaving.discard(writer)
        writer.close()

    async def log_out(self):
        """The remote desktop's server hears it before the screen goes, or its app would take the end for a lost
        connection and come back to a new Soul. When the system ends Soul nobody is told: there it is to come back."""
        async def tell(writer):
            writer.transport.set_write_buffer_limits(0)     # wait until all of it is out
            writer.write(sway(0x80000006, {"change": "exit"}))
            await writer.drain()
        told, self.leaving = [tell(writer) for writer in self.leaving], set()
        try:
            await asyncio.wait_for(asyncio.gather(*told, return_exceptions=True), 0.5)
        except TimeoutError:
            print("viewer: one did not listen to the log out", flush=True)
        finally:
            self.done.set()

    def watch(self):
        """At the start and after a reload: follow the rules and who looks at the screen, with the code of now."""
        self.dock()
        self.task(self.read_text())
        self.publish("themes", code_saved("theme.py"))
        for task in self.following:
            task.cancel()
        self.recording = recording.Recording(lambda now: self.publish("volume", json.dumps(now)))
        self.following = [self.task(self.watch_rules()), self.task(self.watch_viewers()),
                          self.task(self.recording.follow_sound()), self.task(self.recording.follow_cameras())]

    async def watch_viewers(self):
        """Who records, and what: a sign on every monitor, and the bar has the list, see menubar.py."""
        pids = (ctypes.c_int * 16)()
        while True:
            found = self.recording.now()
            for pid in pids[:core.soul_watchers(pids, 16)]:
                if name := recording.program(pid) if pid else "a program":
                    found.setdefault((name, pid), set()).add("screen")
            server = self.viewer_server()
            sign = None if not found else "grey" if server and all(pid == server for _, pid in found) else "red"
            who = {name: sorted(set().union(*(found[one] for one in found if one[0] == name)))
                   for name in sorted({name for name, _ in found})}
            text = json.dumps({"who": who, "sign": sign}, ensure_ascii=False)
            if text != self.watched:
                self.watched = text
                self.publish("watched", text)
                core.soul_sign(*pixels(drawing.sign(sign == "red")) if sign else (None, 0, 0))
                self.kick()
            await asyncio.sleep(0.5)

    def viewer_server(self):
        """The process of the remote desktop's server, or None. Not by its name, which any program can take: it is the
        one that stays on the viewer's socket to hear of a log out, and the kernel says which process that is. With a
        second one there, one of them is no server: then neither counts."""
        there = {struct.unpack("3i", writer.get_extra_info("socket").getsockopt(
            socket.SOL_SOCKET, socket.SO_PEERCRED, 12))[0] for writer in self.leaving if not writer.is_closing()}
        return there.pop() if len(there) == 1 and 0 not in there else None

    def new_themes(self):
        """The saved theme.py, or the old one when it has a mistake."""
        global theme
        old = theme
        try:
            theme = load("theme", f"{HOME}/theme.py")
            self.dock()
            self.publish("themes", code_saved("theme.py"))      # the parts start again with them, see follow_code
        except Exception:
            sys.modules["theme"] = theme = old
            raise

    async def watch_rules(self):
        """Your rules and the themes show when they are saved. But not themes that came with a newer compositor.py:
        those wait for reload()."""
        global rules

        def saved():
            return [os.path.exists(path) and os.stat(path).st_mtime_ns for path in (f"{HOME}/rules.py", MINE)]

        seen, looks, code = saved(), code_saved("theme.py"), code_saved()
        while True:
            await asyncio.sleep(0.5)
            if saved() != seen:
                seen = saved()
                try:
                    rules = load_rules()
                    for win in self.stack:      # the gap may be another one
                        self.fill(win)
                    self.kick()
                    print("rules loaded again", flush=True)
                except Exception:       # half-saved or broken: keep the desktop, say why
                    traceback.print_exc()
            if code_saved("theme.py") != looks and code_saved() == code:
                looks = code_saved("theme.py")
                try:
                    self.new_themes()
                    print("themes loaded again", flush=True)
                except Exception:
                    traceback.print_exc()

    async def keep(self, name):
        """The dock, the circle and the messages are programs of their own: when one ends, start it again."""
        while True:
            await self.run_part(name)
            if name == "dock":
                self.hears = 0
            await asyncio.sleep(0.5)

    async def keep_languages(self):
        """The input method. When it fails it starts again; not after three quick failures, or if the user ended it."""
        command, quick = languages.command(), 0
        while quick < 3:
            began = time.monotonic()
            if not await self.run_part("ibus", *command):
                return print("IBus ended: it starts again with the next login", flush=True)
            quick = 0 if time.monotonic() - began > 60 else quick + 1
            await asyncio.sleep(5)
        print("IBus failed three times: no Chinese, Japanese and Korean until the next login", flush=True)

    async def run_part(self, name, *command):
        """One of Soul's own programs, or a command that brings others along: they end with it, however it ends."""
        env = os.environ | ({} if command else {"LD_PRELOAD": "libgtk4-layer-shell.so.0"})
        env["SOUL_PART"] = f"{os.path.basename(STATE)}-{name}"      # its name in the journal
        own = {"env": env, "start_new_session": bool(command)}
        run = command or (sys.executable, f"{HOME}/{name}.py")
        if in_journal():        # systemd-cat becomes the part itself
            part = await asyncio.create_subprocess_exec("systemd-cat", f"--identifier={env['SOUL_PART']}", *run, **own)
        else:
            with open(f"{STATE}/{name}.log", "ab") as log:
                part = await asyncio.create_subprocess_exec(*run, stdout=log, stderr=log, **own)
        if command:
            self.groups[name] = part.pid
        try:
            return await part.wait()
        except asyncio.CancelledError:      # it is not wanted any more
            if part.returncode is None:
                part.terminate()
            raise
        finally:
            if command:
                self.end_group(name)

    def end_group(self, name):
        try:
            os.killpg(self.groups.pop(name), signal.SIGKILL)        # a frozen one hears nothing else
        except (KeyError, ProcessLookupError):
            pass


def in_journal():
    """Soul writes to systemd's journal, as in a login: then its parts do too, by their names. Else each has a file."""
    return bool(stat.S_ISSOCK(os.fstat(1).st_mode) and shutil.which("systemd-cat"))


def sway(kind, what):
    """An answer or an event as sway's IPC writes it."""
    text = json.dumps(what).encode()
    return struct.pack("<6sII", b"i3-ipc", len(text), kind) + text


def inside(box, x, y):
    return 0 <= x - box[0] < box[2] and 0 <= y - box[1] < box[3]


def pixels(made):
    """A cairo picture as the core takes it: what it points to, width, height."""
    made.flush()
    data = made.get_data()
    return (ctypes.c_char * len(data)).from_buffer(data), made.get_width(), made.get_height()


def code_saved(name="compositor.py"):
    return str(os.stat(f"{HOME}/{name}").st_mtime_ns)


# What a program that the message bus starts needs to know. Soul's own bus has the rest from Soul, the login's has not.
TEXT = {"small": 1.0, "medium": 1.25, "large": 1.5}        # small: as programs are made
FOR_BUS = ("WAYLAND_DISPLAY", "DISPLAY", "XDG_CURRENT_DESKTOP", "GTK_IM_MODULE")
FOR_LOGIN_BUS = ("XDG_SESSION_TYPE", "SOUL_STATE", "SOUL_HOME", "SOUL_NAME", "DCONF_PROFILE", "GSK_RENDERER",
                 "GVFS_DISABLE_FUSE")


async def run(*command):
    try:
        process = await asyncio.create_subprocess_exec(*command)
        await asyncio.wait_for(process.wait(), 5)
    except (OSError, TimeoutError) as e:
        print(f"{command[0]}: {e!r}", flush=True)


async def tell_bus(login):
    names = [n for n in FOR_BUS + (FOR_LOGIN_BUS if login else ()) if n in os.environ]
    await run("dbus-update-activation-environment", *(["--systemd"] if login else []), *names)


async def wake_portals():
    """A portal tells programs the colours, opens their files. One that was asked for after a log out found no display
    and failed, but nobody tells the bus: it goes on waiting for 2 minutes, and each program opened after the next login
    waits with it. A start with a display ends that, for those that failed.
    The portal itself outlives a log out, but not its part that offers the screen, and it never asks for that again: OBS
    and video calls find none. So one that still runs starts anew; only on a bus without another desktop."""
    if shutil.which("systemctl"):
        order = "systemctl", "--user", "--quiet", "--no-block"
        await run(*order, "try-restart", "xdg-desktop-portal.service")
        await run(*order, "--state=failed", "start", "xdg-desktop-portal*.service")


async def leave_bus():
    """The login's bus stays after Soul: the next desktop there must not find Soul's names. A bus can't forget one, only
    have it empty; the settings file stays in its place, without Soul's own title bar buttons."""
    default = "/etc/dconf/profile/user"
    text = "user-db:user\n"
    if os.path.exists(default):
        with open(default, encoding="utf-8") as f:
            text = f.read()
    if profile := os.environ.get("DCONF_PROFILE"):
        with open(profile, "w", encoding="utf-8") as f:
            f.write(text)
    names = [n for n in FOR_BUS + FOR_LOGIN_BUS if n != "DCONF_PROFILE"]
    await run("dbus-update-activation-environment", *(f"{n}=" for n in names))
    if shutil.which("systemctl"):
        await run("systemctl", "--user", "unset-environment", *names, "DCONF_PROFILE")


async def main():
    saved = code_saved()
    soul = Soul()
    os.umask(0o077)
    viewer = None
    if os.environ["SOUL_NAME"] == "soul-desktop":       # before the display: its server looks for this one at once
        viewer = f"{os.environ['XDG_RUNTIME_DIR']}/sway-ipc.{os.getuid()}.{os.getpid()}.sock"
        await asyncio.start_unix_server(lambda *ends: soul.serve_viewer(*ends), viewer)
    soul.start()
    if os.environ.pop("SOUL_LOCKED", "") or LOGIN:      # before the first picture; not for a Soul inside this one
        soul.lock()
    for sig in (signal.SIGTERM, signal.SIGINT):
        soul.loop.add_signal_handler(sig, soul.done.set)
    server = await asyncio.start_unix_server(lambda *ends: soul.serve(*ends), f"{STATE}/control.sock")
    # The unix socket is the door. For debugging, SOUL_DOOR_TCP=127.0.0.1:47000 adds TCP, with a token.
    if tcp := os.environ.get("SOUL_DOOR_TCP"):
        token = secrets.token_urlsafe(24)
        with open(f"{STATE}/token", "w", encoding="utf-8") as f:
            f.write(token)
        soul.task(bridge(tcp, f"{STATE}/control.sock", token))
    # your rules.py may be a whole copy from before IBus
    input_method = not LOGIN and getattr(rules, "IBUS", True) and languages.languages() and languages.command()
    if input_method:        # with ibus-gtk3 or ibus-gtk4 installed, GTK's programs would go past Soul, straight to IBus
        os.environ["GTK_IM_MODULE"] = "wayland"
    login_bus = os.environ.pop("SOUL_LOGIN_BUS", "")        # not for a Soul inside this one
    await tell_bus(login_bus)
    if login_bus:
        soul.task(wake_portals())
    with open(f"{STATE}/pid", "w", encoding="utf-8") as f:
        f.write(str(os.getpid()))
    soul.publish("code", saved)
    soul.watch()
    for part in () if LOGIN else ("dock", "circle", "messages"):
        soul.task(soul.keep(part))
    if input_method:
        soul.task(soul.keep_languages())
    print("Soul is up on", os.environ["WAYLAND_DISPLAY"], flush=True)
    await soul.done.wait()
    for sig in (signal.SIGTERM, signal.SIGINT):       # a second one would find the loop closed already
        signal.signal(sig, signal.SIG_IGN)
    server.close()
    for task in list(soul.tasks):
        task.cancel()
    if viewer:
        os.unlink(viewer)
    if login_bus:
        await leave_bus()
    core.soul_stop()


if __name__ == "__main__":      # not when reload() loads it
    asyncio.run(main())

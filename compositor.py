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
import struct
import sys
import time
import traceback
from dataclasses import dataclass

import drawing
import monitors
import recording
import theme
from bridge import bridge

HOME = os.environ["SOUL_HOME"]
DOCK = os.path.expanduser("~/.config/soul/dock.json")       # {"size": "small", "side": "left"}, from the circle's menu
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
    before: tuple | None = None     # its place while it was normal
    since: float = 0.0              # when it became normal again: a program needs a moment to follow
    on: tuple | None = None         # while it is not normal: the name and the box of its monitor
    hidden: bool = False            # minimized


class Soul:
    def __init__(self):
        self.windows, self.stack = {}, []       # stack: the focused window is last
        self.usable = self.screen = (0, 0, 1280, 720)
        self.grab = None
        self.look = "soul"      # the theme
        self.menu = None        # the layout menu, while it is open: [its window, x, y, what is under the pointer]
        self.soon = None        # a timer: the menu opens, or closes
        self.over = None        # where the dragged window would go now: (place, the box of the monitor)
        self.host = None        # Soul's own window on another desktop: "normal", "maximized" or "fullscreen"
        self.told, self.listed, self.asked = None, None, 0
        self.shown, self.chosen = [], 0         # the overview: its windows, and the one with the frame
        self.locked = self.grabbed = False
        self.inspector = None                   # the task that keeps it running, while it is on
        self.busy = [0, 0.0, 0.0]               # this second, its longest dispatch, that of the second before
        self.tasks = set()
        self.done = asyncio.Event()
        self.loop = asyncio.get_running_loop()
        # Kept, or C would call freed memory. Looked up at each call, so that reload() can change what it does.
        self.callback = EVENT(lambda *what: self.event(*what))
        self.following = []
        self.watched = None     # the programs that take pictures of the screen all the time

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

    def tell(self):
        win = self.focused
        now = {"app": win.app, "title": win.title} if win else {}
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
                for name in ("compositor", "drawing", "monitors", "recording", "bridge", "theme")}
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
        for old, start in ((self, fresh), *((w, window) for w in self.windows.values())):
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
        if self.shown:
            self.shown = []
            return core.soul_overview(0)
        if self.stack and not self.locked:
            self.shown = sorted(self.stack, key=lambda w: w.id)
            self.chosen = self.shown.index(self.stack[-1])
            self.draw_overview()

    def draw_overview(self):
        """As many columns as make the pictures largest; none is larger than its window."""
        x, y, w, h = self.usable
        x, w = x + 44, w - 88       # the circle at the right covers no close button
        sizes = [self.box(win)[2:] for win in self.shown]
        gap, best = 36, (0, 1)
        for columns in range(1, len(sizes) + 1):
            rows = -(-len(sizes) // columns)
            wide, high = w // columns - gap, h // rows - gap
            best = max(best, (min(1, *(min(wide / max(ww, 1), high / max(wh, 1)) for ww, wh in sizes)), columns))
        scale, columns = best
        rows = -(-len(sizes) // columns)
        core.soul_overview(1)
        self.crosses = {}
        for i, (win, (ww, wh)) in enumerate(zip(self.shown, sizes, strict=True)):
            row, column = divmod(i, columns)
            in_row = min(columns, len(sizes) - row * columns)
            middle = x + (w - in_row * w // columns) // 2 + (2 * column + 1) * w // (2 * columns)
            tw, th = int(ww * scale), int(wh * scale)
            left, up = middle - tw // 2, y + (2 * row + 1) * h // (2 * rows) - th // 2
            core.soul_thumb(win.id, left, up, tw, th, i == self.chosen, CROSS)
            self.crosses[win.id] = left + tw - CROSS, up
        self.columns = columns

    def on_cross(self, win, x, y):
        left, up = self.crosses[win.id]
        return left <= x < left + CROSS and up <= y < up + CROSS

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
        steps = {"Left": -1, "Right": 1, "Tab": 1, "Up": -self.columns, "Down": self.columns}
        name = next((n for n in (*steps, "Return", "Escape", "Delete") if core.soul_keysym(n.encode()) == sym), None)
        if name == "Escape":
            self.overview()
        elif name == "Return":
            self.focus(self.shown[self.chosen])
        elif name == "Delete":
            self.close_shown(self.shown[self.chosen])
        elif name:
            to = self.chosen + steps[name]
            if name not in ("Up", "Down"):
                to %= len(self.shown)
            if 0 <= to < len(self.shown):
                self.chosen = to
            self.draw_overview()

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
            seen = win and not self.shown and not self.locked
            core.soul_outline(*(self.box(win) if seen else (0, 0, 0, 0)))
        return {"x": at[0], "y": at[1], "window": win.id if win else 0, "part": part.value.decode(),
                "box": self.box(win) if win else None}

    # -- the dock's size and side, and the theme; the parts follow the file --
    def dock(self, size="", side="", look=""):
        """What is chosen, after a new choice if there is one."""
        wish = {"size": "medium", "side": "bottom", "theme": "soul"}
        may = {"size": ("small", "medium", "large"), "side": ("left", "bottom", "right"),
               "theme": tuple(theme.THEMES)}
        try:
            with open(DOCK, encoding="utf-8") as f:
                wish |= {k: v for k, v in json.load(f).items() if v in may.get(k, ())}
        except FileNotFoundError:
            pass
        except (ValueError, AttributeError, TypeError) as e:       # a broken file must not take the desktop down
            print(f"{DOCK}: {e}", flush=True)
        for key, new in (("size", size), ("side", side), ("theme", look)):
            if new and new not in may[key]:
                raise ValueError(f"the {key} is one of {', '.join(may[key])}")
            wish[key] = new or wish[key]
        if size or side or look:
            os.makedirs(os.path.dirname(DOCK), exist_ok=True)
            with open(f"{DOCK}.new", "w", encoding="utf-8") as f:
                json.dump(wish, f)
            os.replace(f"{DOCK}.new", DOCK)
        self.publish("dock", json.dumps(wish))
        core.soul_colours((ctypes.c_int * 6)(*theme.for_core(wish["theme"])))
        self.look = wish["theme"]
        core.soul_buttons(*pixels(drawing.buttons()))
        for win in self.windows.values():
            self.write_title(win)
        self.kick()
        return wish

    # -- the title bars that Soul draws, and the menu of layouts over their green button --
    def write_title(self, win):
        if core.soul_has_bar(win.id):
            core.soul_words(win.id, *pixels(drawing.words(win.title or win.app, theme.for_core(self.look)[3:5])))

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
        """The pointer came to a button of a title bar (1 close, 2 minimize, 3 the green one), or left them."""
        win = self.windows.get(wid)
        if button == 3 and win and not (self.menu and self.menu[0] is win):
            self.later(0.4, self.open_menu, win)
        elif not self.menu:
            self.stay()

    def open_menu(self, win):
        if win in self.stack and not (win.hidden or self.locked or self.shown or self.grab):
            (x, y, _, _), (mx, my, mw, mh) = self.box(win), self.monitor(win)
            x = max(mx, min(x + 40, mx + mw - drawing.MENU_W))
            y = max(my, min(y + drawing.BAR, my + mh - drawing.MENU_H))
            self.menu = [win, x, y, None]
            self.draw_menu()

    def draw_menu(self):
        _, x, y, chosen = self.menu
        core.soul_picture(x, y, *pixels(drawing.layout_menu(chosen, *theme.for_menu(self.look))))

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
            if self.shown:
                self.overview()
            self.locked = True
            self.let_go()
            self.close_menu()
            core.soul_outline(0, 0, 0, 0)
            core.soul_lock(1)
            self.task(self.wait_for_password())

    async def wait_for_password(self):
        while await self.run_part("lock") != 42:        # 42: the password was right; see lock.py
            await asyncio.sleep(0.5)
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
        if self.shown:
            self.draw_overview()
        for win in self.stack:      # the screen changed: what fills it follows, what lost its monitor comes back
            self.fill(win)
            (x, y, w, h), (mx, my, mw, mh) = self.box(win), self.monitor(win)
            if x >= mx + mw or y >= my + mh or x + w <= mx or y + h <= my:
                self.move(win, *self.usable[:2])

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

    def on_map(self, wid, w, h, c, d, app):
        win = self.windows.setdefault(wid, Window(wid))
        win.app, win.w, win.h = app, w, h
        if not win.title:
            self.write_title(win)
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
        if win not in self.shown:
            return self.focus_next()
        chosen = self.shown[self.chosen]
        self.shown.remove(win)          # the overview stays while it has a picture
        if not self.shown:
            return core.soul_overview(0)
        self.chosen = self.shown.index(chosen) if chosen in self.shown else min(self.chosen, len(self.shown) - 1)
        self.draw_overview()
        if self.focused:
            core.soul_focus(self.focused.id)

    def on_key(self, wid, mods, sym, *_):
        if self.locked:
            return False
        self.close_menu()
        for (want, name), action in rules.KEYS.items():
            if mods & 0x4D == want and core.soul_keysym(name.encode()) == sym:
                action(self)
                return True
        if self.shown:          # the windows are away: no key may reach them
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
        if self.shown and not text:         # a picture, or beside them; the dock and the bars work as ever
            win = self.windows.get(wid)
            if win and code == rules.LEFT and self.on_cross(win, x, y):
                self.close_shown(win)
            else:
                self.focus(win) if win else self.overview()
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
        win, edges, (px, py), (wx, wy, ww, wh) = self.grab
        dx, dy = x - px, y - py
        if win.mode != "normal":
            if win.mode == "fullscreen" or max(abs(dx), abs(dy)) < 8:       # or a click, by a hand not quite still
                return
            if edges:       # it goes on from the place it has
                win.mode, win.tile, win.since = "normal", "", 0.0
            else:           # its old size, under the pointer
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
            return
        # edges as in xdg-shell: 1 top, 2 bottom, 4 left, 8 right
        w = max(120, ww + (dx if edges & 8 else -dx if edges & 4 else 0))
        h = max(80, wh + (dy if edges & 2 else -dy if edges & 1 else 0))
        self.move(win, wx + ww - w if edges & 4 else wx, wy + wh - h if edges & 1 else wy)
        core.soul_size(win.id, w, h)

    def on_drop(self, *_):
        (win, *_), over = self.grab, self.over
        self.let_go()
        if over:
            place, (x, y, w, h) = over
            before = win.before             # where the drag began, not where it ended
            self.set_mode(win, "maximized" if place == "maximized" else "tiled", (x + w // 2, y + h // 2), place)
            win.before = before

    def let_go(self):
        self.grab = None
        if self.over:
            self.over = None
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
        return self.stack[-1] if self.stack and not self.stack[-1].hidden else None

    def box(self, win):
        box = (ctypes.c_int * 4)()
        core.soul_geometry(win.id, box)
        win.x, win.y, win.w, win.h = box
        return tuple(box)

    def move(self, win, x, y):
        win.x, win.y = x, y
        core.soul_move(win.id, x, y)

    def focus(self, win):
        if self.shown:
            self.overview()
        self.stack.remove(win)
        self.stack.append(win)
        if win.hidden:
            win.hidden = False
            core.soul_show(win.id, 1)
        core.soul_focus(win.id)

    def focus_next(self):
        """The window under the one that left, or none."""
        for win in reversed(self.stack):
            if not win.hidden:
                return self.focus(win)
        core.soul_unfocus()

    def minimize(self, win):
        win.hidden = True
        self.stack.remove(win)
        self.stack.insert(0, win)
        core.soul_show(win.id, 0)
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
            on = self.monitor(win)
            others = [w for w in reversed(self.stack) if w is not win and not w.hidden and self.monitor(w) == on]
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
        if win and win.mode != "fullscreen" and not self.shown:
            steps = rules.ARROWS[win.tile or win.mode]
            self.tile(win, steps[("left", "right", "up", "down").index(way)])

    def remember(self, win):
        """Its place while it is normal. Just after it became so, the program may still have another size: then the one
        it was given counts, or two quick arrows would lose it."""
        x, y, w, h = self.box(win)
        if time.monotonic() - win.since < 2:
            w, h = win.before[2:]
        win.before = x, y, w, h

    def set_mode(self, win, mode, middle=None, tile=""):
        """middle: of the monitor to fill, when the program named one; else it is the one the window is on."""
        if mode == "normal" and win.mode == "fullscreen" and win.tile:
            mode, tile = "tiled", win.tile      # as on a Mac: full screen ends where it began
        if mode == win.mode and (mode != "tiled" or tile == win.tile) and not middle:
            return
        if win.mode == "normal":
            self.remember(win)
        if win.mode == "normal" or middle:
            win.on = None
        if mode == "normal":
            win.since = time.monotonic()
        if mode != "fullscreen":
            win.tile = tile if mode == "tiled" else ""
        win.mode = mode
        core.soul_maximize(win.id, mode == "maximized")
        core.soul_fullscreen(win.id, mode == "fullscreen")
        if mode == "normal":
            self.move(win, *win.before[:2])
            core.soul_size(win.id, *win.before[2:])
        if middle:
            _, _, w, h = self.box(win)
            self.move(win, middle[0] - w // 2, middle[1] - h // 2)
        self.fill(win)

    def monitor(self, win):
        """The box of the monitor with the window's middle, or of the nearest one."""
        x, y, w, h = self.box(win)
        box = (ctypes.c_int * 4)(*self.screen)
        core.soul_monitor(x + w // 2, y + h // 2, box)
        return tuple(box)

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
        """Its place when it is not normal: again when the dock or a monitor changed. It stays on its monitor while that
        one is there, else it goes to the nearest; and so does the place it comes back to."""
        if win.mode == "normal":
            return
        there = {name: box for name, _, box in self.monitors()}
        name, was = win.on or ("", None)
        box = there.get(name) or self.monitor(win)
        if was and was != box:
            (ax, ay, aw, ah), (x, y, w, h) = self.area(box), win.before
            x, y = x + box[0] - was[0], y + box[1] - was[1]
            win.before = max(ax, min(x, ax + aw - w)), max(ay, min(y, ay + ah - h)), w, h
        win.on = next((name for name in there if there[name] == box), ""), box
        x, y, w, h = box if win.mode == "fullscreen" else self.place_box(win.tile or "maximized", box)
        self.move(win, x, y)
        core.soul_size(win.id, w, h)

    def drag(self, win, edges=0):
        if win.mode == "fullscreen" or edges and win.mode == "maximized":
            return
        if win.mode == "normal":
            self.remember(win)
        self.grab = (win, edges, self.pointer, self.box(win))
        core.soul_grab(win.id)

    def launch(self, command):
        async def run():
            process = await asyncio.create_subprocess_shell(command, start_new_session=True)
            await process.wait()
        self.task(run())

    # -- the agent's door: one JSON request per line, on a socket only this user can open --
    def ask(self, do, id=None, x=0, y=0, command="", name="", place="", size="", side="", theme=""):
        win = self.windows.get(id) or self.focused
        match do:
            case "windows":
                return [{"id": w.id, "app": w.app, "title": w.title, "box": self.box(w),
                         "mode": w.mode, "tile": w.tile, "minimized": w.hidden, "bar": bool(core.soul_has_bar(w.id)),
                         "focused": w is self.focused} for w in self.stack]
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
                return self.dock(size, side, theme)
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
            case "overview" | "lock" | "preferences":
                getattr(self, do)()
            case "grab":            # all keys for Soul's own window, or back to the desktop outside
                core.soul_host(ord("k"))
            case "state":
                return {"overview": bool(self.shown), "locked": self.locked, "grab": self.grabbed,
                        "inspect": bool(self.inspector), "watched": json.loads(self.watched or "{}").get("who", {})}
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
                core.soul_button(rules.LEFT, 1)
                core.soul_button(rules.LEFT, 0)
            case "move" | "focus" | "close" | "maximize" | "minimize" | "fullscreen" if win:
                getattr(self, do)(win, *((x, y) if do == "move" else ()))
            case "tile" if win:     # place: see tile()
                self.tile(win, place)
            case "quit":
                self.done.set()
            case _:
                raise ValueError(f"cannot do {do!r}")
        return "ok"

    async def serve(self, reader, writer):
        async for line in reader:
            try:
                answer = {"ok": self.ask(**json.loads(line))}
            except Exception as e:
                answer = {"error": f"{type(e).__name__}: {e}"}
            if not line.startswith((b'{"do": "stats"', b'{"do": "under"')):      # the inspector asks all the time
                print("agent:", line.decode("utf-8", "replace").strip(), flush=True)     # the log of what was asked
            self.tell()
            self.kick()
            writer.write(json.dumps(answer, ensure_ascii=False).encode() + b"\n")
            await writer.drain()
        writer.close()

    async def serve_viewer(self, reader, writer):
        """The remote desktop's server asks for a screen for each monitor of its viewer in the words it knows, sway's:
        "i3-ipc", length and kind (0: a command), then "create_output" or "output HEADLESS-2 unplug"."""
        try:
            while head := await reader.readexactly(14):
                magic, length, kind = struct.unpack("<6sII", head)
                if magic != b"i3-ipc" or length > 4096:
                    break
                words = (await reader.readexactly(length)).decode("utf-8", "replace").split()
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
                answer = json.dumps([{"success": done}]).encode()
                writer.write(struct.pack("<6sII", magic, len(answer), kind) + answer)
                await writer.drain()
        except (asyncio.IncompleteReadError, OSError):
            pass
        writer.close()

    def watch(self):
        """At the start and after a reload: follow the rules and who looks at the screen, with the code of now."""
        self.dock()
        for task in self.following:
            task.cancel()
        self.recording = recording.Recording()
        self.following = [self.task(self.watch_rules()), self.task(self.watch_viewers()),
                          self.task(self.recording.follow_sound()), self.task(self.recording.follow_cameras())]

    async def watch_viewers(self):
        """Who records, and what: the bar shows an icon with the list, see menubar.py."""
        pids = (ctypes.c_int * 16)()
        while True:
            found = self.recording.now()
            for pid in pids[:core.soul_watchers(pids, 16)]:
                if name := recording.program(pid) if pid else "a program":
                    found.setdefault(name, set()).add("screen")
            who = {name: sorted(found[name]) for name in sorted(found) if name not in rules.UNSEEN}
            win = self.focused
            full = bool(win and win.mode == "fullscreen" and self.monitor(win) == self.screen)      # over the bar
            text = json.dumps({"who": who, "full": full}, ensure_ascii=False)
            if text != self.watched:
                self.watched = text
                self.publish("watched", text)
            await asyncio.sleep(1)

    async def watch_rules(self):
        global rules

        def saved():
            return [os.path.exists(path) and os.stat(path).st_mtime_ns for path in (f"{HOME}/rules.py", MINE)]

        seen = saved()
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

    async def keep(self, name):
        """The dock, the circle and the messages are programs of their own: when one ends, start it again."""
        while True:
            await self.run_part(name)
            await asyncio.sleep(0.5)

    async def run_part(self, name):
        env = os.environ | {"LD_PRELOAD": "libgtk4-layer-shell.so.0"}
        with open(f"{STATE}/{name}.log", "ab") as log:
            part = await asyncio.create_subprocess_exec(
                sys.executable, f"{HOME}/{name}.py", env=env, stdout=log, stderr=log)
        try:
            return await part.wait()
        except asyncio.CancelledError:      # it is not wanted any more
            if part.returncode is None:
                part.terminate()
            raise


def pixels(made):
    """A cairo picture as the core takes it: what it points to, width, height."""
    made.flush()
    data = made.get_data()
    return (ctypes.c_char * len(data)).from_buffer(data), made.get_width(), made.get_height()


def code_saved():
    return str(os.stat(f"{HOME}/compositor.py").st_mtime_ns)


# What a program that the message bus starts needs to know. Soul's own bus has the rest from Soul, the login's has not.
FOR_BUS = ("WAYLAND_DISPLAY", "DISPLAY", "XDG_CURRENT_DESKTOP")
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
    for sig in (signal.SIGTERM, signal.SIGINT):
        soul.loop.add_signal_handler(sig, soul.done.set)
    server = await asyncio.start_unix_server(lambda *ends: soul.serve(*ends), f"{STATE}/control.sock")
    # The unix socket is the door. For debugging, SOUL_DOOR_TCP=127.0.0.1:47000 adds TCP, with a token.
    if tcp := os.environ.get("SOUL_DOOR_TCP"):
        token = secrets.token_urlsafe(24)
        with open(f"{STATE}/token", "w", encoding="utf-8") as f:
            f.write(token)
        soul.task(bridge(tcp, f"{STATE}/control.sock", token))
    login_bus = os.environ.pop("SOUL_LOGIN_BUS", "")        # not for a Soul inside this one
    await tell_bus(login_bus)
    with open(f"{STATE}/pid", "w", encoding="utf-8") as f:
        f.write(str(os.getpid()))
    soul.publish("code", saved)
    soul.watch()
    soul.task(soul.keep("dock"))
    soul.task(soul.keep("circle"))
    soul.task(soul.keep("messages"))
    print("Soul is up on", os.environ["WAYLAND_DISPLAY"], flush=True)
    await soul.done.wait()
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

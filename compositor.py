"""Soul's compositor: asyncio is the only main loop, core.c talks to wlroots."""
import asyncio
import ctypes
import importlib
import json
import os
import signal
import sys
import traceback
from dataclasses import dataclass

import rules

STATE = os.environ["SOUL_STATE"]
EVENT = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_char_p, *[ctypes.c_int] * 5, ctypes.c_char_p)
core = ctypes.PyDLL(os.environ["SOUL_CORE"])     # PyDLL: calls are short, so keep the GIL


@dataclass(eq=False)
class Window:
    id: int
    title: str = ""
    app: str = ""
    x: int = 0
    y: int = 0
    w: int = 0
    h: int = 0
    before: tuple | None = None     # its place before it was maximized


class Soul:
    def __init__(self):
        self.windows, self.stack = {}, []       # stack: the focused window is last
        self.usable = (0, 0, 1280, 720)
        self.grab = None
        self.tasks = set()
        self.done = asyncio.Event()
        self.loop = asyncio.get_running_loop()
        self.callback = EVENT(self.event)       # kept, or C would call freed memory

    # -- the loop: wlroots hands over one fd, asyncio waits on it --
    def start(self):
        fd = core.soul_start(self.callback)
        if fd < 0:
            sys.exit("Soul could not start its display")
        self.loop.add_reader(fd, core.soul_dispatch)
        self.kick()

    def kick(self):
        """After a change made from Python: let wlroots draw and send it now."""
        self.loop.call_soon(core.soul_dispatch)

    def task(self, coro):
        task = self.loop.create_task(coro)
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)
        return task

    # -- events from the core --
    def event(self, name, wid, a, b, c, d, text):
        try:
            handler = getattr(self, "on_" + name.decode())
            return int(bool(handler(wid, a, b, c, d, (text or b"").decode("utf-8", "replace"))))
        except Exception:       # a broken rule must never take the desktop down
            traceback.print_exc()
            return 0

    def on_socket(self, wid, a, b, c, d, text):
        os.environ["WAYLAND_DISPLAY"] = text
        with open(f"{STATE}/display", "w", encoding="utf-8") as f:
            f.write(text)

    def on_usable(self, wid, *box):
        self.usable = box[:4]

    def on_output_gone(self, *_):
        self.done.set()         # the window on GNOME was closed

    def on_title(self, wid, a, b, c, d, text):
        self.windows.setdefault(wid, Window(wid)).title = text

    def on_map(self, wid, w, h, c, d, app):
        win = self.windows.setdefault(wid, Window(wid))
        win.app, win.w, win.h = app, w, h
        self.stack.append(win)
        rules.place(self, win)

    def on_unmap(self, wid, *_):
        win = self.windows.pop(wid, None)
        if win in self.stack:
            self.stack.remove(win)
        if self.stack:
            self.focus(self.stack[-1])

    def on_key(self, wid, mods, sym, *_):
        for (want, name), action in rules.KEYS.items():
            if mods & 0x4D == want and core.soul_keysym(name.encode()) == sym:
                action(self)
                return True
        return False

    def on_button(self, wid, x, y, code, mods, text):
        self.pointer = (x, y)
        return rules.button(self, self.windows.get(wid), code, mods)

    def on_move(self, wid, x, y, *_):
        self.pointer = (x, y)
        self.drag(self.windows[wid])

    def on_resize(self, wid, x, y, edges, *_):
        self.pointer = (x, y)
        self.drag(self.windows[wid], edges)

    def on_maximize(self, wid, *_):
        self.maximize(self.windows[wid])

    def on_drag(self, wid, x, y, *_):
        win, edges, (px, py), (wx, wy, ww, wh) = self.grab
        dx, dy = x - px, y - py
        if not edges:
            return self.move(win, wx + dx, wy + dy)
        # edges as in xdg-shell: 1 top, 2 bottom, 4 left, 8 right
        w = max(120, ww + (dx if edges & 8 else -dx if edges & 4 else 0))
        h = max(80, wh + (dy if edges & 2 else -dy if edges & 1 else 0))
        self.move(win, wx + ww - w if edges & 4 else wx, wy + wh - h if edges & 1 else wy)
        core.soul_size(win.id, w, h)

    def on_drop(self, *_):
        self.grab = None

    # -- what the rules and the agent may do --
    @property
    def focused(self):
        return self.stack[-1] if self.stack else None

    def box(self, win):
        box = (ctypes.c_int * 4)()
        core.soul_geometry(win.id, box)
        win.x, win.y, win.w, win.h = box
        return tuple(box)

    def move(self, win, x, y):
        win.x, win.y = x, y
        core.soul_move(win.id, x, y)

    def focus(self, win):
        self.stack.remove(win)
        self.stack.append(win)
        core.soul_focus(win.id)

    def close(self, win):
        core.soul_close(win.id)

    def maximize(self, win):
        if win.before:
            (x, y, w, h), win.before = win.before, None
        else:
            win.before = self.box(win)
            x, y, w, h = self.usable
        self.move(win, x, y)
        core.soul_maximize(win.id, bool(win.before))
        core.soul_size(win.id, w, h)

    def drag(self, win, edges=0):
        self.grab = (win, edges, self.pointer, self.box(win))
        core.soul_grab(win.id)

    def launch(self, command):
        async def run():
            process = await asyncio.create_subprocess_shell(command, start_new_session=True)
            await process.wait()
        self.task(run())

    # -- the agent's door: one JSON request per line, on a socket only this user can open --
    def ask(self, do, id=None, x=0, y=0, command=""):
        win = self.windows.get(id) or self.focused
        match do:
            case "windows":
                return [{"id": w.id, "app": w.app, "title": w.title, "box": self.box(w),
                         "focused": w is self.focused} for w in self.stack]
            case "launch":
                self.launch(command)
            case "click":
                core.soul_point(x, y)
                core.soul_button(rules.LEFT, 1)
                core.soul_button(rules.LEFT, 0)
            case "move" | "focus" | "close" | "maximize" if win:
                getattr(self, do)(win, *((x, y) if do == "move" else ()))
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
            print("agent:", line.decode("utf-8", "replace").strip(), flush=True)     # the log of what was asked
            self.kick()
            writer.write(json.dumps(answer, ensure_ascii=False).encode() + b"\n")
            await writer.drain()
        writer.close()

    async def watch_rules(self):
        seen = os.stat(rules.__file__).st_mtime_ns
        while True:
            await asyncio.sleep(0.5)
            stamp = os.stat(rules.__file__).st_mtime_ns
            if stamp != seen:
                seen = stamp
                try:
                    importlib.reload(rules)
                    print("rules loaded again", flush=True)
                except Exception:       # half-saved or broken: keep the desktop, say why
                    traceback.print_exc()

    async def keep_dock(self):
        env = os.environ | {"LD_PRELOAD": "libgtk4-layer-shell.so.0"}
        with open(f"{STATE}/dock.log", "ab") as log:
            while True:
                dock = await asyncio.create_subprocess_exec(
                    sys.executable, f"{os.environ['SOUL_HOME']}/dock.py", env=env, stdout=log, stderr=log)
                await dock.wait()
                await asyncio.sleep(0.5)


async def main():
    soul = Soul()
    soul.start()
    for sig in (signal.SIGTERM, signal.SIGINT):
        soul.loop.add_signal_handler(sig, soul.done.set)
    os.umask(0o077)
    server = await asyncio.start_unix_server(soul.serve, f"{STATE}/control.sock")
    bus = await asyncio.create_subprocess_exec(
        "dbus-update-activation-environment", "WAYLAND_DISPLAY", "XDG_CURRENT_DESKTOP")
    await bus.wait()
    with open(f"{STATE}/pid", "w", encoding="utf-8") as f:
        f.write(str(os.getpid()))
    soul.task(soul.watch_rules())
    soul.task(soul.keep_dock())
    print("Soul is up on", os.environ["WAYLAND_DISPLAY"], flush=True)
    await soul.done.wait()
    server.close()
    for task in list(soul.tasks):
        task.cancel()
    core.soul_stop()


asyncio.run(main())

"""The inspector: what Soul is doing right now, in plain words, and what is under the pointer. Super+I, or the circle.

The first line says if something is wrong. Clicks go through the panel. An agent gets the same numbers with
soul ask '{"do": "stats"}' and '{"do": "under"}'."""
import glob
import os

import cairo
import gi

gi.require_version("Gdk", "4.0")
gi.require_version("Gtk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Gtk4LayerShell as Layer, Pango  # noqa: E402

from apps import app_name, follow_code  # noqa: E402
from door import ask  # noqa: E402

CSS = """
window { background: #1f1f24; border: 2px solid; border-color: #5c5c66 #000000 #000000 #5c5c66; }
label { color: #ffffff; }
.verdict { font-weight: 700; padding: 7px 10px; background: #2e6b46; }
.verdict.look { background: #a35a00; }
.rows { padding: 6px 10px 8px 10px; }
.name { font-weight: 700; }
.note { color: #a9a9b4; font-size: 11px; margin-bottom: 4px; }
"""
WIDTH = 380
PARTS = {"soul-dock": "the dock", "soul-menubar": "the menu bar", "soul-title": "Soul's title bar",
         "soul-circle": "the circle", "soul-desk": "the backdrop"}
ROWS = (("frames", "Pictures"), ("draw", "Drawing"), ("changed", "Changed"), ("pause", "Longest pause"),
        ("soul", "Soul"), ("parts", "Its parts"), ("x11", "XWayland"), ("who", "Who draws"),
        ("under", "Under the pointer"))
TICK = os.sysconf("SC_CLK_TCK")


def read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:         # it ended
        return ""


def cpu(pid):
    """Seconds of processor time it has used."""
    after = read(f"/proc/{pid}/stat").rpartition(") ")[2].split()
    return (int(after[11]) + int(after[12])) / TICK if after else 0


def memory(pid):
    """MB of its own; what it shares with other programs does not count."""
    line = next((x for x in read(f"/proc/{pid}/status").splitlines() if x.startswith("RssAnon")), "RssAnon: 0")
    return int(line.split()[1]) / 1024


def command(pid):
    return read(f"/proc/{pid}/cmdline").split("\0")


def our_processes():
    """(Soul, [its parts], [its Xwayland])"""
    soul = int(read(f"{os.environ['SOUL_STATE']}/pid") or 0)
    parts, x11 = [], []
    for path in glob.glob("/proc/[0-9]*/stat"):
        pid, after = path.split("/")[2], read(path).rpartition(") ")[2].split()
        if not after:
            continue
        if int(after[1]) == soul and any(x.startswith(os.environ["SOUL_HOME"]) for x in command(pid)[1:2]):
            parts.append(pid)
        elif read(f"/proc/{pid}/comm") == "Xwayland\n" and os.environ.get("DISPLAY") in command(pid)[1:2]:
            x11.append(pid)
    return soul, parts, x11


def verdict(now, percent):
    """(is something wrong, one line of plain words)"""
    busiest = max(now["windows"], key=lambda w: w["rate"], default=None)
    why = f" {app_name(busiest['app'])} asks for most." if busiest and busiest["rate"] >= 5 else ""
    if now["slow"]:
        return True, f"Drawing is too slow: {now['slow']} of {now['frames']} pictures came late.{why}"
    if now["pause_ms"] > 100:
        return True, f"Soul stood still for {now['pause_ms']:.0f} ms: you may feel that."
    if percent > 60:
        return True, f"Soul keeps the processor busy ({percent:.0f} %).{why}"
    if now["frames"] > 20:
        return False, "All is well. Much is moving."
    return False, "All is well."


class Inspector:
    def __init__(self, app):
        self.win = Gtk.Window(application=app)
        Layer.init_for_window(self.win)
        Layer.set_namespace(self.win, "soul-inspector")
        Layer.set_layer(self.win, Layer.Layer.OVERLAY)
        for edge in (Layer.Edge.TOP, Layer.Edge.LEFT):
            Layer.set_anchor(self.win, edge, True)
            Layer.set_margin(self.win, edge, 14)
        self.win.connect("map", lambda w: w.get_surface().set_input_region(cairo.Region()))     # clicks go through
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.verdict = Gtk.Label(xalign=0, wrap=True, max_width_chars=36, css_classes=["verdict"])
        box.append(self.verdict)
        grid = Gtk.Grid(column_spacing=12, css_classes=["rows"])
        self.values, self.notes = {}, {}
        for n, (key, name) in enumerate(ROWS):
            grid.attach(Gtk.Label(label=name, xalign=0, css_classes=["name"]), 0, 2 * n, 1, 1)
            self.values[key] = Gtk.Label(xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END, max_width_chars=30)
            self.notes[key] = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END, max_width_chars=56,
                                        css_classes=["note"])
            grid.attach(self.values[key], 1, 2 * n, 1, 1)
            grid.attach(self.notes[key], 0, 2 * n + 1, 2, 1)
        box.append(grid)
        box.set_size_request(WIDTH, -1)
        self.win.set_child(box)
        self.last, self.used, self.rates = None, {}, {}
        self.count()
        self.point()
        self.win.present()
        GLib.timeout_add(1000, self.count)
        GLib.timeout_add(250, self.point)

    def show(self, key, value, note):
        """Only what changed: a panel that is drawn without need would disturb what it measures."""
        for label, text in ((self.values[key], value), (self.notes[key], note)):
            if label.get_text() != text:
                label.set_text(text)

    def load(self, pids, seconds):
        """(percent of one processor, MB) of these processes together"""
        percent = 0
        for pid in pids:
            now = cpu(pid)
            percent += 100 * (now - self.used.get(pid, now)) / seconds
            self.used[pid] = now
        return percent, sum(memory(pid) for pid in pids)

    def count(self):
        now = ask("stats")
        last, self.last = self.last or now, dict(now)
        seconds = max(now["time"] - last["time"], 0.001)
        for key in ("frames", "slow", "pixels", "draw_ms"):
            now[key] -= last[key]
        before = {w["id"]: w["updates"] for w in last["windows"]}
        for w in now["windows"]:
            w["rate"] = (w["updates"] - before.get(w["id"], w["updates"])) / seconds
        self.windows = {w["id"]: w for w in now["windows"]}
        soul, parts, x11 = our_processes()
        percent, mb = self.load([soul], seconds)
        bad, words = verdict(now, percent)
        self.verdict.set_text(words)
        (self.verdict.add_css_class if bad else self.verdict.remove_css_class)("look")

        frames = now["frames"]
        self.show("frames", f"{frames / seconds:.0f} per second",
                  "drawn only when something changed; this panel itself makes one")
        each = now["draw_ms"] / frames if frames else 0
        self.show("draw", f"{each:.1f} ms each, longest {now['worst_ms']:.1f} ms",
                  "by the processor; under 16 ms is smooth" if now["software"]
                  else "by the graphics card; this is the time to hand it over")
        screen = sum(w * h for _, _, w, h in now["screens"]) or 1
        self.show("changed", f"{100 * now['pixels'] / max(frames, 1) / screen:.1f} % of the screen",
                  "in each picture; less is cheaper, above all over RDP")
        self.show("pause", f"{now['pause_ms']:.0f} ms",
                  "the longest time Soul could not react; over 100 ms you feel it")
        self.show("soul", f"{percent:.0f} % processor, {mb:.0f} MB",
                  "windows, keys and drawing; 100 % is one whole core")
        percent, mb = self.load(parts, seconds)
        self.show("parts", f"{percent:.0f} % processor, {mb:.0f} MB", "dock, menu bar, circle, messages and this panel")
        percent, mb = self.load(x11, seconds)
        self.show("x11", f"{percent:.0f} % processor, {mb:.0f} MB" if x11 else "not there",
                  "translates for older (X11) programs")
        busy = sorted((w for w in now["windows"] if w["rate"] >= 0.5), key=lambda w: -w["rate"])[:3]
        self.show("who", ", ".join(f"{app_name(w['app'])} {w['rate']:.0f}/s" for w in busy) or "nobody",
                  "windows with something new to show, times per second")
        return True

    def point(self):
        at = ask("under")
        w = self.windows.get(at["window"])
        if w:
            x, y, wide, high = at["box"]
            self.show("under", f"{app_name(w['app'])}, {'X11' if w['x11'] else 'Wayland'}",
                      f"window {w['id']}, {wide}×{high} at {x},{y}, process {w['pid']}, {memory(w['pid']):.0f} MB")
        else:
            self.show("under", PARTS.get(at["part"], at["part"] or "nothing"), f"pointer at {at['x']},{at['y']}")
        return True


def activate(app):
    css = Gtk.CssProvider()
    css.load_from_string(CSS)
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_USER)
    app.inspector = Inspector(app)
    follow_code(app, __file__)


app = Gtk.Application(application_id="org.soul.Inspector", flags=Gio.ApplicationFlags.NON_UNIQUE)
app.connect("activate", activate)
app.run()

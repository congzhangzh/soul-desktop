"""The circle: always on top, over full screen windows too, like AssistiveTouch on an iPhone.
Click it for the menu; drag it anywhere, and it goes to the nearest side."""
import json
import os
import sys

import gi

gi.require_version("Gdk", "4.0")
gi.require_version("Gtk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
from gi.repository import Gdk, Gio, Gtk, Gtk4LayerShell as Layer, Pango  # noqa: E402

from apps import follow_code, new_version_waits, row  # noqa: E402
from door import ask  # noqa: E402
from theme import THEMES, wear  # noqa: E402

SIZE, WIDTH, GAP, TOP = 44, 230, 14, 52      # TOP: under a maximized window's own buttons, not on them
CSS = f"""
window {{ background: transparent; }}
.circle {{
  min-width: {SIZE - 4}px; min-height: {SIZE - 4}px; border-radius: {SIZE}px; opacity: 0.5;
  border: 2px solid; border-color: #dcdce2 #5c5c66 #5c5c66 #dcdce2;
  background: radial-gradient(circle at 35% 30%, #cdcdd6, #6d6d78);
}}
.circle:hover {{ opacity: 1; }}
.menu {{ background: #b4b4bc; border: 2px solid; border-color: #dcdce2 #5c5c66 #5c5c66 #dcdce2; }}
.menu label {{ color: #1f1f24; }}
.menu .head {{ background: #1f1f24; color: #ffffff; font-weight: 700; padding: 6px 10px; }}
.menu button {{ background: none; border: none; border-radius: 0; box-shadow: none; padding: 7px 10px; min-height: 0; }}
.menu button:focus {{ background: #1f1f24; outline: none; }}
.menu button:focus label {{ color: #ffffff; }}
.menu .line {{ padding: 7px 10px; }}
.menu .choice {{ padding-left: 10px; padding-right: 22px; }}
.menu .choice button {{ padding: 7px 0; min-width: 34px; }}
.menu .choice button.now {{ background: #7c7c86; }}
.menu .choice button.now label {{ color: #ffffff; }}
.menu.tight button, .menu.tight .choice button, .menu.tight .head, .menu.tight .line {{
  padding-top: 1px; padding-bottom: 1px; }}
.menu .note {{ font-size: 85%; }}
.menu separator {{ background: #7c7c86; min-height: 1px; }}
"""
E = Layer.Edge


def overlay(app, edges):
    win = Gtk.Window(application=app)
    Layer.init_for_window(win)
    Layer.set_namespace(win, "soul-circle")
    Layer.set_layer(win, Layer.Layer.OVERLAY)
    for edge in edges:
        Layer.set_anchor(win, edge, True)
    return win


class Circle:
    def __init__(self, app):
        self.app, self.menu, self.doctor = app, None, None
        self.right, self.top = GAP, TOP
        self.win = overlay(app, (E.RIGHT, E.TOP))
        dot = Gtk.Box(css_classes=["circle"])
        self.win.set_child(dot)
        drag = Gtk.GestureDrag()
        drag.connect("drag-begin", self.pressed)
        drag.connect("drag-update", self.dragged)
        drag.connect("drag-end", self.dropped)
        dot.add_controller(drag)
        self.place()
        self.win.present()
        self.asked = Gio.File.new_for_path(f"{os.environ['SOUL_STATE']}/circle")
        self.watch = self.asked.monitor_file(Gio.FileMonitorFlags.WATCH_MOVES)
        self.watch.connect("changed", self.by_key)
        self.seen = self.count()
        Gtk.Settings.get_default().connect("notify::gtk-xft-dpi", lambda *_: self.menu and self.fit())  # larger words

    def count(self):
        return self.asked.load_contents()[1] if self.asked.query_exists() else b""

    def by_key(self, *_):
        """Ctrl+Alt+0: one change can come as two events, so the number in the file decides."""
        if self.count() != self.seen:
            self.seen = self.count()
            self.room = ask("usable")[2:]
            self.open()

    def place(self):
        Layer.set_margin(self.win, E.RIGHT, self.right)
        Layer.set_margin(self.win, E.TOP, self.top)

    def pressed(self, *_):
        self.start, self.moved = (self.right, self.top), False
        self.room = ask("usable")[2:]

    def dragged(self, _, dx, dy):
        # Soul keeps the surface's place of the press while the button is down, so dx, dy are the whole way
        if self.moved or abs(dx) + abs(dy) > 8:
            self.moved = True
            self.right = min(max(0, self.start[0] - int(dx)), self.room[0] - SIZE)
            self.top = min(max(0, self.start[1] + int(dy)), self.room[1] - SIZE)
            self.place()

    def dropped(self, *_):
        if self.moved:
            self.right = GAP if self.right < (self.room[0] - SIZE) / 2 else self.room[0] - SIZE - GAP
            self.place()
        else:
            self.open()

    def close(self):
        if self.menu:
            self.menu.destroy()
            self.menu = None
        if self.doctor:         # it may hang: nobody waits for it
            self.doctor.force_exit()
            self.doctor = None

    def open(self):
        """The menu's window fills the screen, so a click beside the menu closes it."""
        if self.menu:       # a double click: one menu is enough, a second would stay for good
            return self.close()
        self.menu = overlay(self.app, (E.TOP, E.BOTTOM, E.LEFT, E.RIGHT))
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["menu"])
        hold = Gtk.ScrolledWindow(      # what is too much for the screen, scrolls
            child=box, hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True,
            propagate_natural_width=True, max_content_height=self.room[1])
        if self.right > self.room[0] / 2:       # the circle is on the left: open to the right
            hold.props.halign, hold.props.margin_start = Gtk.Align.START, self.room[0] - self.right - SIZE
        else:
            hold.props.halign, hold.props.margin_end = Gtk.Align.END, self.right
        box.set_size_request(WIDTH, -1)

        def text(words, **more):
            return Gtk.Label(label=words, xalign=0, ellipsize=Pango.EllipsizeMode.END, max_width_chars=30, **more)

        def item(words, do, **what):
            button = row(text(words))
            button.connect("clicked", lambda _: (self.close(), ask(do, **what)))
            box.append(button)

        def head(words):
            box.append(text(words, css_classes=["head"]))

        def choice(words, key, options):
            """A row of small buttons; the menu stays open, to try them."""
            line, buttons = Gtk.Box(css_classes=["choice"]), {}
            line.append(Gtk.Label(label=words, xalign=0, hexpand=True))

            def show(now):
                for value, button in buttons.items():
                    button.set_css_classes(["now"] if value == now[key] else [])

            for value, sign in options:
                buttons[value] = button = row(Gtk.Label(label=sign), tooltip_text=value.capitalize())
                button.connect("clicked", lambda _, value=value: show(ask("dock", **{key: value})))
                line.append(button)
            show(ask("dock"))
            box.append(line)

        def themes(_):
            """The list of them in the menu's place; it stays open, to look at one after the other."""
            while old := box.get_first_child():
                box.remove(old)
            head("Theme")
            names, looks = {}, Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            box.append(Gtk.ScrolledWindow(      # it scrolls with larger text on a low screen
                child=looks, hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True,
                max_content_height=self.room[1] - 44))

            def show(now):
                for key, name in names.items():
                    name.set_label(f"{'●' if key == now['theme'] else '○'}  {THEMES[key]['name']}")

            for key, look in THEMES.items():
                if "line" in look:
                    looks.append(Gtk.Separator())
                names[key] = text("")
                button = row(names[key])
                button.connect("clicked", lambda _, key=key: show(ask("dock", theme=key)))
                looks.append(button)
            now = ask("dock")
            show(now)
            place()
            names[now["theme"]].get_parent().grab_focus()

        def well(_):
            """What the doctor says, in the menu's place, as it comes. A click copies a command, and nothing runs."""
            while old := box.get_first_child():
                box.remove(old)
            head("Is all well?")
            waits, looks = text("Looking…", css_classes=["line"]), []
            box.append(waits)
            place()
            self.menu.grab_focus()
            self.doctor = doctor = Gio.Subprocess.new(
                [sys.executable, f"{os.environ['SOUL_HOME']}/doctor.py", "--json"],
                Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE)
            lines = Gio.DataInputStream.new(doctor.get_stdout_pipe())

            def line(name, ok, words, command, then):
                if ok:
                    good = text(f"✓  {name}: ok", css_classes=["line"], tooltip_text=words)
                    box.insert_child_after(good, waits.get_prev_sibling())
                    return
                part = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
                note = Gtk.Label(label="\n".join([words] if command else [words, *then]), xalign=0, wrap=True,
                                 max_width_chars=34, margin_start=18, css_classes=["note"])
                part.append(text(f"!  {name}: look"))
                part.append(note)
                if command:
                    part.append(hint := Gtk.Label(label="click: copy the repair", xalign=0, margin_start=18,
                                                  css_classes=["note"]))
                    part = row(part, tooltip_text=command)

                    def copy(button):
                        button.get_clipboard().set(command)
                        hint.set_visible(False)
                        note.set_label(", ".join(["copied: paste it in a terminal", *then]))
                        place()

                    part.connect("clicked", copy)
                else:
                    part.add_css_class("line")
                box.insert_child_after(part, looks[-1] if looks else box.get_first_child())
                looks.append(part)

            def came(_, result):
                words = lines.read_line_finish_utf8(result)[0]
                if self.doctor is not doctor:       # the menu is closed
                    return
                if words is None:
                    waits.set_label("It gave no answer.")
                    waits.set_visible(waits.get_prev_sibling() == box.get_first_child())
                else:
                    line(**json.loads(words))
                    lines.read_line_async(0, None, came)
                place()
                if isinstance(self.menu.get_focus(), Gtk.Button):
                    return
                if first := next((part for part in looks if isinstance(part, Gtk.Button)), None):
                    first.grab_focus()

            lines.read_line_async(0, None, came)

        def high():
            wide = max(WIDTH, box.measure(Gtk.Orientation.HORIZONTAL, -1).natural)
            return box.measure(Gtk.Orientation.VERTICAL, wide).natural

        def place():
            """Below the circle when that is high on the screen, else above it; always all of it on the screen."""
            tall = min(self.room[1], high())
            y = self.top + SIZE + 6 if self.top < self.room[1] / 2 else self.top - 6 - tall
            hold.props.valign, hold.props.margin_top = Gtk.Align.START, max(0, min(y, self.room[1] - tall))

        def settle():
            """Show it when its place is sure. A new style counts from the next frame on: measured sooner, the menu
            would open too high, and jump."""
            box.remove_css_class("tight")
            hold.set_opacity(0)
            frames = 0

            def frame(*_):
                nonlocal frames
                frames += hold.get_height() > 0
                if frames == 2 and high() > self.room[1]:       # a low window, or large text
                    box.add_css_class("tight")
                if frames == 3:
                    place()
                    hold.set_opacity(1)
                return frames < 3

            self.menu.add_tick_callback(frame)

        self.fit = settle
        host = ask("host")
        head("Soul")
        app = next((w for w in ask("windows") if w["focused"] and w["mode"] == "fullscreen"), None)
        if app:                                 # it covers the menu bar, so its way out is here
            item(f"Leave full screen: {app['title'] or app['app']}", "fullscreen", id=app["id"])
            box.append(Gtk.Separator())
        if host:                                # Soul is a window on another desktop
            item("Minimize", "host", command="minimize")
            item("Back to normal size" if host == "maximized" else "Maximize", "host", command="maximize")
            item("Leave full screen" if host == "fullscreen" else "Full screen", "host", command="fullscreen")
            item("Give the keys back" if ask("state")["grab"] else "Take all keys (Super too)", "grab")
            item("Quit Soul", "host", command="close")
            box.append(Gtk.Separator())
        choice("Dock icons", "size", (("small", "S"), ("medium", "M"), ("large", "L")))
        choice("Dock at", "side", (("left", "←"), ("bottom", "↓"), ("right", "→")))
        choice("Look", "light", (("light", "☀"), ("dark", "☾")))
        choice("Night vision", "night", (("off", "○"), ("on", "●")))
        choice("Text", "text", (("small", "S"), ("medium", "M"), ("large", "L")))
        look = row(text(f"Theme: {THEMES[ask('dock')['theme']]['name']}  ▸"))
        look.connect("clicked", themes)
        box.append(look)
        box.append(Gtk.Separator())
        item("Close the inspector" if ask("state")["inspect"] else "Inspect    Super+I", "inspect")
        look = row(text("Is all well?  ▸"))
        look.connect("clicked", well)
        box.append(look)
        item("Load Soul's new code    Super+R" if new_version_waits() else "Reload Soul's code    Super+R", "reload")
        item("A Soul inside this one", "nest")
        box.append(Gtk.Separator())
        hide = row(text("Hide the circle" if self.win.get_visible() else "Show the circle"),
                   tooltip_text="Ctrl+Alt+0 opens this menu either way")
        hide.connect("clicked", lambda _: (self.close(), self.win.set_visible(not self.win.get_visible())))
        box.append(hide)
        self.menu.set_child(hold)
        settle()
        outside = Gtk.GestureClick()
        outside.connect("released", lambda _, n, x, y: self.menu and self.menu.pick(x, y, 0) in (None, self.menu)
                        and self.close())
        self.menu.add_controller(outside)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", lambda _, key, *more: key == Gdk.KEY_Escape and (self.close() or True))
        self.menu.add_controller(keys)
        Layer.set_keyboard_mode(self.menu, Layer.KeyboardMode.EXCLUSIVE)     # arrows, Enter, Escape
        self.menu.present()
        first = box.get_first_child().get_next_sibling()            # the row under the heading
        if not first.grab_focus():                                  # words with small buttons
            first.get_first_child().get_next_sibling().grab_focus()


def activate(app):
    wear(CSS)
    app.circle = Circle(app)
    follow_code(app, __file__)


app = Gtk.Application(application_id="org.soul.Circle", flags=Gio.ApplicationFlags.NON_UNIQUE)
app.connect("activate", activate)
app.run()

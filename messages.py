"""The messages (notifications) of all apps, as on a Mac: a new one shows by itself at the upper right for a few
seconds; a click on the clock opens them all on the right side. They live in memory only, until Soul ends."""
import json
import os
import time

import gi

gi.require_version("Gdk", "4.0")
gi.require_version("Gtk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Gtk4LayerShell as Layer, Pango  # noqa: E402

from apps import app_icon, app_id, app_name, follow_code  # noqa: E402
from door import ask  # noqa: E402

WIDTH, SECONDS, KEPT, BANNERS = 340, 5, 50, 3
BESIDE = 72             # the banners stand left of the circle, not on it
EXPIRED, DISMISSED, CLOSED = 1, 2, 3
STATE = os.environ["SOUL_STATE"]
E = Layer.Edge
CSS = """
window { background: transparent; }
.panel { background: #8d8d98; border: 2px solid; border-color: #dcdce2 #5c5c66 #5c5c66 #dcdce2; }
.panel .head { background: #1f1f24; padding: 4px 4px 4px 10px; }
.panel .head label { color: #ffffff; font-weight: 700; }
.panel .none { color: #1f1f24; padding: 24px; }
.card { background: #b4b4bc; border: 2px solid; border-color: #dcdce2 #5c5c66 #5c5c66 #dcdce2; padding: 8px; }
.card label { color: #1f1f24; }
.card .from { font-size: 11px; }
.card .title { font-weight: 700; }
button { min-height: 0; min-width: 0; padding: 3px 9px; border-radius: 0; box-shadow: none; border: 2px solid;
  border-color: #dcdce2 #5c5c66 #5c5c66 #dcdce2; background: linear-gradient(135deg, #b9b9c2, #85858f); }
button label { color: #1f1f24; font-weight: 400; }
button:hover { background: linear-gradient(135deg, #cdcdd6, #9a9aa5); }
"""
NAME, PATH = "org.freedesktop.Notifications", "/org/freedesktop/Notifications"
DOOR = """<node><interface name="org.freedesktop.Notifications">
<method name="Notify"><arg type="s" direction="in"/><arg type="u" direction="in"/><arg type="s" direction="in"/>
  <arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="as" direction="in"/>
  <arg type="a{sv}" direction="in"/><arg type="i" direction="in"/><arg type="u" direction="out"/></method>
<method name="CloseNotification"><arg type="u" direction="in"/></method>
<method name="GetCapabilities"><arg type="as" direction="out"/></method>
<method name="GetServerInformation"><arg type="s" direction="out"/><arg type="s" direction="out"/>
  <arg type="s" direction="out"/><arg type="s" direction="out"/></method>
<signal name="NotificationClosed"><arg type="u"/><arg type="u"/></signal>
<signal name="ActionInvoked"><arg type="u"/><arg type="s"/></signal>
</interface></node>"""


def overlay(app, edges):
    win = Gtk.Window(application=app)
    Layer.init_for_window(win)
    Layer.set_namespace(win, "soul-messages")
    Layer.set_layer(win, Layer.Layer.OVERLAY)
    for edge in edges:
        Layer.set_anchor(win, edge, True)
    return win


def column(**more):
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL, **more)


def picture(name, app):
    """The message's own icon (a file or a name), else its app's."""
    path = name.removeprefix("file://")
    if path.startswith("/"):
        return Gio.FileIcon.new(Gio.File.new_for_path(path))
    return Gio.ThemedIcon.new(name) if name else app_icon(app)


class Messages:
    def __init__(self, app):
        self.app, self.panel, self.last, self.unread = app, None, 0, 0
        self.kept, self.shown = {}, []      # every message by its number; the numbers that are banners now
        self.banner = overlay(app, (E.TOP, E.RIGHT))
        Layer.set_margin(self.banner, E.TOP, 10)
        Layer.set_margin(self.banner, E.RIGHT, BESIDE)
        self.count()
        self.asked = Gio.File.new_for_path(f"{STATE}/messages")
        self.watch = self.asked.monitor_file(Gio.FileMonitorFlags.WATCH_MOVES)
        self.said = Gio.File.new_for_path(f"{STATE}/say").monitor_file(Gio.FileMonitorFlags.WATCH_MOVES)
        self.said.connect("changed", self.say)
        self.spoken = self.own = 0      # its last message, and the number that has here
        self.watch.connect("changed", self.by_click)
        self.seen = self.number()
        self.bus = None
        Gio.bus_own_name(Gio.BusType.SESSION, NAME, Gio.BusNameOwnerFlags.NONE, self.connected, None,
                         lambda *_: print("another program shows the messages", flush=True))

    # -- the apps' side: the freedesktop protocol --
    def connected(self, bus, name):
        self.bus = bus
        bus.register_object(PATH, Gio.DBusNodeInfo.new_for_xml(DOOR).interfaces[0], self.called, None, None)

    def called(self, bus, sender, path, interface, method, args, answer):
        result = None
        if method == "Notify":
            result = GLib.Variant("(u)", (self.add(*args.unpack()),))
        elif method == "CloseNotification":
            self.remove(args.unpack()[0], CLOSED)
        elif method == "GetCapabilities":
            result = GLib.Variant("(as)", (["body", "actions", "persistence"],))
        elif method == "GetServerInformation":
            result = GLib.Variant("(ssss)", ("Soul", "Soul", "1", "1.2"))
        answer.return_value(result)

    def signal(self, name, kinds, *values):
        self.bus.emit_signal(None, PATH, NAME, name, GLib.Variant(kinds, values))

    def say(self, *_):
        """Soul itself has something to say; it takes the place of what it said before."""
        with open(f"{STATE}/say", encoding="utf-8") as f:
            number, title, body, passing = json.load(f)
        if number != self.spoken:       # one change of the file can be told twice
            self.spoken = number
            self.own = self.add("Soul", self.own, "", title, body, [], {"transient": passing}, -1)

    def add(self, app, replaces, icon, title, body, actions, hints, wait):
        number = replaces if replaces in self.kept else self.last + 1
        self.last = max(self.last, number)
        self.kept.pop(number, None)
        self.kept[number] = {
            "app": hints.get("desktop-entry") or app, "from": app, "icon": icon or hints.get("image-path", ""),
            "title": title, "body": body, "time": time.strftime("%H:%M"), "transient": hints.get("transient", False),
            "actions": list(zip(actions[::2], actions[1::2], strict=False))}
        while len(self.kept) > KEPT:
            self.remove(next(iter(self.kept)), EXPIRED)
        if not self.panel:
            self.unread = min(self.unread + 1, len(self.kept))
            self.shown = [*(n for n in self.shown if n != number), number][-BANNERS:]
            if hints.get("urgency") != 2:       # an urgent one stays until it is clicked
                GLib.timeout_add(min(wait, 10000) if wait > 0 else SECONDS * 1000, self.fade, number, self.kept[number])
        self.draw()
        return number

    # -- what happens to one --
    def fade(self, number, message):
        if self.kept.get(number) is message:    # not replaced by a newer text since
            self.shown = [n for n in self.shown if n != number]
            if message["transient"]:
                self.remove(number, EXPIRED)
            self.draw()

    def remove(self, number, why):
        if self.kept.pop(number, None):
            self.shown = [n for n in self.shown if n != number]
            self.unread = min(self.unread, len(self.kept))
            self.signal("NotificationClosed", "(uu)", number, why)
            self.draw()

    def choose(self, number, action):
        """A click: tell the app, and bring its window to the front."""
        message = self.kept[number]
        if action in dict(message["actions"]):
            self.signal("ActionInvoked", "(us)", number, action)
        mine = [w for w in ask("windows") if app_id(w["app"]).lower() == app_id(message["app"]).lower()]
        if mine:
            ask("focus", id=mine[-1]["id"])
        self.remove(number, DISMISSED)
        self.close()

    # -- what is on the screen --
    def card(self, number):
        message = self.kept[number]

        def text(words, css, lines=1):
            return Gtk.Label(label=words, xalign=0, css_classes=[css], wrap=lines > 1, lines=lines, hexpand=True,
                             wrap_mode=Pango.WrapMode.WORD_CHAR, ellipsize=Pango.EllipsizeMode.END, max_width_chars=30)

        card = Gtk.Box(css_classes=["card"], spacing=10)
        card.set_size_request(WIDTH, -1)
        card.append(Gtk.Image(gicon=picture(message["icon"], message["app"]), pixel_size=32, valign=Gtk.Align.START))
        words = column(spacing=2)
        source = app_name(message["app"]) if message["app"] else "App"
        words.append(text(f"{source}  ·  {message['time']}", "from"))
        words.append(text(message["title"], "title", 2))
        if message["body"]:
            words.append(text(message["body"], "body", 4))
        buttons = [(key, name) for key, name in message["actions"] if key != "default"]
        if buttons:
            row = Gtk.Box(spacing=6, margin_top=6)
            for key, name in buttons:
                button = Gtk.Button(label=name)
                button.connect("clicked", lambda _, key=key: self.choose(number, key))
                row.append(button)
            words.append(row)
        click = Gtk.GestureClick()
        click.connect("released", lambda *_: number in self.kept and self.choose(number, "default"))
        words.add_controller(click)
        card.append(words)
        close = Gtk.Button(label="×", tooltip_text="Remove", valign=Gtk.Align.START)
        close.connect("clicked", lambda _: self.remove(number, DISMISSED))
        card.append(close)
        return card

    def draw(self):
        self.count()
        if self.panel:
            self.fill()
        cards = column(spacing=6)
        for number in reversed(self.shown):
            cards.append(self.card(number))
        self.banner.set_child(cards)
        self.banner.set_default_size(1, 1)      # it shrinks again when a card goes
        self.banner.set_visible(bool(self.shown))

    def count(self):
        """The number the clock shows."""
        with open(f"{STATE}/unread.new", "w", encoding="utf-8") as f:
            f.write(str(self.unread))
        os.replace(f"{STATE}/unread.new", f"{STATE}/unread")

    def number(self):
        return self.asked.load_contents()[1] if self.asked.query_exists() else b""

    def by_click(self, *_):
        if self.number() != self.seen:      # one change can come as two events
            self.seen = self.number()
            self.close() if self.panel else self.open()

    def open(self):
        """The panel's window fills the screen, so a click beside the panel closes it."""
        self.unread, self.shown = 0, []
        self.panel = overlay(self.app, (E.TOP, E.BOTTOM, E.LEFT, E.RIGHT))
        side = column(css_classes=["panel"], halign=Gtk.Align.END)
        head = Gtk.Box(css_classes=["head"])
        head.append(Gtk.Label(label="Messages", xalign=0, hexpand=True))
        clear = Gtk.Button(label="Clear all")
        clear.connect("clicked", lambda _: [self.remove(number, DISMISSED) for number in list(self.kept)])
        head.append(clear)
        side.append(head)
        self.list = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.list.set_size_request(WIDTH + 8, -1)
        side.append(self.list)
        self.panel.set_child(side)
        beside = Gtk.GestureClick()
        beside.connect("released", lambda _, n, x, y: self.panel and self.panel.pick(x, y, 0) in (None, self.panel)
                       and self.close())
        self.panel.add_controller(beside)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", lambda _, key, *more: key == Gdk.KEY_Escape and (self.close() or True))
        self.panel.add_controller(keys)
        Layer.set_keyboard_mode(self.panel, Layer.KeyboardMode.EXCLUSIVE)
        self.draw()
        self.panel.present()

    def fill(self):
        cards = column(spacing=4, margin_top=4, margin_start=4, margin_end=4)
        for number in reversed(self.kept):
            cards.append(self.card(number))
        if not self.kept:
            cards.append(Gtk.Label(label="No messages", css_classes=["none"]))
        self.list.set_child(cards)

    def close(self):
        if self.panel:
            self.panel.destroy()
            self.panel = None


def activate(app):
    css = Gtk.CssProvider()
    css.load_from_string(CSS)
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_USER)
    app.hold()
    app.messages = Messages(app)
    follow_code(app, __file__)


app = Gtk.Application(application_id="org.soul.Messages", flags=Gio.ApplicationFlags.NON_UNIQUE)
app.connect("activate", activate)
app.run()

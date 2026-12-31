"""The bar at the top, as on a Mac: Soul's menu, the active app's, and the clock.

The compositor writes the active window to the file "focus"; the bar watches it."""
import json
import os
import time

from gi.repository import Gio, GLib, Gtk, Gtk4LayerShell as Layer, Pango

from apps import DesktopAppInfo, app_info, app_name, new_version_waits, row
from door import ask
from drawing import COLUMNS, LAYOUTS, SIGN, layout_picture

BOOLEAN = GLib.VariantType.new("b")
SOULS_OWN = "close", "minimize", "maximize", "fullscreen", "leave-fullscreen"      # its rows, for every window
CSS = """
.menubar { background: linear-gradient(180deg, #d4d4da, #b4b4bc); color: #1f1f24; border-bottom: 1px solid #5c5c66;
  min-height: 27px; }
.menubar button { background: none; border: none; border-radius: 0; box-shadow: none; padding: 0 10px; margin: 0;
  min-height: 0; color: #1f1f24; font-weight: 400; }
.menubar .app button { font-weight: 700; }
.menubar button:hover, .menubar button:checked { background: #1f1f24; color: #ffffff; }
.menubar .clock { padding: 0 12px; }
.menubar .recording button { padding: 0 8px; }
popover.menu > contents { background: #b4b4bc; border: 2px solid; border-color: #dcdce2 #5c5c66 #5c5c66 #dcdce2;
  border-radius: 0; box-shadow: none; padding: 0; margin: 0; }
popover.menu button { background: none; border: none; border-radius: 0; box-shadow: none; padding: 6px 12px;
  min-height: 0; }
popover.menu button label { color: #1f1f24; font-weight: 400; }
popover.menu button:hover { background: none; }
popover.menu button:focus { background: #1f1f24; outline: none; }
popover.menu button:focus label { color: #ffffff; }
popover.menu separator { background: #7c7c86; min-height: 1px; }
popover.menu .layouts { padding: 4px; }
popover.menu .layouts button { padding: 6px 7px; color: #1f1f24; }
popover.menu .layouts button:focus { color: #ffffff; }
"""


def layouts(choose):
    """The small pictures of the menu over the green button; choose(name)."""
    grid = Gtk.Grid(css_classes=["layouts"], halign=Gtk.Align.CENTER)

    def draw(area, c, w, h, name):
        colour = area.get_color()
        layout_picture(c, name, 0, 0, w, h, sum(int(part * 255) << shift for part, shift in (
            (colour.red, 16), (colour.green, 8), (colour.blue, 0))))

    for i, name in enumerate(LAYOUTS):
        area = Gtk.DrawingArea(content_width=36, content_height=26)
        area.set_draw_func(draw, name)
        button = row(area, tooltip_text=name)
        button.connect("clicked", lambda _, name=name: choose(name))
        button.connect("state-flags-changed", lambda button, _: button.get_child().queue_draw())
        grid.attach(button, i % COLUMNS, i // COLUMNS, 1, 1)
    return grid


def popover(rows, layouts_for=None, side=Gtk.Align.START):
    """[(words, call, details)]: call is a word for the compositor's door, a function, or more rows, which come in the
    menu's place; None in a row's place is a line. layouts_for: the window that gets the small pictures of the layouts
    below the rows. side: END for a button at the right edge of the screen."""
    pop = Gtk.Popover(has_arrow=False, halign=side, css_classes=["menu"])

    def chosen(_, call, details):
        if isinstance(call, list):
            pop.set_child(Gtk.ScrolledWindow(child=page(call), hscrollbar_policy=Gtk.PolicyType.NEVER,
                                             propagate_natural_height=True, max_content_height=ask("usable")[3] - 80))
            pop.child_focus(Gtk.DirectionType.TAB_FORWARD)
            return
        pop.popdown()
        call(**details) if callable(call) else ask(call, **details)

    def page(rows):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        for line in rows:
            if not line:
                box.append(Gtk.Separator())
                continue
            words, call, details = line
            label = Gtk.Label(label=words, xalign=0, ellipsize=Pango.EllipsizeMode.END, max_width_chars=40)
            button = row(label)
            button.connect("clicked", chosen, call, details)
            box.append(button)
        box.set_size_request(200, -1)
        return box

    pop.set_child(page(rows))
    if layouts_for:
        pop.get_child().append(layouts(lambda name: chosen(None, "tile", {"id": layouts_for, "place": name})))

    # the bar and the dock leave the keyboard to the windows, but not while a menu of theirs is open: arrows, Escape
    def keyboard(pop, mode):
        Layer.set_keyboard_mode(pop.get_root(), mode)
        pop.get_root().queue_draw()     # the wish goes out with the next picture

    pop.connect("map", keyboard, Layer.KeyboardMode.EXCLUSIVE)
    pop.connect("unmap", keyboard, Layer.KeyboardMode.NONE)
    return pop


def menu(name, rows, css=None):
    """A button whose rows() are asked for each time it opens; they may come with the window for popover()."""
    button = Gtk.MenuButton(label=name, css_classes=[css] if css else [])

    button.set_create_popup_func(lambda button: button.set_popover(popover(*rows())))
    return button


def follow_file(owner, name, changed):
    """Call changed(what the file says) now and after each change; owner keeps the watch alive."""
    file = Gio.File.new_for_path(f"{os.environ['SOUL_STATE']}/{name}")

    def follow(*_):
        changed(json.loads(file.load_contents()[1]) if file.query_exists() else {})

    owner.watch = file.monitor_file(Gio.FileMonitorFlags.WATCH_MOVES)
    owner.watch.connect("changed", follow)
    follow()


def recording():
    """The place at the far right for the sign while a program records something: the core draws it, above everything. A
    click goes through it to this button, which opens the list: who, and what."""
    who = {}
    button = Gtk.MenuButton(child=Gtk.Box(width_request=SIGN), css_classes=["recording"])
    button.set_create_popup_func(lambda button: button.set_popover(popover(
        [(f"{name}: {', '.join(uses)}", lambda: None, {}) for name, uses in who.items()], side=Gtk.Align.END)))

    def changed(now):
        who.clear()
        who.update(now.get("who", {}))
        button.set_visible(bool(who))

    follow_file(button, "watched", changed)
    return button


def commands(groups, known):
    """Rows for what a GTK program can do now, first in its window, then all of it: the commands that need no word more.
    They have no names for people, so "new-tab" is "New tab". known: what is in the menu already."""
    rows = {}
    for group in groups:
        for name in sorted(group.list_actions()):
            there, enabled, kind, _, _, state = group.query_action(name)
            if there and enabled and not kind and name not in known | rows.keys() and (
                    not state or state.is_of_type(BOOLEAN)):
                words = name.replace("-", " ").replace("_", " ").strip()
                tick = "✓ " if state and state.get_boolean() else ""
                rows[name] = (tick + words[:1].upper() + words[1:], group.activate_action,
                              {"action_name": name, "parameter": None})
    rows = list(rows.values())
    return rows if len(rows) <= 12 else [*rows[:8], ("More  ▸", rows[8:], {})]


def menubar():
    bar = Gtk.CenterBox(css_classes=["menubar"])
    left = Gtk.Box()
    now, groups = {}, []        # the active window; its own commands and its program's, which GTK keeps up to date

    def app_rows():
        win = next((w for w in ask("windows") if w["focused"]), None)
        if not win:
            return [[]]
        info = app_info(win["app"])
        listed = DesktopAppInfo.list_actions(info) if info else []
        own = [(DesktopAppInfo.get_action_name(info, a), start, {"info": info, "action": a}) for a in listed]
        more = commands(groups, {*listed, *SOULS_OWN}) if win["id"] == now.get("id") else []
        return [*own, *([None] if own else []), *more, *([None] if more else []),
                ("Minimize", "minimize", {"id": win["id"]}),
                ("Back to normal size" if win["mode"] == "maximized" else "Maximize", "maximize", {"id": win["id"]}),
                ("Full screen", "fullscreen", {"id": win["id"]}),
                ("Close", "close", {"id": win["id"]})], win["id"]

    def start(info, action):
        """What the program lists for its icon: "New Window", say."""
        DesktopAppInfo.launch_action(info, action, bar.get_display().get_app_launch_context())

    def soul_rows():
        new = {"": [], "reload": [("A new version waits: load it    Super+R", "reload", {})],
               "log out": [("A new version waits: log out, start again", log_out, {})]}[new_version_waits()]
        several = [("Monitors…", monitors, {})] if len(ask("monitors")) > 1 else []
        return [*new, *((name, "menu", {"id": i}) for i, name in enumerate(ask("menu"))), *several,
                ("Preferences…", "preferences", {}),
                ("Soul's own controls    Ctrl+Alt+0", "circle", {}),
                ("Lock    Super+L", "lock", {}),
                ("Log out…", log_out, {})]

    def monitors():
        """Which one is the main one, and on which side of it the others are."""
        rows, found = [], ask("monitors")
        for m in found:
            inside = m["name"].startswith(("eDP", "LVDS", "DSI"))
            words = f"{'Built-in' if inside else m['model'] or 'Monitor'} ({m['name']})"
            rows.append((("✓  " if m["main"] else "     ") + f"{words}: main", "monitors",
                         {"name": m["name"], "place": "main"}))
            for side in ("left", "right", "above", "below") if not m["main"] else ():
                where = side if side in ("above", "below") else f"{side} of"
                rows.append((("     ✓  " if m["side"] == side else "          ") + f"{where} the main one", "monitors",
                             {"name": m["name"], "place": side}))
        show(popover(rows))

    def show(pop):
        pop.set_parent(soul)
        pop.connect("closed", lambda pop: GLib.idle_add(pop.unparent))
        pop.popup()

    def log_out():
        """Its windows would close with it, so ask first."""
        count = len(ask("windows"))
        if not count:
            return ask("quit")
        words = "1 window" if count == 1 else f"{count} windows"
        show(popover([("No, stay", lambda: None, {}), (f"Yes, close {words} and log out", "quit", {})]))

    soul = menu("Soul", lambda: [soul_rows()])
    left.append(soul)
    app = menu("", app_rows, "app")
    left.append(app)
    bar.set_start_widget(left)

    clock = Gtk.Button(css_classes=["clock"], tooltip_text="Messages (Super+N)")
    clock.connect("clicked", lambda _: ask("messages"))
    right = Gtk.Box()
    right.append(clock)
    right.append(recording())
    bar.set_end_widget(right)
    unread = Gio.File.new_for_path(f"{os.environ['SOUL_STATE']}/unread")

    def tick(*_):
        new = unread.load_contents()[1].decode() if unread.query_exists() else "0"
        clock.set_label(("" if new == "0" else f"● {new}    ") + time.strftime("%a %d %b  %H:%M"))
        return True

    bar.unread = unread.monitor_file(Gio.FileMonitorFlags.WATCH_MOVES)
    bar.unread.connect("changed", tick)

    tick()
    GLib.timeout_add_seconds(5, tick)

    try:
        session = Gio.bus_get_sync(Gio.BusType.SESSION)
    except GLib.Error:          # none: then nobody has commands there
        session = None
    state = Gio.File.new_for_path(f"{os.environ['SOUL_STATE']}/focus")

    def follow(*_):
        before = now.get("bus")
        now.clear()
        if state.query_exists():
            now.update(json.loads(state.load_contents()[1]))
        if now.get("bus") != before:
            groups.clear()
            name, *paths = now.get("bus") or [""]
            if session and Gio.dbus_is_name(name):
                groups.extend(Gio.DBusActionGroup.get(session, name, path) for path in paths[:2]
                              if GLib.Variant.is_object_path(path))
            for group in groups:
                group.list_actions()        # the first question brings nothing yet, but the answer is there in time
        app.set_visible(bool(now.get("app")))
        app.set_label(app_name(now["app"]) if now.get("app") else "")

    bar.watch = state.monitor_file(Gio.FileMonitorFlags.WATCH_MOVES)
    bar.watch.connect("changed", follow)
    follow()
    return bar

"""The bar at the top, as on a Mac: Soul's menu, the active app's, and the clock.

The compositor writes the active window to the file "focus"; the bar watches it."""
import functools
import json
import os
import re
import signal
import time

from gi.repository import Gio, GLib, Gtk, Gtk4LayerShell as Layer, Pango

from apps import DesktopAppInfo, app_info, app_name, new_version_waits, row
from door import ask
from drawing import COLUMNS, LAYOUTS, SIGN, layout_picture
from languages import languages

BOOLEAN, STRING = GLib.VariantType.new("b"), GLib.VariantType.new("s")
SOULS_OWN = "close", "minimize", "maximize", "fullscreen", "leave-fullscreen"      # its rows, for every window
# A program's commands: these words before the alphabet, and after it.
FIRST, LAST = ("new", "open", "save", "find", "copy", "paste", "split"), ("preferences", "about", "quit")
# One click does harm, and only the program's own menu has the words around it.
HARM = "kill", "delete", "erase", "destroy", "power-off", "shutdown"
CSS = """
.menubar { background: linear-gradient(180deg, #d4d4da, #b4b4bc); color: #1f1f24; border-bottom: 1px solid #5c5c66;
  min-height: 27px; }
.menubar button { background: none; border: none; border-radius: 0; box-shadow: none; padding: 0 10px; margin: 0;
  min-height: 0; color: #1f1f24; font-weight: 400; }
.menubar .app button { font-weight: 700; }
.menubar button:hover, .menubar button:checked { background: #1f1f24; color: #ffffff; }
.menubar .clock { padding: 0 12px; }
.menubar .language { min-width: 30px; padding: 0; }
.menubar .recording button { padding: 0 8px; }
.menubar .volume button { padding: 0 8px; }
popover.menu .loudness { padding: 6px 10px; color: #1f1f24; }
popover.menu .loudness button { padding: 5px; color: #1f1f24; }
popover.menu .loudness button:focus { color: #ffffff; }
popover.menu .loudness scale { padding: 6px 8px; outline: none; color: #1f1f24; }
popover.menu .loudness trough, popover.menu .loudness highlight { border: none; min-height: 5px; border-radius: 3px;
  outline: none; }
popover.menu .loudness trough { background: alpha(currentColor, 0.25); }
popover.menu .loudness highlight { background: currentColor; margin: 0; }
popover.menu .loudness slider { color: #1f1f24; background: currentColor; border: none; border-radius: 50%;
  min-width: 15px; min-height: 15px; margin: -5px; box-shadow: none; }
popover.menu > contents { background: #b4b4bc; border: 2px solid; border-color: #dcdce2 #5c5c66 #5c5c66 #dcdce2;
  border-radius: 0; box-shadow: none; padding: 0; margin: 0; }
popover.menu button { background: none; border: none; border-radius: 0; box-shadow: none; padding: 6px 12px;
  min-height: 0; }
popover.menu button label { color: #1f1f24; font-weight: 400; }
popover.menu button:hover { background: none; }
popover.menu button:disabled { opacity: 0.45; }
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
    """[(words, call, details)]: call is a word for the compositor's door, a function, more rows, which come in the
    menu's place (or a Later that brings them), or None: grey. None in a row's place is a line. layouts_for: the window
    that gets the small pictures of the layouts below the rows. side: END for a button at the right edge of the
    screen."""
    pop = Gtk.Popover(has_arrow=False, halign=side, css_classes=["menu"])

    def chosen(_, call, details):
        if isinstance(call, (list, Later)):
            pop.set_child(page(call if isinstance(call, list) else call()))
            pop.child_focus(Gtk.DirectionType.TAB_FORWARD)
            return
        pop.popdown()
        call(**details) if callable(call) else ask(call, **details)

    def page(rows, below=None):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        for line in rows:
            if not line:
                box.append(Gtk.Separator())
                continue
            words, call, details = line
            label = Gtk.Label(label=words, xalign=0, ellipsize=Pango.EllipsizeMode.END, max_width_chars=40)
            button = row(label, sensitive=call is not None)
            button.connect("clicked", chosen, call, details)
            box.append(button)
        if below:
            box.append(below)
        box.set_size_request(200, -1)
        room = ask("usable")[3] - 20
        if box.measure(Gtk.Orientation.VERTICAL, -1).natural < room:
            return box
        return Gtk.ScrolledWindow(child=box, hscrollbar_policy=Gtk.PolicyType.NEVER, min_content_height=room)

    pop.set_child(page(rows, layouts_for and layouts(
        lambda name: chosen(None, "tile", {"id": layouts_for, "place": name}))))

    return with_keys(pop)


def with_keys(pop):
    """The bar and the dock leave the keyboard to the windows, but not while a menu of theirs is open: arrows, Escape.
    """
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
    return follow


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


def volume():
    """How loud the computer is. A click opens a slider, with a button beside it for silence. After a change by a key or
    a program the number shows in the bar for a moment."""
    icon, number = Gtk.Image(), Gtk.Label(visible=False)
    face = Gtk.Box(spacing=5)
    face.append(number)
    face.append(icon)
    slider = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
    slider.set_size_request(200, -1)
    sign, percent = Gtk.Image(), Gtk.Label(width_chars=4, xalign=1)
    silence = Gtk.Button(child=sign, tooltip_text="Silence, and back")
    line = Gtk.Box(css_classes=["loudness"], spacing=6)
    for part in (silence, slider, percent):
        line.append(part)
    pop = with_keys(Gtk.Popover(child=line, has_arrow=False, halign=Gtk.Align.END, css_classes=["menu"]))
    pop.connect("map", lambda _: slider.grab_focus())
    button = Gtk.MenuButton(child=face, popover=pop, css_classes=["volume"])
    button.hide, button.known, button.moved = 0, None, 0.0
    silence.connect("clicked", lambda _: ask("volume", x=0))

    def moved(_, kind, value):
        button.moved = time.monotonic()
        value = max(0, min(100, round(value)))
        percent.set_label(f"{value}%")
        ask("volume", x=value, place="to")
        return False

    slider.connect("change-value", moved)       # only the user's moves, not those below

    def later():
        if pop.is_visible():        # the slider stands below the button: that must not become smaller now
            return True
        button.hide = 0
        number.set_visible(False)
        return False

    def follow_slider():
        """What the system says comes a little after the hand: the slider must not jump back under it."""
        if button.known and time.monotonic() - button.moved > 0.4:
            slider.set_value(button.known["percent"])
            percent.set_label(f"{button.known['percent']}%")
        elif button.known:
            GLib.timeout_add(450, follow_slider)
        return False

    def changed(now):
        button.set_visible(bool(now))
        if not now:
            button.known = None
            pop.popdown()
            return
        loud, mute = now["percent"], now["mute"]
        level = "muted" if mute or not loud else "low" if loud < 34 else "medium" if loud < 67 else "high"
        for image in (icon, sign):
            image.set_from_icon_name(f"audio-volume-{level}-symbolic")
        number.set_label("off" if mute else f"{loud}%")
        button.set_tooltip_text(f"Volume {loud}%{', off' if mute else ''}")
        slider.set_opacity(0.5 if mute else 1)
        if button.known not in (None, now) and not pop.is_visible():
            number.set_visible(True)
            if button.hide:
                GLib.source_remove(button.hide)
            button.hide = GLib.timeout_add(1500, later)
        button.known = now
        follow_slider()

    follow_file(button, "volume", changed)
    return button


def language():
    """What the keys write: A, 中, あ or 한; a click brings the next. Only while the input method is connected to Soul.
    It has a bus of its own, and tells there when it changes."""
    button = Gtk.Button(css_classes=["language"], visible=False)
    button.connect("clicked", lambda _: ask("language"))
    button.bus, button.now, button.want, button.busy, button.switched, button.all = None, "", "", False, None, {}
    ibus = "org.freedesktop.IBus", "/org/freedesktop/IBus"
    flags = Gio.DBusConnectionFlags

    def call(interface, method, then, kind, *what, failed=lambda: None):
        def came(bus, result):
            try:
                answer = bus.call_finish(result).unpack()
            except GLib.Error:      # it hangs, or it is gone
                return failed()
            then(answer)

        if button.bus:
            button.bus.call(*ibus, interface, method, GLib.Variant(kind, what), None, Gio.DBusCallFlags.NONE,
                            2000, None, came)

    def look(*_):
        call("org.freedesktop.DBus.Properties", "Get", show, "(ss)", ibus[0], "GlobalEngine")

    def show(answer):
        _, _, button.now, *more = answer[0]
        if not button.busy:
            button.want = button.now
        ask("writes", x=int(button.now != "mozc-off" and not button.now.startswith("xkb:")))
        button.set_label(button.all.get(button.now) or ("A" if button.now.startswith("xkb:") else more[9][:2] or "?"))
        button.set_visible(True)

    def begin(bus, tries=15):
        """Letters. By itself it begins with a language of the user's list; not before that, or its daemon may crash."""
        def start(*_):
            if button.bus is bus and button.all:
                choose([*button.all][0])

        def again():
            GLib.timeout_add(200, lambda: button.bus is bus and begin(bus, tries - 1))

        call("org.freedesktop.DBus.Properties", "Get", start, "(ss)", ibus[0], "GlobalEngine",
             failed=again if tries else start)

    def choose(name, tries=5):
        """One at a time: a second wish would cancel the first."""
        bus, button.want, button.busy = button.bus, name, True

        def then(worked):
            if button.bus is not bus:
                return
            if button.want != name:
                choose(button.want)
            elif worked or not tries:
                button.busy = False
                look()
            else:
                GLib.timeout_add(300, lambda: button.bus is bus and choose(button.want, tries - 1))

        call(ibus[0], "SetGlobalEngine", lambda _: then(True), "(s)", name, failed=lambda: then(False))

    def connected(_, result):
        try:
            button.bus = Gio.DBusConnection.new_for_address_finish(result)
        except GLib.Error:
            return
        button.bus.signal_subscribe(None, ibus[0], "GlobalEngineChanged", ibus[1], None, Gio.DBusSignalFlags.NONE,
                                    look)
        button.all = languages()
        begin(button.bus)

    def found(process, result):
        address = process.communicate_utf8_finish(result)[1].strip()
        if Gio.dbus_is_supported_address(address):
            Gio.DBusConnection.new_for_address(
                address, flags.AUTHENTICATION_CLIENT | flags.MESSAGE_BUS_CONNECTION, None, None, connected)

    def changed(now):
        switched, button.switched = button.switched, now.get("switched")
        if not now.get("there"):
            button.bus, button.busy = None, False
            button.set_visible(False)
        elif not button.bus:
            Gio.Subprocess.new(["ibus", "address"], Gio.SubprocessFlags.STDOUT_PIPE).communicate_utf8_async(
                None, None, found)
        elif button.all and switched not in (None, now["switched"]):
            names, steps = [*button.all], now["switched"] - switched
            name = names[(names.index(button.want) + steps) % len(names) if button.want in names else 0]
            if button.busy:
                button.want = name
            else:
                choose(name)

    follow = follow_file(button, "language", changed)
    # A key must not wait: when no file watcher is left for the user, GLib looks at the file every 5 seconds only
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR1, lambda: follow() or True)
    ask("hears", x=os.getpid())
    return button


class Later(functools.partial):
    """Rows that are asked for when somebody wants to see them."""


def ticked(state, target):
    return bool(state) and (state.equal(target) if target else state.is_of_type(BOOLEAN) and state.get_boolean())


def menus(model, groups):
    """The rows of a menu that a GTK program shares: its words, ticks, grey rows, lines, and menus in it."""
    rows = []
    for i in range(model.get_n_items()):
        words, name = (value.get_string() if value and value.is_of_type(STRING) else "" for value in (
            model.get_item_attribute_value(i, what, None) for what in ("label", "action")))
        words = re.sub("_(.)", r"\1", words)        # the letter to press with Alt, in the program's window
        if part := model.get_item_link(i, "section"):
            inside = menus(part, groups)
            rows += [*([None] if rows and rows[-1] and inside else []), *inside, *([None] if inside else [])]
        elif part := model.get_item_link(i, "submenu"):
            rows.append((words + "  ▸", Later(menus, part, groups), {}))
        elif words:
            where, _, name = name.partition(".")
            there, enabled, _, _, _, state = groups[where].query_action(name) if where in groups else [None] * 6
            target = model.get_item_attribute_value(i, "target", None)
            rows.append((("✓ " if ticked(state, target) else "") + words,
                         groups[where].activate_action if there and enabled else None,
                         {"action_name": name, "parameter": target}))
    return rows[:-1] if rows and not rows[-1] else rows


def load(model, changed, deep=4):
    """GTK brings a menu over the bus when somebody looks into it: all of them now, so that they are there in time."""
    def look(model, *_):
        model.inside = [load(part, changed, deep - 1) for i in range(model.get_n_items())
                        for link in ("section", "submenu") if deep and (part := model.get_item_link(i, link))]
        changed()

    model.connect("items-changed", look)
    look(model)
    return model


def commands(groups, known):
    """Rows for what a GTK program can do now, in its window and as a whole: the commands that need no word more. They
    have no names for people, so "new-tab" is "New tab". known: what is in the menu already."""
    def order(name):
        word = re.split("[-_]", name)[0]
        return FIRST.index(word) if word in FIRST else len(FIRST) + (LAST.index(word) + 1 if word in LAST else 0), name

    rows = {}
    for group in groups:
        for name in group.list_actions():
            if any(word in name.replace("_", "-") for word in HARM):
                continue
            there, enabled, kind, _, _, state = group.query_action(name)
            if there and enabled and not kind and name not in known | rows.keys() and (
                    not state or state.is_of_type(BOOLEAN)):
                words = name.replace("-", " ").replace("_", " ").strip()
                tick = "✓ " if ticked(state, None) else ""
                rows[name] = (tick + words[:1].upper() + words[1:], group.activate_action,
                              {"action_name": name, "parameter": None})
    rows = [rows[name] for name in sorted(rows, key=order)]
    return rows if len(rows) <= 12 else [*rows[:8], ("More  ▸", rows[8:], {})]


def menubar():
    bar = Gtk.CenterBox(css_classes=["menubar"])
    left = Gtk.Box()
    now, groups = {}, {}        # the active window; its own commands and its program's, which GTK keeps up to date
    shared = Gtk.Box()          # the menus that its program shares: File, Edit...
    shared.model, shared.names = None, []

    def app_rows():
        win = next((w for w in ask("windows") if w["focused"]), None)
        if not win:
            return [[]]
        info = app_info(win["app"])
        listed = DesktopAppInfo.list_actions(info) if info else []
        own = [(DesktopAppInfo.get_action_name(info, a), start, {"info": info, "action": a}) for a in listed]
        mine = win["id"] == now.get("id") and not shared.get_first_child()      # else it would be the same twice
        more = commands(groups.values(), {*listed, *SOULS_OWN}) if mine else []
        return [*own, *([None] if own else []), *more, *([None] if more else []),
                ("Minimize", "minimize", {"id": win["id"]}),
                ("Back to normal size" if win["mode"] == "maximized" else "Maximize", "maximize", {"id": win["id"]}),
                ("Full screen", "fullscreen", {"id": win["id"]}),
                ("Close", "close", {"id": win["id"]})], win["id"]

    def start(info, action):
        """What the program lists for its icon: "New Window", say."""
        DesktopAppInfo.launch_action(info, action, bar.get_display().get_app_launch_context())

    def soul_rows():
        leave = Later(log_out) if ask("windows") else "quit"
        new = {"": [], "reload": [("A new version waits: load it    Super+R", "reload", {})],
               "log out": [("A new version waits: log out, start again", leave, {})]}[new_version_waits()]
        several = [("Monitors…", Later(monitors), {})] if len(ask("monitors")) > 1 else []
        return [*new, *((name, "menu", {"id": i}) for i, name in enumerate(ask("menu"))), *several,
                ("Preferences…", "preferences", {}),
                ("Soul's own controls    Ctrl+Alt+0", "circle", {}),
                ("Lock    Super+L", "lock", {}),
                ("Log out…", leave, {})]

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
        return rows

    def log_out():
        """Its windows would close with it, so ask first; in the menu's place: a second menu, opened by a click in the
        first, closed by itself with larger text."""
        count = len(ask("windows"))
        words = "1 window" if count == 1 else f"{count} windows"
        return [("No, stay", lambda: None, {}), (f"Yes, close {words} and log out", "quit", {})]

    soul = menu("Soul", lambda: [soul_rows()])
    left.append(soul)
    app = menu("", app_rows, "app")
    left.append(app)
    left.append(shared)
    bar.set_start_widget(left)

    clock = Gtk.Button(css_classes=["clock"], tooltip_text="Messages (Super+N)")
    clock.connect("clicked", lambda _: ask("messages"))
    right = Gtk.Box()
    right.append(language())
    right.append(volume())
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

    def shared_menus():
        return [r for r in (menus(shared.model, groups) if shared.model else []) if r and isinstance(r[1], Later)]

    def show_shared():
        names = [words.removesuffix("  ▸")[:40] for words, _, _ in shared_menus()]
        if names != shared.names:
            shared.names = names
            while old := shared.get_first_child():
                shared.remove(old)
            for i, name in enumerate(names):
                shared.append(menu(name, lambda i=i: [shared_menus()[i][1]()]))

    def follow(*_):
        before = now.get("bus")
        now.clear()
        if state.query_exists():
            now.update(json.loads(state.load_contents()[1]))
        if now.get("bus") != before:
            groups.clear()
            shared.model = None
            show_shared()
            bus = now.get("bus") or []
            name, *paths = bus if len(bus) == 4 else [""]       # else a line break or a cut in what the program said
            if session and Gio.dbus_is_name(name):
                for where, path in zip(("win", "app", "menus"), paths, strict=True):
                    if not GLib.Variant.is_object_path(path):
                        continue
                    if where == "menus":
                        shared.model = load(Gio.DBusMenuModel.get(session, name, path), show_shared)
                    else:
                        groups[where] = Gio.DBusActionGroup.get(session, name, path)
                        groups[where].list_actions()    # it brings nothing yet, but the answer is there in time
        app.set_visible(bool(now.get("app")))
        app.set_label(app_name(now["app"]) if now.get("app") else "")

    bar.watch = state.monitor_file(Gio.FileMonitorFlags.WATCH_MOVES)
    bar.watch.connect("changed", follow)
    follow()
    return bar

# Soul

**A Linux desktop small enough to read, that you change while it runs.**

![Soul in use: apps start from the dock, the menu bar maximizes a window, windows move, and the overview shows them all](https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/demo.webp)

*Not a mock-up: CI makes every film on this page from the real Soul, after each green build of main.*

```
uvx soul-desktop run        # opens in a window of your Wayland desktop; close the window to leave
```

A dock and a global menu bar as on a Mac, square tiles after Window Maker, and one Python file that says how windows
behave. Save that file and the desktop follows at once, with your windows still open. wlroots does the drawing and the
protocols in C; Python, with asyncio as its only main loop, decides everything else.

**Alpha.** It is made for one daily user and for agents that work beside them, one small step at a time.

## Why you may like it

- **It is small.** About 3700 lines of Python and one C file.
- **It runs where you are:** in a window, on a real screen from the login page, or far away over RDP.
- **Programs can use it too.** One line asks for the windows, a click, a key or a picture, so tests and agents work on
  the same desktop as you.
- **It leaves your system alone.** wlroots 0.20 is inside the package, and Soul itself never needs root.

## Try it

```
uvx soul-desktop doctor     # names the system packages that are missing
uvx soul-desktop run
```

`uvx` comes with [uv](https://docs.astral.sh/uv/). To keep Soul: `uv tool install soul-desktop`, then the command is `soul`.

**It needs** Linux x86_64 with glibc 2.34 or newer and, from your distribution, GTK 4 with its Python bindings
(GLib 2.80 or newer) and a few small tools:

```
# Debian 13
sudo apt install python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-4.0 gir1.2-gtk4layershell-1.0 \
    libgtk4-layer-shell0 dbus-daemon dconf-cli grim wtype
```

X11 programs need Xwayland too: `sudo apt install xwayland`.

## What is there

- Floating windows: minimize, maximize, full screen, move by the title bar, resize by the edge.
- Windows in halves and quarters: drag one to the left or right edge, into a corner, or to the top for all of it; a frame
  shows where it will land. Dragged away, it has its old size again. Or `Super` + arrows, from step to step: left half,
  upper left quarter, ... `GAP` in `rules.py` is the space around them; 0 turns it off.
- One title bar for all programs that leave it to the desktop, X11 ones too, with a Mac's three buttons: red closes,
  yellow minimizes, green is full screen. Rest the pointer on the green one, and a menu of small pictures opens: halves,
  quarters, all of the screen, or the last two or four windows side by side. The active app's menu in the bar has the
  same pictures, for programs that draw their own title bar. (In Chrome: Settings, Appearance, "Use system title bar".)
- Several desktops, as on a Mac. The overview (Super) has them at the top: a click goes there, + adds one, the X closes one
  and its windows go to the next. Drag a window's picture onto a desktop, or hold a dragged window at the side of the screen
  for a second. Ctrl + Super + Left or Right changes the desktop, with Shift the window goes along. Full screen is a desktop
  of its own. Each monitor has its own desktops; when a monitor goes, or the viewer of a remote desktop, they wait on the
  main one, and go back when it returns, each window to its place.
- A dock at the bottom, with your GNOME favourites, or without GNOME one app of each kind you have. A dot marks an app
  that runs; the windows of other apps stand on the right, after a line. Click: to the front, again: its next window.
  Middle click: a new window. Right click: all its windows.
- Messages (notifications) as on a Mac: a new one shows by itself at the upper right; a click on the clock, or `Super+N`,
  opens them all on the right side.
- An overview of all windows as small pictures: the first button of the dock, or the Super (Windows) key alone. The X on
  a picture, or Delete, closes that window; an app that wants to ask you something first is shown. When Soul is a window
  on another desktop, that desktop takes the Super key first: the circle's "Take all keys" gives it to Soul.
- A lock (`Super+L`, or in Soul's menu): your system password opens it, checked by PAM.
- A global menu bar at the top, as on a Mac: Soul's menu, the active app's (minimize, maximize, full screen, close),
  and the clock with the number of new messages.
- A floating circle in the upper right corner, for Soul itself, as in a virtual machine's viewer: minimize, maximize,
  full screen, quit, a Soul inside this one. Ctrl+Alt+0 opens it from the keyboard, also while it is hidden.
- In a window on another desktop, Soul has a title bar of its own with the same buttons, and the circle controls that
  window too. `SOUL_SIZE=1600x900 soul run` sets its first size.
- Several monitors: Monitors… in Soul's menu chooses the main one, with the bar and the dock, and the side of the others.
- An inspector (`Super+I`, or in the circle's menu): how many pictures Soul draws, how long each takes, which window asks
  for them, what Soul costs, and what is under the pointer. Its first line says in plain words if something is wrong.
- A small red icon at the far right of the bar while a program records; a click lists them, and what each one takes:
  screen, microphone, sound (what the computer plays) or camera. Over a full screen app only the dot. An RDP server
  counts too; `UNSEEN` in `rules.py` leaves a program out.
- `Super+Return` opens a terminal.

**Themes,** in the circle's menu: Soul's own look, DOS, Windows 3.1, 95, 2000 and XP, and Solaris (CDE).

![The list of themes in the circle's menu; the whole desktop changes its look with each one](https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/themes.webp)

**The dock** is small, medium or large, and at the left, the bottom or the right. The same menu, one click each.

![The dock gets smaller, larger, and moves to the left, the right and back to the bottom](https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/dock.webp)

## Change how it behaves

The rules are Python, and they reload when you save them; your windows stay open. Preferences in Soul's menu opens your own
file, `~/.config/soul/rules.py`. It starts from Soul's rules (`soul rules` prints them) and holds only what you change.

![A line is added to rules.py in a terminal, and Soul's menu has a new row at once](https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/rules.webp)

To work on Soul itself, no second Soul is needed: save the code and press `Super+R`, or choose Reload in the circle's menu.

| You changed | What brings it | Your windows |
|---|---|---|
| `rules.py` | saving it | stay |
| the dock, the bars, the circle, messages, the inspector | saving it | stay |
| `compositor.py`: what windows, keys and the overview do | `Super+R` | stay |
| `core.c`: drawing and Wayland | a new login | close |

Code that does not load changes nothing, and a message says where the mistake is. Code that loads but does the wrong thing
is yours at once: for a large change, a Soul inside this one is still the safe place. An agent does the same with
`soul ask '{"do": "reload"}'`.

## On a real screen, from the login screen

```bash
soul entry | sudo tee /usr/local/share/wayland-sessions/soul.desktop
```

Then choose Soul on the login screen (in GDM: the gear, after you pick your name). Ctrl+Alt+F1 to F12 change terminals as
usual, and your windows wait while Soul is away. With two graphics cards, `soul gpu` lists them, and `soul gpu nvidia`
chooses the one that draws, from the next login. If you are already logged in to another desktop, GDM asks to end that one
first.

## As a desktop over RDP

```
uvx rdp-kit-server install    # the RDP server
mkdir -p ~/.config/freerdp/sesman
echo soul > ~/.config/freerdp/sesman/desktop      # from now on, a login gets Soul
```

With rdp-kit 20261228.1, a GNOME that already runs is shown instead; log out of it first. Newer versions run both side by
side.

Then connect an RDP app to port 3388 with your account's password. The server starts Soul by itself, and it keeps running
when you disconnect. It finds the command `soul` in `~/.local/bin`: `uv tool install soul-desktop` puts it there.

## Look inside

`Super+I` shows what Soul is doing, in plain words, and draws a line around the window under the pointer. "A Soul inside this
one" in the circle's menu opens a second desktop in a window, to try things without a risk to yours.

![The inspector counts while a window moves; then a second Soul opens inside the first](https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/debug.webp)

## For agents and tests

```
soul headless &
soul ask '{"do": "windows"}'
soul ask '{"do": "tile", "id": 3, "place": "top left"}'     # or left, maximized, normal, ...
soul ask '{"do": "desktops"}'  # and "desktop": {"x": 2} goes there, {"id": 5, "x": 2} brings a window, {"place": "new"}
soul ask '{"do": "state"}'     # "watched": who records, and what
soul ask '{"do": "stats"}'     # the inspector's numbers; "under": what the pointer is on
soul shot now.png
soul key 'hello'
soul nest                     # a second Soul in a window of the first, for debugging
soul in nest shot inner.png   # any command, for that one
```

The control socket is open to your own user only. **An agent that can reach it can act without asking you:** give it to
programs you trust. A sandboxed app (Flatpak) does not see that socket.

## Not there yet

A fence for sandboxed apps: like any Wayland program here, they can still take pictures of the screen, read the clipboard
and type. An input method (Chinese, Japanese), sound of its own, drawing on the GPU in a window or over RDP (on a real screen it
does), other systems than Linux x86_64.

## Build it

The repo runs as it is with `./soul run` (or `uv run soul run`) once wlroots 0.20's headers are there (`build.sh`). The package:

```
podman run --rm -v .:/soul:ro -v ./dist/core:/out quay.io/pypa/manylinux_2_34_x86_64 /soul/packaging/core.sh
SOUL_CORE_DIR=$PWD/dist/core uv build --wheel
```

Apache-2.0. The package also carries wlroots, wayland, libxkbcommon, pixman, libdrm and libffi, under their own (MIT
style) licenses, in `soul_desktop/licenses`.

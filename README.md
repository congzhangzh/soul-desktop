# Soul

A small Wayland desktop for Linux, written in Python with asyncio as its only main loop. wlroots does the drawing and
the protocols in C; Python decides everything else. It runs in a window on your desktop, or as a desktop of its own that
you reach over RDP.

**Alpha.** It is made for one daily user and for agents that work beside them, one small step at a time.

## Try it

```
uvx soul-desktop doctor     # names the system packages that are missing
uvx soul-desktop run        # Soul in a window of your Wayland desktop; close the window to leave
```

To keep it: `uv tool install soul-desktop`, then the command is `soul`.

**It needs** Linux x86_64 with glibc 2.34 or newer and, from your distribution, GTK 4 with its Python bindings
(GLib 2.80 or newer) and a few small tools:

```
# Debian 13
sudo apt install python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-4.0 gir1.2-gtk4layershell-1.0 \
    libgtk4-layer-shell0 dbus-daemon dconf-cli grim wtype
```

wlroots 0.20 is inside the package. Nothing is installed outside it, and Soul never needs root.

## What is there

- Floating windows: minimize, maximize, full screen, move by the title bar, resize by the edge.
- A dock at the bottom, with your GNOME favourites, or without GNOME one app of each kind you have. A dot marks an app
  that runs; the windows of other apps stand on the right, after a line. Click: to the front, again: its next window.
  Middle click: a new window. Right click: all its windows.
- Messages (notifications) as on a Mac: a new one shows by itself at the upper right; a click on the clock, or `Super+N`,
  opens them all on the right side.
- An overview of all windows as small pictures: the first button of the dock, or the Super (Windows) key alone. When Soul
  is a window on another desktop, that desktop takes the Super key first: the circle's "Take all keys" gives it to Soul.
- A lock (`Super+L`, or in Soul's menu): your system password opens it, checked by PAM.
- A global menu bar at the top, as on a Mac: Soul's menu, the active app's (minimize, maximize, full screen, close),
  and the clock with the number of new messages.
- A floating circle in the upper right corner, for Soul itself, as in a virtual machine's viewer: minimize, maximize,
  full screen, quit, a Soul inside this one. Ctrl+Alt+0 opens it from the keyboard, also while it is hidden.
- In a window on another desktop, Soul has a title bar of its own with the same buttons, and the circle controls that
  window too. `SOUL_SIZE=1600x900 soul run` sets its first size.
- Several monitors: Monitors… in Soul's menu chooses the main one, with the bar and the dock, and the side of the others.
- `Super+Return` opens a terminal.

## Change how it behaves

The rules are Python, and they reload when you save them; your windows stay open. Preferences in Soul's menu opens your own
file, `~/.config/soul/rules.py`. It starts from Soul's rules (`soul rules` prints them) and holds only what you change.

## On a real screen, from the login screen

```bash
soul entry | sudo tee /usr/local/share/wayland-sessions/soul.desktop
```

Then choose Soul on the login screen (in GDM: the gear, after you pick your name). Ctrl+Alt+F1 to F12 change terminals as
usual, and your windows wait while Soul is away. If you are already logged in to another desktop, GDM asks to end that one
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

## For agents and tests

```
soul headless &
soul ask '{"do": "windows"}'
soul shot now.png
soul key 'hello'
soul nest                     # a second Soul in a window of the first, for debugging
soul in nest shot inner.png   # any command, for that one
```

The control socket is open to your own user only. **An agent that can reach it can act without asking you:** give it to
programs you trust.

## Not there yet

X11 apps, an input method (Chinese, Japanese), a screen lock, sound of its own, drawing on the GPU in the packaged
version, other systems than Linux x86_64.

## Build it

The repo runs as it is with `./soul run` (or `uv run soul run`) once wlroots 0.20's headers are there (`build.sh`). The package:

```
podman run --rm -v .:/soul:ro -v ./dist/core:/out quay.io/pypa/manylinux_2_34_x86_64 /soul/packaging/core.sh
SOUL_CORE_DIR=$PWD/dist/core uv build --wheel
```

Apache-2.0. The package also carries wlroots, wayland, libxkbcommon, pixman, libdrm and libffi, under their own (MIT
style) licenses, in `soul_desktop/licenses`.

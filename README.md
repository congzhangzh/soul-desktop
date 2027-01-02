# Soul

English · [日本語](https://github.com/congzhangzh/soul-desktop/blob/main/README.ja.md) · [Français](https://github.com/congzhangzh/soul-desktop/blob/main/README.fr.md) · [简体中文](https://github.com/congzhangzh/soul-desktop/blob/main/README.zh-Hans.md)

**A Linux desktop small enough to read, that you change while it runs.**

<table>
<tr>
<td width="50%" valign="top"><a href="https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/demo.webp"><img src="https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/demo.webp" alt="Soul in use: apps start from the dock, the menu bar maximizes a window, windows move, and the overview shows them all"></a><br>
<b>Soul Desktop, on your Linux</b></td>
<td width="50%" valign="top"><a href="https://github.com/congzhangzh/soul-os"><img src="https://raw.githubusercontent.com/congzhangzh/soul-os/demo/soul-os.webp" alt="Soul OS on the GNU Hurd: the locked screen, the password, a terminal that names its kernel, two windows side by side, a page from the web, and all windows at once"></a><br>
<b><a href="https://github.com/congzhangzh/soul-os">Soul OS</a>: the same desktop on GNU Hurd</b></td>
</tr>
</table>

*Not a mock-up: every film on this page is recorded from the real Soul by a script: in CI, in a test container, and Soul OS in a virtual machine.*

```
uvx soul-desktop run        # opens in a window of your Wayland desktop; close the window to leave
```

[How to install it, and the systems it runs on](#try-it)

**The book of Soul**, for users and for the curious: how to use it, why it is built this way, how it works, how it stays
alive. New with each release, as a PDF: [English](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.en.pdf) · [日本語](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.ja.pdf) · [Français](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.fr.pdf) · [简体中文](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.zh-Hans.pdf) · [繁體中文](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.zh-Hant.pdf)

**To show Soul to others**, 15 slides, new with each release: [English](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.slides.en.pdf) · [日本語](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.slides.ja.pdf) · [Français](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.slides.fr.pdf) · [简体中文](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.slides.zh-Hans.pdf) · [繁體中文](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.slides.zh-Hant.pdf)

**[Soul OS](https://github.com/congzhangzh/soul-os)** is the sister project: a whole system around this desktop, grown on Linux and made for the GNU Hurd.
[Start a Hurd of your own](https://github.com/congzhangzh/soul-os/blob/main/hurd/start/README.md) with one command, or read [its book](https://github.com/congzhangzh/soul-os/releases/latest).

It has a dock, one menu bar, one title bar for most programs, tiling and several desktops. One Python file says how windows
behave: save it, and the desktop follows at once, with your windows still open. wlroots does the drawing and the protocols
in C; Python, with asyncio as its only main loop, decides everything else.

**Alpha.** It is made for one daily user and for agents that work beside them, one small step at a time.

## Why you may like it

- **Your hands know it already.** A dock, a menu bar, windows that snap to the edges, `Super` + arrows:
  little to learn, wherever you come from.
- **It is small.** About 5700 lines of Python and one C file.
- **It runs where you are:** in a window, on a real screen from the login page, or [far away, in a browser](#your-desktop-from-anywhere-with-freerdp).
- **Programs can use it too.** One line asks for the windows, a click, a key or a picture, so tests and agents work on
  the same desktop as you.
- **It leaves your system alone.** wlroots 0.20 is inside the package, and Soul itself never needs root.

## What it does

### Windows in halves and quarters

![A window is dragged to the edge and another into a corner, a frame shows where it will land; then the arrow keys do the same](https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/tiling.webp)

- Drag a window to the left or right edge for a half, into a corner for a quarter, to the top for the whole screen. A frame
  shows where it will land. Drag it away, and it has its old size again.
- Or press `Super` + arrows, step by step: left half, then upper left quarter, and so on.
- `GAP` in `rules.py` is the space around the windows; 0 turns it off.

### The title bar

![A window is minimized and comes back from the dock, the menu of layouts, two windows side by side, full screen, and close](https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/titlebar.webp)

- Three round buttons: close, minimize, full screen. It is one title bar for all programs that leave it to the desktop,
  X11 ones too. (In Chrome: Settings, Appearance, "Use system title bar".)
- Rest the pointer on the third one, and a menu of small pictures opens: halves, quarters, the whole screen, or the last
  two or four windows side by side. For a program that draws its own title bar, they are in its menu in the menu bar.

### Several desktops

![The overview with the desktops at the top: one is added, a window is dragged onto it, and the keys change between them](https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/desktops.webp)

- The overview (the `Super` key alone, or the first button of the dock) shows all windows as small pictures, with the
  desktops at the top. Click one to go there, + to add one, X to close one; its windows move to the next.
- To move a window, drag its picture onto a desktop, or hold the window at the side of the screen for a second.
- Full screen is a desktop of its own.
- Each monitor has its own desktops. When you unplug it, or leave a remote desktop, they wait on the main monitor. When it
  is back, so is each window, in its place.

### The dock and the bar

![The dock gets smaller, larger, and moves to the left, the right and back to the bottom](https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/dock.webp)

- The dock has your GNOME favourites, or without GNOME one app of each kind you have. A dot marks an app that runs; other
  running apps stand on the right, after a line.
- Click an app to bring it to the front, and again for its next window. Middle click opens a new window. Right click
  lists them all, and keeps the app in the dock or removes it. Drag an app to another place in the dock, and it stays there.
- The dock is small, medium or large, at the left, the bottom or the right: one click each in the circle's menu.
- The menu bar at the top has Soul's menu, the active app's, and the clock with the number of new messages. The app's menu has
  its own commands too, if the app offers them: New tab or Split right in Ghostty, say.
- Messages (notifications) appear at the upper right; a click on the clock opens them all.
- While something records, a round sign is in the upper right corner of every monitor, above everything: full screen
  windows, menus and the lock too. Red: a program records. Grey: only the server of your remote desktop does. Click it in
  the menu bar to see which programs, and what they take: screen, microphone, sound (what the computer plays) or camera.

### Themes

![The list of themes in the circle's menu; the whole desktop changes its look with each one](https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/themes.webp)

Choose one in the circle's menu. There are four families:

| Family | Themes |
|---|---|
| Soul and today's desktops | Soul's own look, macOS, GNOME |
| Microsoft | DOS, Windows 3.1, 95, 98, 2000, XP, Vista, 7, 8, 10, 11 |
| Motif | Motif, Solaris (CDE) |
| NeXTSTEP | NeXTSTEP, Window Maker |

Soul draws them all itself, after those systems; nothing is copied from them.

Three switches stand above the themes, in the same menu:

- **Look**, ☀ or ☾: each theme has a light and a dark side. Programs that know the setting follow at once.
- **Night vision**: less blue and green on the whole screen, for the evening. It also works on a remote desktop. On a
  computer's own screen the graphics card does it; a few, mostly those of virtual machines, cannot.
- **Text**, S, M or L: the size of the words, in Soul and in programs that know the setting, such as GTK's.

### Look inside

`Super+I` shows what Soul is doing, in plain words, and draws a line around the window under the pointer. "A Soul inside this
one" in the circle's menu opens a second desktop in a window, to try things without a risk to yours.

![The inspector counts while a window moves; then a second Soul opens inside the first](https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/debug.webp)

### Change how it behaves

The rules are Python, and they reload when you save them; your windows stay open. Preferences in Soul's menu opens your own
file, `~/.config/soul/rules.py`. It starts from Soul's rules (`soul rules` prints them) and holds only what you change.

![A line is added to rules.py in a terminal, and Soul's menu has a new row at once](https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/rules.webp)

To work on Soul itself, no second Soul is needed: save the code and press `Super+R`, or choose Reload in the circle's menu.

| You changed | What brings it | Your windows |
|---|---|---|
| `rules.py` | saving it | stay |
| the dock, the bars, the circle, messages, the inspector | saving it | stay |
| `theme.py`: the looks | saving it | stay |
| `compositor.py`: what windows, keys and the overview do | `Super+R` | stay |
| `core.c`: drawing and Wayland | a new login | close |

Code that does not load changes nothing, and a message says where the mistake is. Code that loads but does the wrong thing
takes effect at once, so try a large change in a Soul inside this one first. An agent does the same with
`soul ask '{"do": "reload"}'`.

### And more

- **The circle** in the upper right corner is for Soul itself, as in a virtual machine's viewer: minimize, maximize, full
  screen, quit, a Soul inside this one.
- **Is all well?** in the circle's menu, or `soul doctor`, looks at the keychain, screen sharing, sound, X11 programs, file
  watchers and Soul's own code. A problem comes with its repair: a click copies the command, and nothing runs by itself.
- **Screen sharing** (OBS, video calls) needs one more package: `sudo apt install xdg-desktop-portal-wlr slurp`.
- **Drag and drop** works inside a program and between programs, but not yet between an X11 and a Wayland program.
- **Several monitors:** Monitors… in Soul's menu chooses the main one, with the bar and the dock, and where the others stand.
- **A lock:** your system password opens it, checked by PAM. `SOUL_LOCKED=1 soul session` starts Soul already locked.
- **In a window** on another desktop, Soul has a title bar of its own, and the circle controls that window too.
  `SOUL_SIZE=1600x900 soul run` sets its first size. That desktop takes the `Super` key first: the circle's "Take all keys"
  gives it to Soul.

## Your desktop from anywhere, with FreeRDP

Soul has a family: our [FreeRDP kit](https://github.com/congzhangzh/rdp-release-kit), one FreeRDP from the server to the
browser. Its **session manager** starts Soul when you log in and leaves it running when you go; its **shadow server** checks
your password and shows the desktop. So you start at one computer and go on at the next, and every window is where you left it.

<table>
<tr>
<td width="50%" valign="top"><a href="https://congzhangzh.github.io/freerdp-web/#web-sesman-soul"><img src="https://raw.githubusercontent.com/congzhangzh/freerdp-web/main/docs/media/web-sesman-soul.webp" alt="A login starts Soul, the page is closed, and the next login from a smaller screen finds the same two windows"></a><br>
<b>The session manager: your desktop waits for you</b></td>
<td width="50%" valign="top"><a href="https://congzhangzh.github.io/freerdp-web/#web-soul"><img src="https://raw.githubusercontent.com/congzhangzh/freerdp-web/main/docs/media/web-soul.webp" alt="Soul in a browser: open programs, type, move windows, watch a video"></a><br>
<b>Soul in a browser, nothing to install where you sit</b></td>
</tr>
</table>

Click a picture for the whole film. The same family shows Windows and Mac computers too:
[all films and the web page](https://congzhangzh.github.io/freerdp-web/).

On the Linux computer you want to reach, with the packages from [Try it](#try-it):

```
sudo apt install pipewire wireplumber libxtst6       # Debian without a desktop lacks these; the server needs them
uv tool install soul-desktop                         # the server looks for `soul` in ~/.local/bin
uvx rdp-kit-server@latest install --mode headless    # the session manager, which starts a desktop when none runs
uvx rdp-kit-server@latest desktop soul               # from now on, a login gets Soul
```

Then connect to port 3388 with your account's password, with an RDP app or from the web page. The server listens only on
that computer until you say otherwise: [how to reach it safely](https://github.com/congzhangzh/freerdp-web#connect). Never
open the port to the internet.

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

**Where Soul runs:** Debian 13 and testing, Ubuntu 26.04 and 26.10, Fedora 44 and 45, openSUSE Tumbleweed and Arch Linux, on x86_64;
Debian, Ubuntu 26.04, Fedora and Tumbleweed on arm64 too, built from the source. Not on Debian 12, Ubuntu 24.04, openSUSE Leap or Red Hat.

FreeBSD, and Debian testing on riscv64, run the basics too, built from the source, and Debian's GNU Hurd runs Soul
in a virtual machine, with [patches](https://github.com/congzhangzh/soul-os/tree/main/hurd/patches). [Every system, release by release](#where-soul-runs)

The package names above are Debian's; `soul doctor` names what is missing on yours, with the command that installs it.

## Chinese, Japanese and Korean

Soul uses IBus, your distribution's own input method. Install what you write, then log out and in once:

```
sudo apt install ibus-libpinyin ibus-mozc ibus-hangul fonts-noto-cjk
```

| Language | Package | Sign in the bar | You type | You get | GTK 4 | foot | Chromium |
|---|---|:-:|---|---|:-:|:-:|:-:|
| Chinese | `ibus-libpinyin` | 中 | nihao | 你好 | ✅ | ✅ | ✅ |
| Japanese | `ibus-mozc` | あ | nihongo | 日本語 | ✅ | ✅ | ✅ |
| Korean | `ibus-hangul` | 한 | gksrmf | 한글 | ✅ | ✅ | ✅ |

✅ tested on Debian 13, in a container; Korean with these two settings, made once. Without them IBus 1.5.32 swallows the space
bar in Korean, and Korean begins only after `Shift+Space`:

```
dconf write /org/freedesktop/ibus/engine/hangul/use-event-forwarding false
dconf write /org/freedesktop/ibus/engine/hangul/initial-input-mode "'hangul'"
```

- `Super+Space`, or a click on the sign, goes to the next language that is installed, and back to A, plain letters;
  with A no key goes to IBus.
- The words to choose from stand at the cursor. Choose with the keys: the list takes no click.
- Soul keeps passwords away from IBus: in its own lock, and in every field that a program marks as a password. It can't know an
  unmarked one.
- `IBUS = False` in your `rules.py` switches all of it off, from the next login.

## Keys

| Keys | What they do |
|---|---|
| `Super` alone | the overview: all windows, all desktops; `Delete` closes the window with the frame |
| `Super` + arrows | halves, quarters, the whole screen, minimize |
| `Ctrl+Super+Left`, `Right` | the next desktop on that side; with `Shift`, the window comes along |
| `Super+F`, `M`, `H`, `Q` | the active window: full screen, maximize, minimize, close |
| `Super+Tab` | the next window |
| `Super+Return` | a terminal |
| `Super+Space` | the next language: letters, Chinese, Japanese, Korean |
| `Super+N` | the messages |
| `Super+L` | lock |
| `Super+I` | the inspector |
| `Super+R` | reload Soul's code, your windows stay |
| the keyboard's volume keys | louder, softer, silent; a click on the loudspeaker in the bar opens a slider |
| `Ctrl+Alt+0` | the circle, also while it is hidden |

They are lines in `rules.py`, so you can change them.

## On a real screen, from the login screen

```bash
soul entry | sudo tee /usr/local/share/wayland-sessions/soul.desktop
```

Then choose Soul on the login screen (in GDM: the gear, after you pick your name). Ctrl+Alt+F1 to F12 change terminals as
usual, and your windows wait while Soul is away. With two graphics cards, `soul gpu` lists them, and `soul gpu nvidia`
chooses the one that draws, from the next login. If you are already logged in to another desktop, GDM asks to end that one
first.

## Soul's own login screen, on Debian

The Debian package (x86_64) brings Soul with a login screen of its own. That one also starts the other Wayland desktops of this
computer, GNOME say: Left and Right choose one before you type, and your choice is remembered.

```bash
curl -LO https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop_amd64.deb
sudo apt install ./soul-desktop_amd64.deb    # apt asks who shall greet you, if another one is here
soul dm                                      # who greets you now, and who else is here
soul dm soul                                 # Soul from now on; if it does not come up, the one before returns
```

`soul dm gdm` goes back, also over ssh or on a text terminal (Ctrl+Alt+F3) when a login screen is broken; `soul doctor` tells when
something is wrong with it. An update of GDM keeps your choice. GNOME locks its screen only when GDM is the login screen.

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
soul log -f                   # what Soul and its parts write; -a: what it was asked, too
soul nest                     # a second Soul in a window of the first, for debugging
soul in nest shot inner.png   # any command, for that one
```

The control socket is open to your own user only. **An agent that can reach it can act without asking you:** give it to
programs you trust. A sandboxed app (Flatpak) does not see that socket.

## Not there yet

- A fence for sandboxed apps: like any Wayland program here, they can still take pictures of the screen, read the clipboard
  and type.
- Chinese, Japanese and Korean in X11 programs: words come out broken, so it is not supported. Qt programs: not tried yet.
- Sound of its own.
- Drawing on the GPU in a window or over RDP; on a real screen it already does.
- A package for systems other than Linux x86_64.

## Build it

The repository runs as it is with `./soul run` (or `uv run soul run`) once wlroots 0.20's headers are there (`build.sh`). The package:

```
podman run --rm -v .:/soul:ro -v ./dist/core:/out quay.io/pypa/manylinux_2_34_x86_64 /soul/packaging/core.sh
SOUL_CORE_DIR=$PWD/dist/core uv build --wheel
```

## Thanks

Soul stands on the work of many people.

- **The [FreeRDP](https://www.freerdp.com/) community** gave me the chance to try ideas, and helped this project come to life.
  Special thanks to the maintainers, who look after the whole community with care. Their careful reviews and advice taught
  me so much, above all about constant complexity, O(1).
- **Python, Wayland and X** make it all work.
- **[Window Maker](https://www.windowmaker.org/)** is where the dock's square tiles come from. Thank you to the people who keep it alive.
- **Red Hat, Solaris, SUSE, FreeBSD, Fedora, Arch Linux, Debian and Mac OS X:** I have tried them all over the years, in
  this order, and their communities and manuals taught me so much. Arch's documentation is what I read most of the time.
- **KDE and GNOME:** they argue, I listen, and I love them both, GNOME a little more.
- **DOS, with QBasic, Turbo C and Turbo Pascal:** my hacker days, when I wrote assembly in `DEBUG.EXE`.
- **Windows 3.2, 95, 98, 2000, Me, XP, 7, 8, 10 and 11** were part of the way too. My own favourite is Windows 2000.

## Where Soul runs

Tested on 2027-01-01. Unsupported is a state too: the small number names the reason.

| System | Processor | Old stable | Stable | Testing, rolling |
|---|---|---|---|---|
| **Debian** | x64 | 12 ⛔<sup>1</sup> | 13 ✅ | testing ✅ |
| | arm64 | 12 ⛔<sup>1</sup> | 13 ✅ | testing ✅ |
| | riscv64 | – | – | testing ✅<br><sub>basics, from source</sub> |
| **Ubuntu** | x64 | 24.04 LTS ⛔<sup>1</sup> | 26.04 LTS ✅ | 26.10 ✅<br><sub>short-term</sub> |
| | arm64 | 24.04 LTS ⛔<sup>1</sup> | 26.04 LTS ✅ | – |
| **Fedora** | x64 | 44 ✅ | 45 ✅ | Rawhide ✅ |
| | arm64 | 44 ✅ | 45 ✅ | Rawhide ⛔<sup>2</sup> |
| **openSUSE** | x64 | Leap 16.0 ⛔<sup>1</sup> | Leap 16.1 ⛔<sup>1</sup> | Tumbleweed ✅ |
| | arm64 | Leap 16.0 ⛔<sup>1</sup> | Leap 16.1 ⛔<sup>1</sup> | Tumbleweed ✅ |
| **Arch Linux** | x64 | | | rolling ✅ |
| **Red Hat** | x64, arm64 | 9 ⛔<sup>3</sup> | 10 ⛔<sup>1</sup> | CentOS Stream 10 ⛔<sup>1</sup> |
| **FreeBSD** | x64 | 14.5 ✅<br><sub>basics, from source</sub> | 15.2 ✅<br><sub>basics, from source</sub> | – |
| | arm64 | – | 15.2 ✅<br><sub>basics, from source</sub> | – |
| **NetBSD** | x64, arm64 | 10 ⛔<sup>4</sup> | 11.1 ⛔<sup>5</sup> | – |
| **GNU Hurd** | x64 | | | Debian ✅<br><sub>in a virtual machine, with [patches](https://github.com/congzhangzh/soul-os/tree/main/hurd/patches)</sub> |
| | arm64 | | | ⛔<sup>6</sup> |

✅ all of Soul works · ✅ with "basics": programs, typing and the dock are tested, and you build Soul from the source, on FreeBSD the way
`test/system-bsd.sh` does · ✅ with "patches": the desktop, typing and a terminal work, X11 programs and sound do not;
Soul and the parts below it are built with patches, [step by step in Soul OS](https://github.com/congzhangzh/soul-os/blob/main/hurd/README.md) · ⛔ unsupported: not planned, and no longer tested · – not tested · empty: there is no such release

Why unsupported:

1. no GTK 4 layer shell in its packages, so no dock and bar
2. GTK programs end there, cause unknown
3. its Python, 3.9, is too old
4. no wlroots in its packages
5. GTK 4 stops there, only Soul's core starts
6. no Wayland library in its packages

- Debian 13 on x64 is the must: only it can hold a release. The other systems are tried after each one. Only Linux on x64 has
  a package to install.
- All of this ran in containers, virtual machines or emulators, without a real screen, a graphics card or sound.

## License

Apache-2.0. The package also carries wlroots, wayland, libxkbcommon, pixman, libdrm and libffi, under their own (MIT
style) licenses, in `soul_desktop/licenses`.

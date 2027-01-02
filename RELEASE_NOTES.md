# Release notes

## 20270102.8

- The size of the text: small, medium or large, in the circle's menu. Soul's own menus, messages, title bars and lock follow
  at once, and so do programs that know the setting, such as GTK's.
- Light or dark reaches the programs also on a system without the tool gsettings.
- The circle's menu stays whole in a low window: its rows move together, and what is still too much scrolls. It opens
  below the circle again, where it opened at the top of the screen before.

## 20270102.7

- Slides that show Soul, as PDFs in the book's five languages: 15 pages with contents and bookmarks, the first ten for
  everybody, then four for engineers. They are set with LaTeX Beamer beside the book and go out with each release.
- The README names Soul OS, the same desktop on the GNU Hurd, with a link to start one of your own.
- The films in the README are made again: two new rows in the circle's menu had moved what they click.

## 20270102.6

- The volume is in the bar at the top: a click on the loudspeaker opens a slider, with a button for silence beside it.
  The keyboard's volume keys work too. On a remote desktop it changes the sound that goes to you.
- Light or dark: a switch in the circle's menu, above the themes. Every theme has a dark side now, and programs that are
  open follow at once.
- Night vision: a switch in the same menu, for the evening. Less blue and green, in every program, also on a remote
  desktop.
- `soul` works where no home folder is set, in a service of the system.
- Soul ends without a complaint in its log when it is told to end twice. The login screen's test on Debian sid found it.

## 20270102.5

- Soul's own login screen can be installed: a Debian package (x86_64), beside the Python package. It joins Debian's choice of display
  managers, next to GDM and SDDM, and an update of those keeps your choice.
- The login screen starts the other Wayland desktops too, GNOME say: Left and Right choose one, and it remembers what you chose.
- `soul dm` shows who greets you on this computer's screen, and changes it, also over ssh. If the new one does not come up, the one
  before returns by itself. `soul doctor` looks at it too.
- A login screen that can not start gives up after a few tries, and a text login comes.
- Tried in virtual machines with Debian 13 and sid. GNOME can lock its screen only when GDM is the login screen.

## 20270102.4

- The book of Soul is here, in English, Japanese, French, Simplified and Traditional Chinese. The first part is for everybody who
  uses Soul; the others tell why it is built this way, how it works and how it stays alive. Each release brings it, as five PDFs
  beside the package, with its own number on the cover. The code shown in it is read from that release's code.
- The README shows two films side by side: Soul on your Linux, and Soul OS on the GNU Hurd.

Soul itself did not change.

## 20270102.3

- A program started from the dock no longer gets a setting (LD_PRELOAD) that was meant for the dock alone.
- The second Debian of our tests is now sid, the newest, with the same suites on each push and each release. It reports; Debian 13
  decides. The release notes say which versions it had and how it went there.
- In preparation, and not installed by anything yet: a login screen of Soul's own.

## 20270102.2

Soul itself did not change; its tests did.

- Each push and each release is now tested on two Debians side by side: on 13, which a release waits for, and on 14 "forky",
  which reports. When only one of them fails, we know where to look.
- The test of the recording sign says what it saw.

## 20270102.1

The core did not change: no need to log out.

- Soul can start already locked: with `SOUL_LOCKED=1` nothing of the desktop is shown before your password, on a computer that
  logs in by itself, say. Without it nothing changes. It asks for the password of the user Soul runs as, and does not choose
  between users.

## 20270101.4

Only the dock changed: coming from 20270101.3 there is no need to log out.

- The dock in your order: drag an app to another place, the others make room, and it stays there after the next login too.
  This works at the bottom, at the left and at the right.
- Soul runs on Debian's GNU Hurd, in a virtual machine and with patches: the desktop, typing and a terminal, without X11
  programs and sound. The patches and the steps are in [Soul OS](https://github.com/congzhangzh/soul-os/blob/main/hurd/README.md).
- `core.c` builds on FreeBSD as it is.
- The README: one line for each system, with old stable, stable and testing beside it.

## 20270101.3

The core changed: log out and in once.

- Chromium no longer crashes when it starts while no keyboard is connected, in a remote desktop that nobody looks at, say.
  Soul told programs that there is a keyboard, but gave them no keymap. Now it always has one.
- A change in `theme.py` shows when you save it: title bars, the bar, the dock and the circle's list, with your windows open.
  Before, it took a new login. With a mistake in the file the old look stays, and the log says why.
- `soul doctor` on a system without Python 3 names the command that installs it. It ended with "No such file" before.
- The README shows what Soul does first; the systems it runs on come after the films.

## 20270101.2

Log out and in once: Soul reads its themes when it starts. The core did not change.

- The whole Windows family among the themes: Windows 98, Vista, 7, 8, 10 and 11 are new, beside DOS, 3.1, 95, 2000 and XP.
- The list of themes scrolls when it is too tall for the screen. On a low screen with larger text, the row of the last theme
  may open half hidden.
- Ubuntu 26.04 and 26.10 on x86_64 run all of Soul, in containers. Ubuntu 24.04 is unsupported: its packages have no GTK 4
  layer shell, which the dock and the bar need.

## 20270101.1

A small repair. After an update the bar restarts by itself; your windows stay open.

- "Log out…" works with larger text too. With GNOME's text size at 1.25, say, the question "close your windows and log out?"
  closed by itself before anybody saw it, so there was no way to say yes. It now stands in the menu that is open. "Monitors…"
  opens the same way.
- Typing with IBus has now been used on a real desktop, and works. Korean there is not confirmed yet.

## 20261231.4

The core changed: log out and in once.

- Chinese, Japanese and Korean, with IBus and its packages `ibus-libpinyin`, `ibus-mozc` and `ibus-hangul`. `Super+Space` or a
  click on the sign in the bar (A, 中, あ, 한) goes to the next one that is installed; the words to choose from stand at the
  cursor. Without these packages nothing changes. Tested on Debian 13 in GTK 4 programs, foot and Chromium, in containers
  only: nobody has typed with it on a real desktop yet.
- When IBus freezes while a language is on, Soul ends it and starts it again; what you type in those few seconds is lost. After
  three quick failures it stays off until the next login. `IBUS = False` in your rules.py switches it off for good.
- Korean needs two settings of its engine, made once; the README has the two commands. Without them IBus 1.5.32 swallows the
  space bar in Korean.
- Known: words are chosen with the keys, not with the mouse. In X11 programs words come out broken, so that is not supported;
  Qt programs are not tried yet.
- Soul keeps passwords away from IBus, in its lock and in every field that a program marks as a password.
- `soul log` shows what Soul and its parts wrote, with `-f` as it comes. In a login that is systemd's journal, which stays after
  a restart of the computer. Programs started from the dock write there too.
- When an agent types with `soul ask`, the log no longer says which key it was. Earlier versions wrote its number down, and it
  may have been part of a password.
- The lines between the groups in the menus of the GNOME theme are grey, as in GNOME, no longer blue.
- Only Debian 13 on x86_64 can hold a release now. The other systems are tried after each one, and the README's table says
  how they do.

## 20261231.3

The core changed: log out and in once.

- The active program's menu at the top has the program's own commands: New tab, Split right or Reload config in Ghostty, say,
  and what its icon lists, New Window for one. A program that shares whole menus (File, Edit, View) has them in the bar. That
  part is tried with a test program only. Commands named kill, delete, erase and the like are left out. Qt programs: not yet.
- The arrow keys, Return and Escape work in the menus of the bar and the dock.
- Drag and drop, inside a program and between programs: a file into a folder, another window or the browser.
- Right click in the dock: keep a running program there, or remove one. From your first change on the list is Soul's own;
  GNOME's favourites are read, never written.
- "Is all well?" in the circle's menu, and more in `soul doctor`: keychain, screen sharing, sound, X11 programs, file watchers,
  and new code that waits. A problem comes with its repair; a click copies the command, and nothing runs by itself. The doctor
  knows the package names of Debian, Fedora, openSUSE and Arch.
- Screen sharing (OBS, video calls) with `xdg-desktop-portal-wlr` and `slurp` goes on working after a log out.
- A theme more: Motif, drawn by Soul as the others. The list of themes has four groups, the circle's menu has groups too.
- A program that asks to be maximized before its window is open opens maximized.
- Known: nothing arrives when you drag between an X11 and a Wayland program.

## 20261231.2

The core changed: log out and in once.

- Two more themes: GNOME and Window Maker. As with the others, Soul draws them itself, and nothing is copied. The list of
  themes in the circle has three groups: Soul and today's desktops, Microsoft, Unix workstations.
- NeXTSTEP's backdrop is a plain grey, so that it is not taken for Window Maker's.
- Ghostty keeps its own header bar, with new tab, the tab overview and its menu, without a setting. Before, Soul's title bar
  took its place. A window without a header bar of its own still gets Soul's.
- In a menu the arrow keys go on from the lit row after a new theme. Before, they jumped to the row under the resting pointer.
- Unsupported, each with its reason in the README: Debian 12, openSUSE Leap 16, Red Hat 9 and 10, CentOS Stream 10, NetBSD,
  GNU Hurd, and Fedora Rawhide on arm64. On Debian 12, Leap 16, Red Hat 10 and Stream 10 Soul still starts, without the dock
  and the bar.
- Known: a program that asks to be maximized before its window is open may open in its normal size.

## 20261231.1

The core changed: log out and in once.

- The sign that something records is now on every monitor, above everything: full screen windows, menus, the overview and the
  lock too. Red: a program has the screen, the microphone, the sound or a camera. Grey: only the server of your remote desktop
  does. A click on it in the menu bar lists the programs. No setting hides it: `UNSEEN` in `rules.py` is gone.
- Known: grey also covers a second viewer of the same RDP server, and an RDP server from before the logout message is shown in
  red. A program that starts anew for each single picture is not seen. While
  no remote desktop is connected, a program that poses as its server gets grey instead of red.
- Two more themes: NeXTSTEP and macOS. As with the others, Soul draws them itself, and nothing is copied.
- The title bar's buttons are round, in every theme.
- In a menu only one row is lit, never two.
- Without GNOME, the dock's terminal is the one that Soul itself opens. On Arch Linux it was one that can't start alone.
- Tried on Linux x86_64: Debian 13 and testing, Fedora 44, 45 and Rawhide, openSUSE Tumbleweed and Arch Linux run all of
  Soul. On Debian 12, openSUSE Leap 16 and Red Hat 10 (its rebuilds) it starts, but without the dock and the bar: their
  packages lack the GTK 4 layer shell. On Red Hat 9 it does not start: its Python is too old.

## 20261230.1

The core changed: log out and in once.

- Windows in halves and quarters: drag one to an edge or into a corner, or `Super` + arrows.
- A Mac's title bar for every program that leaves it to the desktop, with the red, yellow and green buttons; over the green
  one a menu of layouts. Programs with a title bar of their own have their buttons at the left too.
- Several desktops, each monitor with its own, at the top of the overview. When a monitor or a remote desktop's viewer goes,
  its windows wait and go back to their places when it returns.
- Who records is a small red icon at the far right; a click lists the programs, with screen, microphone, sound and camera.
  The words in the middle of the bar are gone.
- A program's menu near the edge of the screen is whole, its submenus too, and not under the bar or the dock.
- Chrome's first window is no longer taller than the screen when it comes back from maximized.
- Programs open at once after a new login. Before, a program could wait for up to two minutes: the system's portal, which
  tells programs the colours and fonts, had ended with the last Soul, and nobody started it again.
- After a logout from Soul's menu, the RDP server hears that it was you, so that the app can end instead of connecting again.
  It needs a newer RDP server too, which is not out yet.

## 20261229.7

- A program that asks for full screen on one certain monitor gets that one, also when it asks before its window is open.

## 20261229.6

- Several monitors over RDP: each monitor of the viewer is a screen of its own in Soul, where the viewer has it. Before, all
  of them together were one wide screen. With rdp-kit-server; the extra screens go when the viewer leaves.
- Known: once, right after a login with two monitors, both stayed black; connecting again showed the desktop. The cause is not
  found yet. A program that asks for full screen on one certain monitor gets the first one.

## 20261229.5

- Themes, in the circle's menu: Soul's own look, DOS, Windows 3.1, 95, 2000 and XP, and Solaris after its CDE desktop. A
  list in the menu shows them; it changes at once and is kept. Only colours, edges and fonts, nothing copied. Apps that draw
  their own windows keep their look. A theme is a few lines in `theme.py`.
- Programs can save passwords in the keyring: Soul as your desktop uses the login's own message bus, where the keyring
  answers, and its unlock window comes up in Soul. Before, programs waited two minutes and got nothing. A Soul in a window,
  or beside another desktop, keeps a bus of its own.
- `soul gpu` lists the graphics cards, and `soul gpu nvidia` chooses the one that draws on the computer's own screen, from
  the next login; `soul gpu auto` goes back. When the chosen card is gone or can't start, Soul takes another. Tested on AMD
  and NVIDIA without a screen only: if yours stays dark, Ctrl+Alt+F3, log in, `soul gpu auto`.

## 20261229.4

- The circle's menu sets the dock: small, medium or large icons, and at the left, the bottom or the right. One click, and
  it is kept. Tiles that would not fit on that side get smaller.
- The red sign is there over RDP too, as on a Mac: the screen does go to another place. At the computer itself there is none.
  `UNSEEN` in the rules names programs that light no sign; it took the place of `CARRIERS`.

## 20261229.3

- A red sign in the menu bar while a program records or shares the screen, with the program's name; over a full screen app
  it is only a red dot. A single screenshot does not light it. FreeRDP's shadow server does not either on a screen without
  a monitor, because there it is the screen itself (`CARRIERS` in the rules).
- New code while Soul runs: `Super+R`, or Reload in the circle's menu, loads `compositor.py` as it is saved now. The windows
  stay open. Code that does not load changes nothing, and a message says where the mistake is. Only a change of the core
  still needs a new login; Soul's menu says which of the two is waiting.
- An inspector: `Super+I`, or Inspect in the circle's menu. It shows the pictures Soul draws, how long each takes, how much
  of the screen changed, which windows ask for them, the processor time and memory of Soul and its parts, and the window
  under the pointer, with a frame around it. Its first line says in plain words if something is wrong. Clicks go through
  it. An agent gets the same numbers: `soul ask '{"do": "stats"}'` and `'{"do": "under"}'`.
- A click beside the dock's icons goes to the window behind it; the dock took it before.

## 20261229.2

- The overview closes windows: each picture has an X in its corner, and Delete closes the one with the frame. The overview
  stays open. An app that does not close at once, because it asks to save something, is shown instead.
- `soul nest` works in every terminal of a Soul that the login server started; in some it could not start its display.
  `soul run` in a Soul opens the new one in a window there; it said "Soul already runs".
- A window that is too big for the screen has its title bar below the menu bar when it goes back to its normal size.

## 20261229.1

- The README starts with a short film of Soul in use. CI makes it by itself, from the real Soul, after each green build.
- Soul itself is the same as in 20261228.10.

## 20261228.10

- X11 programs work: they open as windows of Soul, with a title bar that Soul draws (move, minimize, maximize, close; no
  words in it yet). They need Xwayland from your system: `sudo apt install xwayland`, on Fedora
  `sudo dnf install xorg-x11-server-Xwayland`. Programs started with sudo may open windows too. To resize one, hold Super
  and drag with the right button.

## 20261228.9

- Monitors… in Soul's menu, when there are several: choose the main one (it has the bar, the dock and new windows) and on
  which side of it the others are. Soul remembers it in `~/.config/soul/monitors.json`.

## 20261228.8

- The package runs on the computer's own screen too: log in on a text terminal (Ctrl+Alt+F3) and type `soul session`, or
  put Soul on the login screen with `soul entry`. It draws on the graphics card and uses every monitor.
- `soul rdp`, its port 3399 and the two systemd units are gone: rdp-kit's login server (20261228.2 or newer) starts Soul
  itself, on its own port 3388. `rdp-kit-server desktop soul` chooses it.

## 20261228.7

- From the repository: Soul runs on the computer's own screen. `soul entry` prints the file that puts it on the login
  screen, and Ctrl+Alt+F1 to F12 change terminals. The package cannot do this yet.
- Several monitors: the bar, the dock and the circle are on the first one, and a window fills the monitor it is on. A
  window whose monitor was unplugged comes back to the first one.

## 20261228.6

- Overview: all windows as small pictures, by the first button of the dock or the Super (Windows) key alone. Click one, or
  use the arrows and Enter; Escape or a click beside them goes back.
- Soul's menu has Preferences, Lock (Super+L) and Log out, and no terminal any more. Preferences opens your own rules file,
  which holds only what you want different.
- The lock hides everything until your system password is right; it is checked by PAM, and Soul stays locked when the lock
  program ends for any other reason.
- Keyboard grab, both ways: "Take all keys" in the circle's menu gives Soul's window the desktop's shortcuts too, and an app
  in Soul (a remote desktop, a virtual machine) can ask for all keys.
- Fixed: when Soul was updated while it ran, its dock became the new one but its compositor stayed old, and apps were
  missing in the dock. Now a running Soul keeps one version, and its menu says when a new one waits.
- Fixed: a second Soul inside Soul, beside the first or three levels deep, did not start.
- `soul ask` can press a real key: `{"do": "key", "x": 125}`, by its evdev code.

## 20261228.5

- The dock marks an app that runs with a dot. The windows of apps without a place in the dock stand on its right, after a
  line. A click brings a running app to the front, a second click its next window; middle click opens a new window, right
  click lists them.
- Messages (notifications), as on a Mac: a new one shows by itself at the upper right for a few seconds; a click on the
  clock, or Super+N, opens them all on the right side. They are kept in memory only, until Soul ends.
- The menu bar has no window list any more: the dock shows it.

## 20261228.4

- A global menu bar at the top, as on a Mac: Soul's menu, the active app's, the open windows, and the clock. The apps'
  own menus (File, Edit, …) stay in their windows for now.
- The dock is at the bottom, in the middle.
- The circle starts in the upper right corner and controls Soul itself, not the app. Ctrl+Alt+0 opens it, arrows, Enter
  and Escape work in it, and it can be hidden (until Soul starts again).
- Soul's window opens in its real size at once; now and then it was 1280x720 at first.

## 20261228.3

- Soul's own window has a title bar: minimize, maximize, full screen, quit; drag it to move, double-click to maximize.
- The circle controls that window too, and has room for your own shortcuts (`MENU` in the rules).
- Fixed: after a double click on the circle its menu stayed on the screen and did nothing.
- Fixed: `uv run soul` in a checkout, and `soul` in a shell without a login session.

## 20261228.2

The first release: an alpha, for Linux x86_64. (20261228.1 is a tag only: its test run failed, so nothing was published.)

- `uvx soul-desktop run` opens Soul in a window; `soul desktop` with `soul rdp` makes it a desktop over RDP.
- Floating windows with minimize, maximize and full screen, a dock, and a floating circle with the window menu.
- The window rules are Python and reload when saved.
- Agents can list, move, focus and close windows, click, type and take pictures.

Known limits: no X11 apps, no input method, no screen lock; the package draws in software. An agent on the control
socket acts without asking you first. Tested on Debian 13; other systems are untested.

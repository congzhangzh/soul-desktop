# Release notes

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

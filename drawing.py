"""What Soul draws itself with cairo: the title bars' buttons and words, and the small pictures of the layouts. The core
shows them, and the menu bar has the same pictures in the active app's menu."""
import cairo
import gi

gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Pango, PangoCairo  # noqa: E402

BAR, BUTTONS = 28, 68       # as in core.c
TILE = 14                   # a button: close, minimize, full screen, from the left
# The parts of a layout's picture: what windows get, in 12 columns and 8 rows.
LAYOUTS = {
    "left": [(0, 0, 6, 8)], "right": [(6, 0, 6, 8)], "top": [(0, 0, 12, 4)], "bottom": [(0, 4, 12, 4)],
    "top left": [(0, 0, 6, 4)], "top right": [(6, 0, 6, 4)],
    "bottom left": [(0, 4, 6, 4)], "bottom right": [(6, 4, 6, 4)],
    "maximized": [(0, 0, 12, 8)], "fullscreen": [],
    "left & right": [(0, 0, 6, 8), (6, 0, 6, 8)],
    "quarters": [(0, 0, 6, 4), (6, 0, 6, 4), (0, 4, 6, 4), (6, 4, 6, 4)],
}
COLUMNS, CELL_W, CELL_H, EDGE = 4, 50, 38, 6         # of the menu over the green button
MENU_W, MENU_H = 2 * EDGE + COLUMNS * CELL_W, 2 * EDGE + -(-len(LAYOUTS) // COLUMNS) * CELL_H


def ink(c, colour, alpha=1.0):
    c.set_source_rgba(*((colour >> shift & 255) / 255 for shift in (16, 8, 0)), alpha)


def surface(width, height):
    made = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    return made, cairo.Context(made)


def buttons(under, face, over, light, dark, sign):
    """Three rows: of the active title bar, small tiles as in the dock; of the others, flat and pale; and with the
    pointer on them, when the tile under it (1 to 3, or 0) is lighter. A tile's face is two colours, from the upper left
    to the lower right."""
    made, c = surface(BUTTONS, 3 * BAR)
    for row in range(3):
        for i in range(3):
            x, y = 14 + 20 * i, row * BAR + BAR // 2
            left, top = x - TILE // 2, y - TILE // 2
            if row == 1:
                ink(c, light, 0.3)
                c.rectangle(left, top, TILE, TILE)
                c.fill()
            else:
                for colour, box in ((dark, (0, 0, TILE, TILE)), (light, (0, 0, TILE - 1, TILE - 1))):
                    ink(c, colour)
                    c.rectangle(left + box[0], top + box[1], *box[2:])
                    c.fill()
                shade = cairo.LinearGradient(left, top, left + TILE, top + TILE)
                for at, colour in enumerate(over if row == 2 and i + 1 == under else face):
                    shade.add_color_stop_rgb(at, *((colour >> shift & 255) / 255 for shift in (16, 8, 0)))
                c.set_source(shade)
                c.rectangle(left + 1, top + 1, TILE - 2, TILE - 2)
                c.fill()
            ink(c, sign, 0.4 if row == 1 else 1)
            c.set_line_width(1.6)
            for x1, y1, x2, y2 in (((-3, -3, 3, 3), (-3, 3, 3, -3)), ((-3.5, 0, 3.5, 0),), ())[i]:
                c.move_to(x + x1, y + y1)
                c.line_to(x + x2, y + y2)
            c.stroke()
            if i == 2:          # two corners that point away from each other
                for s in (-1, 1):
                    c.move_to(x + 4 * s, y - 4 * s)
                    c.line_to(x + 4 * s, y + 1 * s)
                    c.line_to(x - 1 * s, y - 4 * s)
                    c.close_path()
                c.fill()
    return made


def words(text, colours):
    """A window's title in two rows, in the colour for the active title bar and in the one for the others."""
    def layout(c):
        words = PangoCairo.create_layout(c)
        words.set_font_description(Pango.FontDescription("Sans Bold 10"))
        words.set_text(" ".join(text.split())[:300], -1)
        words.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        words.set_width(600 * Pango.SCALE)
        return words

    _, c = surface(1, 1)
    width, height = layout(c).get_pixel_size()
    made, c = surface(max(1, width), 2 * BAR)
    line = layout(c)
    for row, colour in enumerate(colours):
        ink(c, colour)
        c.move_to(0, row * BAR + (BAR - height) // 2)
        PangoCairo.show_layout(c, line)
    return made


def layout_picture(c, name, x, y, width, height, colour):
    """A screen with the windows of this layout in it."""
    c.set_line_width(1.5)
    ink(c, colour)
    c.rectangle(x + 0.75, y + 0.75, width - 1.5, height - 1.5)
    c.stroke()
    column, row = (width - 6) / 12, (height - 6) / 8
    for left, top, w, h in LAYOUTS[name]:
        c.rectangle(x + 3 + left * column + 0.75, y + 3 + top * row + 0.75, w * column - 1.5, h * row - 1.5)
    ink(c, colour, 0.75)
    c.fill()
    if name == "fullscreen":        # the two corners of its button
        for s in (-1, 1):
            mx, my = x + width / 2, y + height / 2
            c.move_to(mx + 7 * s, my - 6 * s)
            c.line_to(mx + 7 * s, my + 1 * s)
            c.line_to(mx, my - 6 * s)
            c.close_path()
        c.fill()


def layout_menu(chosen, face, light, dark, front, on_front):
    """All of them in a menu; the one under the pointer has the colours of a chosen row."""
    made, c = surface(MENU_W, MENU_H)
    for colour, box in ((dark, (0, 0, MENU_W, MENU_H)), (light, (0, 0, MENU_W - 2, MENU_H - 2)),
                        (face, (2, 2, MENU_W - 4, MENU_H - 4))):
        ink(c, colour)
        c.rectangle(*box)
        c.fill()
    for i, name in enumerate(LAYOUTS):
        x, y = EDGE + i % COLUMNS * CELL_W, EDGE + i // COLUMNS * CELL_H
        if name == chosen:
            ink(c, front)
            c.rectangle(x, y, CELL_W, CELL_H)
            c.fill()
        layout_picture(c, name, x + 7, y + 6, CELL_W - 14, CELL_H - 12, on_front if name == chosen else front)
    return made


def layout_at(x, y):
    """The layout at this place of the menu, or None."""
    column, row = (x - EDGE) // CELL_W, (y - EDGE) // CELL_H
    i = row * COLUMNS + column
    return list(LAYOUTS)[i] if 0 <= column < COLUMNS and row >= 0 and i < len(LAYOUTS) else None


SIGN = 16


def sign(red):
    """Something records: red, or grey when it is only the server of the remote desktop. The same in every theme, with a
    light and a dark ring, to be seen on any colour."""
    made, c = surface(SIGN, SIGN)
    for colour, radius in (0x1F1F24, 8), (0xFFFFFF, 7), (0xE61E1E if red else 0x8A8A92, 5):
        ink(c, colour)
        c.arc(SIGN / 2, SIGN / 2, radius, 0, 7)
        c.fill()
    return made


CROSS = 18          # the close button on the picture of a desktop


def strip(width, height, desks, now, plus):
    """The desktops of one monitor above its overview: their boxes, the shown one with a frame, and a + for one more."""
    made, c = surface(width, height)
    c.set_source_rgba(0, 0, 0, 0.35)
    c.paint()
    x, y, w, h = desks[now]
    c.set_source_rgb(0.86, 0.86, 0.89)
    c.rectangle(x - 3, y - 3, w + 6, h + 6)
    c.fill()
    for box in desks:
        c.set_source_rgb(0.22, 0.25, 0.36)
        c.rectangle(*box)
        c.fill()
    x, y, w, h = plus
    c.set_source_rgba(1, 1, 1, 0.12)
    c.rectangle(*plus)
    c.fill()
    c.set_source_rgb(0.86, 0.86, 0.89)
    arm = max(6, h // 5)
    c.rectangle(x + w // 2 - arm, y + h // 2 - 1, 2 * arm, 2)
    c.rectangle(x + w // 2 - 1, y + h // 2 - arm, 2, 2 * arm)
    c.fill()
    return made


def cross():
    """A round close button."""
    made, c = surface(CROSS, CROSS)
    c.set_source_rgb(0.86, 0.86, 0.89)
    c.arc(CROSS / 2, CROSS / 2, CROSS / 2, 0, 7)
    c.fill()
    c.set_source_rgb(0.13, 0.13, 0.15)
    c.set_line_width(1.6)
    for way in (1, -1):
        c.move_to(CROSS / 2 - 3.5, CROSS / 2 - 3.5 * way)
        c.line_to(CROSS / 2 + 3.5, CROSS / 2 + 3.5 * way)
    c.stroke()
    return made

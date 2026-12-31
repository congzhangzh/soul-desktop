"""Chinese, Japanese, Korean: IBus, the system's own input method, with those of its engines that are installed. Soul
starts it and switches it; the core brings it the keys and shows its list of words. Its settings stay as they are."""
import os

PLACES = "/usr/libexec/ibus-ui-gtk3", "/usr/lib/ibus/ibus-ui-gtk3", "/usr/libexec/ibus/ibus-ui-gtk3"
# What its package brings, its name in IBus, the sign in the bar; in the order of Super+Space.
ENGINES = ("libpinyin", "libpinyin", "中"), ("mozc", "mozc-on", "あ"), ("hangul", "hangul", "한")


def command():
    """What starts it; None without one, or when it is too old to speak to Wayland this way."""
    for place in PLACES:
        try:
            with open(place, "rb") as f:
                if b"zwp_input_method_manager_v2" in f.read():
                    return place, "--enable-wayland-im", "--exec-daemon", "--daemon-args", "--xim --panel disable"
        except OSError:
            pass
    return None


def languages():
    """{engine: its sign}, letters first; {} when none of the three languages is installed."""
    found = {name: sign for file, name, sign in ENGINES if os.path.exists(f"/usr/share/ibus/component/{file}.xml")}
    # Mozc writes letters too, and leaves the keyboard's layout alone; but IBus crashes when Mozc comes right after
    # Hangul: each has an "InputMode" of its own kind, and its panel stops at that
    letters = "mozc-off" if "mozc-on" in found and "hangul" not in found else "xkb:us::eng"
    return {letters: "A"} | found if found else {}

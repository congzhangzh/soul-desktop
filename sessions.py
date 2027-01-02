"""The desktops that a person can choose on the login screen: Soul, and each Wayland desktop that describes itself in a
file of a system folder, as GNOME, Plasma and Sway do. login.py, which is root, takes only a name of this list."""
import configparser
import glob
import os
import shlex
import shutil

FOLDERS = "/usr/local/share/wayland-sessions", "/usr/share/wayland-sessions"
PATH = "/usr/local/bin:/usr/bin:/bin:/usr/local/games:/usr/games"


def read(path):
    """(its name for people, its command, what it calls itself), or None: not for the list, or broken."""
    file = configparser.RawConfigParser(strict=False, delimiters="=", comment_prefixes="#")
    try:
        file.read(path, encoding="utf-8")
        entry = file["Desktop Entry"]
        if "true" in (entry.get("Hidden", "").lower(), entry.get("NoDisplay", "").lower()):
            return None
        command = [word.replace("%%", "%") for word in shlex.split(entry["Exec"]) if not (len(word) == 2 and
                   word[0] == "%" and word != "%%")]
        if all(shutil.which(program, path=PATH) for program in (command[0], entry.get("TryExec") or command[0])):
            return entry["Name"], command, ":".join(filter(None, entry.get("DesktopNames", "").split(";")))
    except (OSError, ValueError, KeyError, IndexError, configparser.Error):
        pass
    return None


def sessions():
    """{"soul": None, "gnome": (name, command, calls itself), …}; Soul is always there, and first."""
    found = {}
    for folder in FOLDERS:          # the first folder wins, as everywhere on Linux
        for path in glob.glob(f"{glob.escape(folder)}/*.desktop"):
            found.setdefault(os.path.basename(path)[:-len(".desktop")], path)
    found.pop("soul", None)
    known = {name: entry for name, path in found.items() if (entry := read(path))}
    return {"soul": None} | dict(sorted(known.items(), key=lambda item: item[1][0].lower()))

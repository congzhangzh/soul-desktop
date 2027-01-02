"""soul dm: the display managers of this computer, the programs that greet you on its screen: GDM, SDDM, Soul's own.
  soul dm            who greets you now and after the next start, and who else is here
  soul dm NAME       that one from now on: soul, gdm, sddm, ... If it does not come up, the one before it returns.
It works over ssh and on a text terminal (Ctrl+Alt+F3), so it is the way back when a login screen is broken. systemd's
graphical.target starts display-manager.service, a link to the chosen one. Debian also writes the choice in a file, and
its packages set the link again from that file at each update; this keeps both the same."""
import glob
import os
import shutil
import subprocess
import sys
import time

LINK = "/etc/systemd/system/display-manager.service"
DEBIAN = "/etc/X11/default-display-manager"
UNITS = "/etc/systemd/system", "/usr/local/lib/systemd/system", "/usr/lib/systemd/system", "/lib/systemd/system"
KNOWN = {"gdm", "gdm3", "sddm", "lightdm", "lxdm", "xdm", "wdm", "slim", "greetd", "ly", "plasmalogin", "soul-login"}
PROGRAMS = "/usr/sbin:/usr/bin:/sbin:/bin:/usr/local/sbin:/usr/local/bin"


def said(*command):
    try:
        done = subprocess.run(command, capture_output=True, encoding="utf-8", errors="replace", timeout=20)
        return done.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def text(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read().strip()
    except OSError:
        return ""


def managers():
    """{"gdm": its unit's file, …}, by the names that people say."""
    found = {}
    for folder in UNITS:
        for path in sorted(glob.glob(f"{folder}/*.service")):
            unit, real = os.path.basename(path)[:-len(".service")], os.path.realpath(path)
            ours = unit in KNOWN or "Alias=display-manager.service" in text(path)
            if ours and path != LINK and os.path.isfile(real):
                found.setdefault(spoken(unit), real)
    return found


def spoken(unit):
    return {"soul-login": "soul", "gdm3": "gdm"}.get(unit, unit)


def chosen():
    """Who greets after the next start, and who Debian's packages believe it is; None where nothing is said."""
    unit = os.path.basename(os.path.realpath(LINK)) if os.path.islink(LINK) else ""
    file = os.path.basename(text(DEBIAN))
    return spoken(unit[:-len(".service")]) if unit.endswith(".service") else None, spoken(file) if file else None


def unit_of(name):
    return os.path.basename(managers()[name])


def state(name):
    return said("systemctl", "is-active", unit_of(name))


def graphical():
    return said("systemctl", "get-default") in ("graphical.target", "")


def look():
    """For soul doctor: (what it saw,) when all is well, else (what is wrong, what repairs it)."""
    here, (link, file) = managers(), chosen()
    others = [name for name in here if name != link]
    way_out = [f"soul dm {others[0]}"] if others else ["systemctl status display-manager"]
    if not here:
        return ("none: this computer starts with a text login",)
    if link not in here:
        return "none is chosen: the computer starts with a text login", *(f"soul dm {name}" for name in here)
    if os.path.exists(DEBIAN) and file != link:
        return f"{link} greets you, but the next update of a package can change that to {file or 'another'}", \
            f"soul dm {link}"
    if graphical() and (now := state(link)) not in ("active", "activating", ""):
        return f"{link} is chosen and does not run ({now})", *way_out
    also = f"; here too: {', '.join(others)} (soul dm NAME)" if others else ""
    return (f"{link} greets you{also}",)


def show():
    here, (link, _) = managers(), chosen()
    for name in here:
        print(f"{'*' if name == link else ' '} {name:12} {'runs' if (now := state(name)) == 'active' else now}")
    if not here:
        print("no display manager is here")
    if "soul" not in here:
        print("  Soul's own comes with its Debian package: https://github.com/congzhangzh/soul-desktop/releases")
    words, *repair = look()
    print(f"\n{words}")
    for line in repair:
        print(f"  {line}")
    if here and not graphical():
        print("This computer starts with a text login. For a login screen: sudo systemctl set-default graphical.target")
    if len(here) > 1:
        print("\n* greets you after each start. To change it: soul dm NAME")


def on_screen():
    """The sessions with pictures on the computer's own screen: {number: what logind says}. Not one on a text terminal:
    that is where somebody repairs this."""
    found = {}
    for line in said("loginctl", "list-sessions", "--no-legend", "--no-pager").splitlines():
        number = line.split()[0]
        wanted = (f"--property={what}" for what in ("Class", "Name", "Seat", "State", "Type"))     # no list with commas
        lines = said("loginctl", "show-session", number, *wanted).splitlines()
        about = dict(part.split("=", 1) for part in lines if "=" in part)
        if about.get("Seat") == "seat0" and about.get("State") != "closing" and about.get("Type") != "tty":
            found[number] = about
    return found


def choose(name, unit):
    """What systemd and Debian's packages read at the next start and at the next update."""
    stem = unit[:-len(".service")]
    if os.path.isdir("/usr/share/debconf"):
        for program in (f"{stem}3", stem):          # Debian's gdm3.service is a link to gdm.service
            if path := shutil.which(program, path=PROGRAMS):
                os.makedirs(os.path.dirname(DEBIAN), exist_ok=True)
                with open(f"{DEBIAN}.new", "w", encoding="utf-8") as f:
                    f.write(path + "\n")
                os.replace(f"{DEBIAN}.new", DEBIAN)
                package = said("dpkg", "-S", path).split(":")[0]
                if package and shutil.which("debconf-set-selections"):      # so that dpkg-reconfigure shows the same
                    subprocess.run(["debconf-set-selections"], encoding="utf-8",
                                   input=f"{package} shared/default-x-display-manager select {package}\n")
                break
    if os.path.lexists(f"{LINK}.new"):
        os.unlink(f"{LINK}.new")
    os.symlink(managers()[name], f"{LINK}.new")
    os.replace(f"{LINK}.new", LINK)
    subprocess.run(["systemctl", "daemon-reload"])


def start(unit):
    """Starts it, and says if its login screen came and stayed."""
    before = set(on_screen())
    subprocess.run(["systemctl", "reset-failed", unit], capture_output=True)
    subprocess.run(["systemctl", "start", unit])
    end = time.monotonic() + 30
    while time.monotonic() < end:
        time.sleep(1)
        if came := set(on_screen()) - before:
            time.sleep(8)       # a broken one comes and goes
            return bool(came & set(on_screen())) and said("systemctl", "is-active", unit) == "active"
    return False


def change(name):
    here, (old, _) = managers(), chosen()
    unit = unit_of(name)
    choose(name, unit)
    print(f"{name} greets you from the next start on", flush=True)
    if state(name) == "active":
        return
    if people := [about["Name"] for about in on_screen().values() if about.get("Class") == "user"]:
        print(f"Now {' and '.join(people)} is logged in at the screen. To have {name} at once: log out there, then the "
              f"same command again")
        return
    running = [other for other in here if other != name and state(other) in ("active", "activating")]
    for other in running:
        subprocess.run(["systemctl", "stop", unit_of(other)])
    if start(unit):
        print(f"{name} is on the screen now")
        return
    print(f"{name} did not come up. Its last words:")
    print(said("journalctl", "-u", unit, "-n", "8", "-o", "cat", "--no-pager"))
    back = old if old in here and old != name else next(iter(running), None)
    subprocess.run(["systemctl", "stop", unit])
    if not back:
        sys.exit(1)
    choose(back, unit_of(back))
    print(f"{back} again:", "it is on the screen" if start(unit_of(back)) else "it does not come up either")
    sys.exit(1)


if __name__ == "__main__":
    if len(sys.argv) > 2 or sys.argv[1:] and sys.argv[1].startswith("-"):
        sys.exit(__doc__)
    if not shutil.which("systemctl"):
        sys.exit("no systemd here: this computer chooses its display manager in another way")
    if not sys.argv[1:]:
        show()
    elif spoken(sys.argv[1]) not in managers():
        sys.exit(f"{sys.argv[1]} is not here; these are: {', '.join(managers()) or 'none'}")
    elif os.getuid():
        os.execvp("sudo", ["sudo", "/usr/bin/python3", "-I", os.path.realpath(__file__), sys.argv[1]])
    else:
        change(spoken(sys.argv[1]))

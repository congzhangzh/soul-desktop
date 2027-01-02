"""Soul beside GDM, GNOME and SDDM on a real screen, in a virtual machine (vm.py); Soul comes as its Debian package.
  python3 test/dm-vm.py FOLDER PART [PICTURE_FOLDER]     FOLDER: vmlinuz, initrd, disk with /root/soul.deb
PART gnome: the choice of desktops on the login screen; change: soul dm, an update of GDM, a broken login screen."""
import os
import re
import sys
import tempfile
import time

from vm import Machine

FOLDER, PART = sys.argv[1:3]
SHOTS = sys.argv[3] if len(sys.argv) > 3 else None
CHOICE = "cat /etc/X11/default-display-manager; readlink -f /etc/systemd/system/display-manager.service"
SOUL = ["/usr/sbin/soul-login", "/usr/lib/systemd/system/soul-login.service"]


def install(what):
    return vm.root(f"DEBIAN_FRONTEND=noninteractive dpkg -i {what} 2>&1 | tail -4; echo code ${{PIPESTATUS[0]}}", 60)


def soul(words, seconds=60):
    return vm.root(f"HOME=/root soul {words} 2>&1", seconds)


def choice():
    return [line for line in vm.root(CHOICE).split() if line.startswith("/")]


def greeter():
    """The user of the login screen that is shown."""
    for line in vm.root("loginctl list-sessions --no-legend --no-pager").splitlines():
        if "seat0" not in line:
            continue
        about = vm.root(f"loginctl show-session {line.split()[0]} -p Class -p Active -p Service")
        if "Class=greeter" in about and "Active=yes" in about:
            return re.search("Service=(.*)", about)[1]
    return ""


def gnome_part():
    check("the login screen shows a choice of desktops", lambda: "gnome" in vm.root(
        "cd /usr/lib/soul-desktop/soul_desktop && python3 -c 'import sessions; print(*sessions.sessions())'"))
    vm.key("right")
    vm.picture("gnome-chosen")
    vm.type("anna-secret-1")
    vm.key("ret")
    check("GNOME opens for Anna", lambda: vm.of("anna", "gnome-shell"), 40)
    check("and it has the screen", lambda: (now := vm.session("anna")).get("Active") == "yes"
          and now.get("Desktop") == "gnome" and now.get("Class") == "user", 20)
    print("  ", vm.session("anna"))
    check("no Soul runs", lambda: not vm.of("anna"), 2)
    check("its shell is ready", lambda: "true" in vm.root(
        "su anna -s /bin/sh -c 'DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$(id -u)/bus gdbus call --session "
        "--dest org.freedesktop.DBus --object-path / --method org.freedesktop.DBus.NameHasOwner org.gnome.Shell'"), 40)
    time.sleep(3)
    vm.picture("gnome-in")
    locked = ("loginctl lock-sessions; sleep 3; for s in $(loginctl list-sessions --no-legend | awk '$3 == \"anna\" "
              "{print $1}'); do loginctl show-session $s -p LockedHint; done; systemctl is-active gdm")
    print("   can GNOME lock its screen without GDM?", re.findall("LockedHint=(yes|no)", vm.root(locked)))
    vm.picture("gnome-locked")
    vm.root("loginctl unlock-sessions; su anna -s /bin/sh -c 'export XDG_RUNTIME_DIR=/run/user/$(id -u); export "
            "DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; gnome-session-quit --logout --no-prompt --force'")
    check("she logs out of GNOME: Soul's login screen is back", vm.field, 40)
    vm.picture("gnome-out")
    vm.type("anna-secret-1")
    vm.key("ret")
    check("the next time GNOME is chosen already", lambda: vm.of("anna", "gnome-shell"), 40)
    vm.root("loginctl terminate-user anna")
    check("her session is ended from outside: the login screen is back", vm.field, 40)
    vm.key("left")
    vm.type("anna-secret-1")
    vm.key("ret")
    check("and one key brings Soul", lambda: vm.of("anna", "dock[.]py") and not vm.field(), 40)
    time.sleep(3)
    vm.picture("soul-in")
    check("as the session of its name", lambda: vm.session("anna").get("Desktop") == "soul", 5)


def change_part():
    said = install("/root/gdm3*.deb")
    check("GDM's package is installed again, as an update does", lambda: "code 0" in said, 1)
    print("  ", choice())
    check("Soul is still the one", lambda: choice() == SOUL, 1)
    vm.root("DEBIAN_FRONTEND=noninteractive dpkg-reconfigure gdm3 2>&1", 40)
    check("also after dpkg-reconfigure gdm3", lambda: choice() == SOUL, 1)
    check("and its login screen never left", vm.field, 5)
    vm.root("mv /usr/lib/soul-desktop/soul_desktop/lock.py /root/lock.py; systemctl kill -s KILL soul-login; "
            "pkill -KILL -u soul-login")
    check("a broken login screen gives up", lambda: "failed" in vm.root("systemctl is-failed soul-login"), 75)
    check("and a text login is there", lambda: "active" in vm.root("systemctl is-active getty@tty1").split(), 5)
    vm.picture("change-text")
    print(soul("dm"))
    check("soul dm says what to do", lambda: "soul dm gdm" in soul("dm"), 1)
    print(soul("dm gdm"))
    check("soul dm gdm: GDM is on the screen", lambda: "gdm" in greeter(), 5)
    check("and after the next start", lambda: choice()[0] == "/usr/sbin/gdm3" and "gdm" in choice()[1], 1)
    vm.picture("change-gdm")
    said = soul("dm soul", 90)
    print(said)
    check("soul dm soul while Soul is broken: GDM returns by itself", lambda: "gdm again" in said and "gdm" in greeter()
          and "gdm" in choice()[1], 5)
    vm.root("mv /root/lock.py /usr/lib/soul-desktop/soul_desktop/lock.py")
    print(soul("dm sddm"))
    check("SDDM too", lambda: "sddm" in greeter() and choice()[0] == "/usr/bin/sddm", 5)
    vm.picture("change-sddm")
    print(soul("dm soul"))
    check("and back to Soul", lambda: vm.field() and choice() == SOUL, 20)
    print(soul("doctor | grep -A3 'Display manager'"))
    print(vm.root("DEBIAN_FRONTEND=noninteractive dpkg -r soul-desktop 2>&1", 60))
    check("Soul's package is removed: another one greets after the next start", lambda: "soul" not in "".join(choice())
          and len(choice()) == 2, 2)
    print("  ", choice())


with tempfile.TemporaryDirectory(dir=os.path.expanduser("~/tmp"), prefix="soul-dm-vm-") as place:
    vm = Machine(FOLDER, place, memory="3G", shots=SHOTS)
    check = vm.check
    try:
        check("the computer starts with GDM", lambda: "gdm" in greeter(), 90)
        print("  ", vm.root("dpkg-query -W gdm3 gnome-shell sddm systemd").split())
        said = install("/root/soul.deb")
        print(said)
        check("Soul's package is installed", lambda: "code 0" in said, 1)
        check("and GDM stays, nobody asked for a change", lambda: "gdm" in choice()[1] and "gdm" in greeter(), 1)
        print(soul("dm"))
        said = soul("dm soul", 70)
        print(said)
        check("soul dm soul: its login screen is there", lambda: "on the screen now" in said and vm.field(), 10)
        check("and after the next start", lambda: choice() == SOUL, 1)
        vm.picture(f"{PART}-login")
        if not vm.failed:
            {"gnome": gnome_part, "change": change_part}[PART]()
        if vm.failed:
            print(vm.root("journalctl -b --no-pager -o cat -u soul-login -n 30; loginctl --no-pager; "
                          "systemctl --no-pager --failed; journalctl -b --no-pager -p warning | tail -30"))
    finally:
        vm.qemu.terminate()
        vm.qemu.wait()
print(len(vm.failed), "failed")
sys.exit(bool(vm.failed))

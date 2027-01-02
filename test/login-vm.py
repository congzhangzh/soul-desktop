"""The display manager on a real screen: a virtual machine starts, this types on its keyboard and looks at its screen.
  python3 test/login-vm.py FOLDER [PICTURE_FOLDER]     FOLDER: vmlinuz, initrd, disk; the disk is not changed
Inside, the kernel's serial line has a shell of root (systemd.debug_shell), for the questions a picture cannot answer.
Needs qemu-system-x86_64 and /dev/kvm."""
import base64
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time

FOLDER = sys.argv[1]
SHOTS = sys.argv[2] if len(sys.argv) > 2 else None
ROUNDS = int(os.environ.get("ROUNDS", "10"))        # a switch of the screen can get lost in the moment of a log out
GREY = (179, 179, 187)
failed, began = [], time.monotonic()


def near(a, b, by=14):
    return all(abs(x - y) <= by for x, y in zip(a, b, strict=True))


class Machine:
    def __init__(self, folder, at):
        append = ("root=/dev/vda rw console=ttyS0 quiet systemd.debug_shell=ttyS0 systemd.show_status=0 "
                  "systemd.mask=serial-getty@ttyS0.service")
        self.at = at
        self.qemu = subprocess.Popen([
            "qemu-system-x86_64", "-accel", "kvm", "-cpu", "host", "-smp", "2", "-m", "2G", "-nodefaults", "-snapshot",
            "-kernel", f"{folder}/vmlinuz", "-initrd", f"{folder}/initrd", "-append", append,
            "-drive", f"file={folder}/disk,format=raw,if=virtio", "-vga", "virtio", "-display", "none",
            "-device", "virtio-keyboard-pci", "-device", "virtio-tablet-pci",
            "-chardev", f"socket,id=line,path={at}/line,server=on,wait=off", "-serial", "chardev:line",
            "-qmp", f"unix:{at}/qmp,server=on,wait=off"], env=os.environ | {"TMPDIR": at})
        self.qmp, self.line = self.connect("qmp"), self.connect("line")
        self.answers = self.qmp.makefile(encoding="utf-8")
        self.answers.readline()
        self.tell("qmp_capabilities")
        self.heard, self.count = "", 0

    def connect(self, name):
        for _ in range(100):
            try:
                door = socket.socket(socket.AF_UNIX)
                door.connect(f"{self.at}/{name}")
                return door
            except OSError:
                time.sleep(0.1)
        sys.exit("qemu did not start")

    def tell(self, what, **more):
        self.qmp.sendall(json.dumps({"execute": what, "arguments": more}).encode())
        while "return" not in (answer := json.loads(self.answers.readline())):
            if "error" in answer:
                raise RuntimeError(answer["error"])

    def picture(self, name=None):
        path = f"{self.at}/shot.ppm"
        self.tell("screendump", filename=path)
        with open(path, "rb") as f:
            data = f.read()
        kind, size, _, pixels = data.split(b"\n", 3)
        wide, high = map(int, size.split())
        if name and SHOTS:
            with open(f"{SHOTS}/{name}.ppm", "wb") as f:
                f.write(data)
        return lambda x, y: tuple(pixels[(y * wide + x) * 3:(y * wide + x) * 3 + 3]), wide, high

    def key(self, *names):
        self.tell("send-key", keys=[{"type": "qcode", "data": n} for n in names])
        time.sleep(0.12)

    def type(self, text):
        for letter in text:
            self.key({"-": "minus", " ": "spc"}.get(letter, letter))

    def root(self, command, seconds=15):
        """What a command says, run by root inside."""
        self.count += 1
        mark = f"end-{self.count}"
        self.line.settimeout(seconds)
        self.line.sendall(f"\n{command}; echo {mark[:3]}''{mark[3:]}\n".encode())
        text = ""
        try:
            while mark not in text:
                text += self.line.recv(65536).decode("utf-8", "replace")
        except TimeoutError:
            print(f"   the shell inside gave no answer to: {command[:80]}")
        # signs for a terminal: the shell's colours, and from systemd 263 on who runs what
        text = re.sub(r"\x1b\[[?0-9;:]*[a-zA-Z]|\x1b\][^\x1b\x07]*(\x1b\\|\x07)", "", text)
        return text.replace("\r", "").split(mark)[0].split(f"echo {mark[:3]}''{mark[3:]}\n")[-1]


def wait(ready, seconds):
    end = time.monotonic() + seconds
    while not (good := ready()) and time.monotonic() < end:
        time.sleep(0.3)
    return good


def check(what, ready, seconds=10):
    good = wait(ready, seconds)
    print("PASS" if good else "FAIL", f"{time.monotonic() - began:5.1f} s ", what, flush=True)
    if not good:
        failed.append(what)
        vm.picture(f"failed-{len(failed)}")


def field():
    """The grey field for the password, below the middle."""
    pixel, wide, high = vm.picture()
    return wide > 700 and any(near(pixel(wide // 2 + 60, y), GREY) for y in range(high // 2, high - 40, 3))


def red():
    pixel, wide, high = vm.picture()
    return any(r - b > 60 for y in range(high // 2, high - 40, 2) for x in range(wide // 2 - 60, wide // 2 + 60)
               for r, _, b in [pixel(x, y)])


def of(user, what="compositor[.]py"):
    return re.findall(r"^\d+$", vm.root(f"pgrep -u {user} -f '{what}'"), re.M)


def session(user):
    """What logind knows of this user's login on the screen."""
    for line in vm.root("loginctl list-sessions --no-legend --no-pager").splitlines():
        if user in line.split() and "seat0" in line:
            shown = vm.root(f"loginctl show-session {line.split()[0]} -p Active -p Class -p Type -p TTY -p Service")
            return dict(part.split("=", 1) for part in shown.split() if "=" in part)
    return {}


SPY = r"""
import ctypes, os, select, subprocess
found = subprocess.run(["pgrep", "-u", "anna", "-f", "python3.*compositor[.]py"], capture_output=True, text=True)
pid = int(found.stdout.split()[-1])
there = os.pidfd_open(pid); mine = []
for n in os.listdir(f"/proc/{pid}/fd"):
    if "/dev/input/event" in os.readlink(f"/proc/{pid}/fd/{n}"):
        mine.append(ctypes.CDLL(None).syscall(438, there, int(n), 0))
print("holds", len(mine), flush=True)
heard = 0; gone = 0
while mine:
    for f in select.select(mine, [], [])[0]:
        try:
            heard += len(os.read(f, 4096)) // 24
        except BlockingIOError:
            pass
        except OSError as e:
            gone += 1; mine.remove(f)
        print("heard", heard, "taken back", gone, flush=True)
"""

OPEN = ("su anna -s /bin/sh -c 'for f in /dev/dri/* /dev/input/event* /dev/tty[0-9] /dev/fb* /dev/vcs*;"
        " do [ -c $f ] && (: < $f) 2>/dev/null && echo open: $f; done'")

with tempfile.TemporaryDirectory(dir=os.path.expanduser("~/tmp"), prefix="soul-login-vm-") as place:
    vm = Machine(FOLDER, place)
    try:
        check("the computer starts, and the login screen comes", field, 60)
        vm.picture("vm-login")
        print("  ", vm.root("systemd-analyze time | head -2; uname -r; dpkg-query -W systemd libgtk-4-1").strip())
        greeter = session("soul-login")
        print("  ", greeter)
        check("the login screen is a session of its own on the screen", lambda: greeter.get("Class") == "greeter"
              and greeter.get("Active") == "yes")
        check("nothing that is drawn runs as root",
              lambda: of("soul-login") and not of("root", "python3.*compositor[.]py"))
        vm.type("not it")
        vm.key("ret")
        check("a wrong password is refused", lambda: red() and field())
        vm.picture("vm-wrong")
        check("and nobody is in", lambda: not of("anna"))
        vm.type("anna-secret-1")
        vm.key("ret")
        check("the right one opens Anna's desktop", lambda: of("anna", "dock[.]py") and not field(), 25)
        time.sleep(2)
        vm.picture("vm-anna")
        hers = session("anna")
        print("  ", hers)
        check("her session has the screen", lambda: hers.get("Active") == "yes" and hers.get("Class") == "user")
        check("the login screen is gone", lambda: not of("soul-login"))
        check("she may open the screen herself", lambda: "open: /dev/dri/card0" in vm.root(OPEN), 1)
        vm.root(f"echo {base64.b64encode(SPY.encode()).decode()} | base64 -d > /run/spy.py")
        vm.root("(setsid python3 /run/spy.py > /run/spy 2>&1 &)")
        check("a program that keeps her keyboard open hears her keys",
              lambda: vm.type("abc") or re.search("heard [1-9]", vm.root("cat /run/spy")))     # and so does her desktop
        vm.root("su anna -s /bin/sh -c 'XDG_RUNTIME_DIR=/run/user/$(id -u) SOUL_STATE=/run/user/$(id -u)/soul-session "
                "bash /opt/soul/soul_desktop/soul stop' > /run/stop 2>&1")
        check("she logs out: the login screen is back", lambda: not of("anna") and field(), 25)
        before = vm.root("tail -1 /run/spy").strip()
        check("now she can open no screen, no keyboard and no terminal", lambda: "open:" not in vm.root(OPEN), 1)
        vm.key("down")
        vm.picture("vm-bob")
        vm.type("bob-secret-2")
        after = vm.root("tail -1 /run/spy").strip()
        print("  ", before, "→", after)
        check("her kept keyboard hears nothing of Bob's password", lambda: before == after and "heard" in after
              and after.endswith("taken back " + vm.root("head -1 /run/spy").split()[-1]))
        vm.key("ret")
        check("Bob comes in after her", lambda: of("bob", "dock[.]py") and not of("anna"), 25)
        time.sleep(1)
        vm.picture("vm-bob-in")
        vm.root("pkill -KILL -u bob -f compositor.py")
        check("his desktop crashes: the login screen is back", lambda: not of("bob") and field(), 25)
        old = of("soul-login")
        vm.root("systemctl kill -s KILL soul-login")
        check("the display manager is killed: it comes back by itself, with a new login screen",
              lambda: (new := of("soul-login")) and not set(new) & set(old) and field(), 25)
        vm.type("anna-secret-1")
        vm.key("ret")
        check("and one can log in there", lambda: of("anna", "dock[.]py") and not field(), 25)
        for count in range(ROUNDS):
            if not wait(lambda: of("anna", "compositor[.]py") and not field(), 15):
                break
            vm.root("pkill -TERM -u anna -f compositor.py")
            if not wait(lambda: not of("anna") and field(), 15):
                break
            time.sleep(0.2)
            vm.type("anna-secret-1")
            vm.key("ret")
            count += 1
        check(f"out and in again, {ROUNDS} times", lambda: count == ROUNDS and of("anna", "dock[.]py"), 15)
        lost = vm.root("journalctl -b -o cat -u systemd-logind | grep -c 'without a registered session'").strip()
        print("  ", count, "times, switches the kernel dropped:", lost)
        log = vm.root("journalctl -b --no-pager -o cat -u soul-login; journalctl -b --no-pager -o cat | grep -c secret")
        check("no password is in the journal", lambda: log.strip().endswith("0"))
        check("no error of the display manager", lambda: "Traceback" not in log and "Error" not in log)
        if failed:
            print(log[-3000:])
            print(vm.root("loginctl --no-pager; systemctl --no-pager --failed; cat /run/spy /run/stop; "
                          "journalctl -b --no-pager -p warning | tail -40; ps -eo user,pid,ppid,args | tail -30"))
    finally:
        vm.qemu.terminate()
        vm.qemu.wait()
print(len(failed), "failed")
sys.exit(bool(failed))

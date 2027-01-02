"""A virtual machine for the tests of the login screen: it types on its keyboard and looks at its screen.
Inside, the kernel's serial line has a shell of root (systemd.debug_shell), for the questions a picture cannot answer.
Needs qemu-system-x86_64 and /dev/kvm."""
import json
import os
import re
import socket
import subprocess
import sys
import time

GREY = (179, 179, 187)


def near(a, b, by=14):
    return all(abs(x - y) <= by for x, y in zip(a, b, strict=True))


def wait(ready, seconds):
    end = time.monotonic() + seconds
    while not (good := ready()) and time.monotonic() < end:
        time.sleep(0.3)
    return good


class Machine:
    def __init__(self, folder, at, memory="2G", shots=None):
        append = ("root=/dev/vda rw console=ttyS0 quiet systemd.debug_shell=ttyS0 systemd.show_status=0 "
                  "systemd.mask=serial-getty@ttyS0.service")
        self.at, self.shots = at, shots
        self.qemu = subprocess.Popen([
            "qemu-system-x86_64", "-accel", "kvm", "-cpu", "host", "-smp", "2", "-m", memory, "-nodefaults",
            "-snapshot", "-kernel", f"{folder}/vmlinuz", "-initrd", f"{folder}/initrd", "-append", append,
            "-drive", f"file={folder}/disk,format=raw,if=virtio", "-vga", "virtio", "-display", "none",
            "-device", "virtio-keyboard-pci", "-device", "virtio-tablet-pci",
            "-chardev", f"socket,id=line,path={at}/line,server=on,wait=off", "-serial", "chardev:line",
            "-qmp", f"unix:{at}/qmp,server=on,wait=off"], env=os.environ | {"TMPDIR": at})
        self.qmp, self.line = self.connect("qmp"), self.connect("line")
        self.answers = self.qmp.makefile(encoding="utf-8")
        self.answers.readline()
        self.tell("qmp_capabilities")
        self.count, self.failed, self.began = 0, [], time.monotonic()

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
        if name and self.shots:
            with open(f"{self.shots}/{name}.ppm", "wb") as f:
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

    def check(self, what, ready, seconds=10):
        good = wait(ready, seconds)
        print("PASS" if good else "FAIL", f"{time.monotonic() - self.began:5.1f} s ", what, flush=True)
        if not good:
            self.failed.append(what)
            self.picture(f"failed-{len(self.failed)}")

    def field(self):
        """The grey field for the password, below the middle."""
        pixel, wide, high = self.picture()
        return wide > 700 and any(near(pixel(wide // 2 + 60, y), GREY) for y in range(high // 2, high - 40, 3))

    def red(self):
        pixel, wide, high = self.picture()
        return any(r - b > 60 for y in range(high // 2, high - 40, 2) for x in range(wide // 2 - 60, wide // 2 + 60)
                   for r, _, b in [pixel(x, y)])

    def of(self, user, what="compositor[.]py"):
        return re.findall(r"^\d+$", self.root(f"pgrep -u {user} -f '{what}'"), re.M)

    def session(self, user):
        """What logind knows of this user's login on the screen."""
        for line in self.root("loginctl list-sessions --no-legend --no-pager").splitlines():
            if user in line.split() and "seat0" in line:
                wanted = " ".join(f"-p {what}" for what in ("Active", "Class", "Type", "TTY", "Desktop"))
                shown = self.root(f"loginctl show-session {line.split()[0]} {wanted}")
                return dict(part.split("=", 1) for part in shown.split() if "=" in part)
        return {}

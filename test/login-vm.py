"""The display manager on a real screen: a virtual machine starts, this types on its keyboard and looks at its screen.
  python3 test/login-vm.py FOLDER [PICTURE_FOLDER]     FOLDER: vmlinuz, initrd, disk; the disk is not changed
The machine itself is vm.py."""
import base64
import os
import re
import sys
import tempfile
import time

from vm import Machine, wait

FOLDER = sys.argv[1]
SHOTS = sys.argv[2] if len(sys.argv) > 2 else None
ROUNDS = int(os.environ.get("ROUNDS", "10"))        # a switch of the screen can get lost in the moment of a log out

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
    vm = Machine(FOLDER, place, shots=SHOTS)
    check, field, red, of, session, failed = vm.check, vm.field, vm.red, vm.of, vm.session, vm.failed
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
                "soul stop' > /run/stop 2>&1")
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

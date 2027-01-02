"""The display manager, in a container and as root: the login screen, a wrong and a right password, log out, the next
user. Without a screen of its own (SOUL_SEAT=none); test/login.sh prepares the container.
  python3 test/login.py SOUL_FOLDER [PICTURE_FOLDER]      exit 1 when one check fails"""
import json
import os
import pwd
import subprocess
import sys
import time

from hands import GREY, Soul, still, tiles, wait

HOME, PASSWORDS = sys.argv[1], {"anna": "anna-secret-1", "bob": "bob-secret-2"}
failed = []


class There(Soul):
    """A Soul that somebody else started, here the display manager."""

    def __init__(self, user):
        self.run = f"/run/user/{pwd.getpwnam(user).pw_uid}"
        self.state = f"{self.run}/soul"

    def display(self):
        return f"{self.run}/{super().display()}"        # root's programs look in root's own folder


def check(what, ready, seconds=10):
    good = wait(ready, seconds)
    print("PASS" if good else "FAIL", what, flush=True)
    if not good:
        failed.append(what)


def running(user, what="compositor.py"):
    found = subprocess.run(["pgrep", "-u", user, "-f", what], capture_output=True, text=True, encoding="utf-8")
    return found.stdout.split()


def keys(soul, *words):
    subprocess.run(["wtype", *words], env=os.environ | {"WAYLAND_DISPLAY": soul.display()}, check=True)
    time.sleep(0.3)


def field(soul):
    """Is the field for the password there, and may one type into it?"""
    pixel, wide, high = soul.picture()
    return any(pixel(wide // 2 - 40, y) == GREY for y in range(high // 2, high))


def knock(**wish):
    """What the display manager says to this wish, as the login screen sends it."""
    return subprocess.run(["python3", "-c", "import json, socket, sys; s = socket.socket(socket.AF_UNIX);"
                           "s.connect('/run/soul-login/door/socket'); s.sendall(sys.argv[1].encode() + b'\\n');"
                           "print(json.loads(s.makefile().readline())['no'])", json.dumps(wish)],
                          capture_output=True, text=True, encoding="utf-8").stdout.strip()


def red(soul):
    pixel, wide, high = soul.picture()
    return any(r - b > 60 for y in range(high // 2, high - 40) for x in range(wide // 2 - 60, wide // 2 + 60)
               for r, _, b in [pixel(x, y)])


os.environ["XDG_RUNTIME_DIR"] = "/run/soul-test"        # wtype and grim want one
os.makedirs("/run/soul-test", mode=0o700, exist_ok=True)


def start():
    with open("/run/login.log", "ab") as log:
        return subprocess.Popen([sys.executable, "-I", f"{HOME}/login.py"], stdout=log, stderr=log,
                                env={"PATH": os.environ["PATH"], "SOUL_SEAT": "none"})


manager = start()
screen = There("soul-login")
check("the login screen comes", lambda: screen.ask("state")["locked"] and field(screen), 20)
still(screen)
screen.shot("login")
check("with no dock, no bar and no desktop behind it", lambda: not tiles(screen)
      and not running("soul-login", "(dock|circle|messages)[.]py"))
check("it runs as a user of its own", lambda: running("soul-login") and not running("root", "compositor[.]py"))
keys(screen, "not it", "-k", "Return")
check("a wrong password is refused", lambda: red(screen) and field(screen))
screen.shot("login-wrong")
check("and nobody is logged in", lambda: not running("anna") and running("soul-login"))
for user, password in (("closed", "closed-secret-3"), ("root", ""), ("nobody", "x"), ("anna", "")):
    said = knock(user=user, password=password)
    check(f"no way in for {user} with the password {password!r}",
          lambda said=said: said == "That is not your password", 1)
for wrong in ("../../../tmp/evil", "nothing", ["x"]):
    check(f"no desktop of the name {wrong!r}", lambda wrong=wrong: knock(
        user="anna", password=PASSWORDS["anna"], desktop=wrong) == "That is not your password", 3)
keys(screen, PASSWORDS["anna"], "-k", "Return")
anna = There("anna")
check("the right one opens Anna's desktop", lambda: running("anna") and len(tiles(anna)) > 0, 20)
check("and the login screen is gone", lambda: not running("soul-login", "."))
anna.shot("login-anna")
hers = subprocess.run(["su", "anna", "-s", "/bin/sh", "-c", f"cat /proc/{running('anna')[0]}/environ"],
                      capture_output=True, check=True).stdout       # root in a container may not read it
env = dict(part.split(b"=", 1) for part in hers.split(b"\0") if b"=" in part)
print("her environment:", sorted(name.decode() for name in env))
check("it is hers: home, name, folder", lambda: env[b"HOME"] == b"/home/anna" and env[b"USER"] == b"anna"
      and env[b"XDG_RUNTIME_DIR"].endswith(str(pwd.getpwnam("anna").pw_uid).encode()))
check("and nothing of the login is in it", lambda: b"SOUL_LOGIN" not in env)
with open(f"/proc/{running('anna')[0]}/status", encoding="utf-8") as f:
    status = dict(line.split(":\t", 1) for line in f.read().splitlines() if ":\t" in line)
who = pwd.getpwnam("anna")
check("with her rights alone", lambda: status["Uid"].split() == [str(who.pw_uid)] * 4
      and status["Gid"].split() == [str(who.pw_gid)] * 4
      and sorted(map(int, status["Groups"].split())) == sorted(os.getgrouplist("anna", who.pw_gid)))
check("the socket of the login is closed to her", lambda: subprocess.run(
    ["su", "anna", "-s", "/bin/sh", "-c", "ls /run/soul-login/door"], capture_output=True).returncode != 0)
hers = running("anna")
manager.kill()
manager.wait()
manager = start()
time.sleep(2)
check("the manager is killed and comes back: Anna works on", lambda: running("anna") == hers and len(tiles(anna)) > 0
      and not running("soul-login"))
subprocess.run(["su", "anna", "-s", "/bin/sh", "-c", "setsid sleep 1234 >/dev/null 2>&1 &"], check=True)
anna.ask("quit")
check("she logs out: the login screen is back", lambda: not running("anna") and field(screen), 20)
still(screen)
keys(screen, "-k", "Down")
screen.shot("login-bob")
keys(screen, PASSWORDS["bob"], "-k", "Return")
bob = There("bob")
check("Bob comes in after her", lambda: running("bob") and len(tiles(bob)) > 0 and not running("anna"), 20)
subprocess.run(["pkill", "-KILL", "-u", "bob", "-f", "compositor.py"], check=True)
check("his desktop crashes: the login screen is back, nothing of his is left",
      lambda: not running("bob", ".") and field(screen), 20)
check("what Anna left running on purpose goes on", lambda: running("anna", "sleep 1234"))
os.makedirs("/usr/local/share/wayland-sessions", exist_ok=True)
with open("/usr/local/share/wayland-sessions/other.desktop", "w", encoding="utf-8") as f:
    f.write("[Desktop Entry]\nName=Other\nExec=sh -c 'env > ~/other; exec sleep 4321' %U\nDesktopNames=Other;Test;\n")
check("another desktop can be chosen", lambda: knock(user="anna", password=PASSWORDS["anna"], desktop="other") == "")
check("and it is started for her, not Soul", lambda: running("anna", "sleep 4321") and not running("anna"))


def told():
    with open("/home/anna/other", encoding="utf-8") as f:
        return f.read()


check("it knows its name", lambda: os.path.exists("/home/anna/other") and all(line in told().splitlines() for line in (
    "XDG_CURRENT_DESKTOP=Other:Test", "XDG_SESSION_DESKTOP=other", "HOME=/home/anna")))
subprocess.run(["pkill", "-u", "anna", "-f", "sleep 4321"], check=True)
check("it ends: the login screen is back", lambda: field(screen), 20)
subprocess.run(["pkill", "-KILL", "-u", "soul-login", "-f", "lock.py"], check=True)
check("its lock alone crashes: it comes back, and the log tells it",
      lambda: field(screen) and "the lock ended" in open("/run/login.log", encoding="utf-8").read(), 20)
first = running("soul-login")
subprocess.run(["pkill", "-KILL", "-u", "soul-login", "-f", "compositor.py"], check=True)
check("the login screen crashes: a new one comes",
      lambda: running("soul-login") not in ([], first) and field(screen), 20)
first = running("soul-login")
manager.kill()
manager.wait()
manager = start()
check("the manager is killed at the login screen: a new one comes",
      lambda: running("soul-login") not in ([], first) and field(screen), 20)
with open("/run/login.log", encoding="utf-8", errors="replace") as f:
    text = f.read()
check("the log tells of the one crash of the lock, and of no other", lambda: text.count("the lock ended") == 1)
check("no password is in the log", lambda: not any(word in text for word in PASSWORDS.values()))
check("the manager never fell over", lambda: manager.poll() is None and "Traceback" not in text)
manager.terminate()
check("it ends, and the login screen with it", lambda: manager.poll() is not None and not running("soul-login", "."))
print(len(failed), "failed")
if failed:
    print(text[-3000:])
    subprocess.run(["ps", "-eo", "user,pid,ppid,pgid,stat,args"], check=False)
sys.exit(bool(failed))

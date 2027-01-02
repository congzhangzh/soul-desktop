"""The Soul display manager: from the start of the computer until somebody logs in, and again after each log out.
  python3 -I login.py        as root; SOUL_SEAT=none: without a screen of its own, for tests
This program is small because it is root. It draws nothing: the login screen is a Soul of its own that shows only its
lock (lock.py), run by the user GREETER, who has no rights. That one sends a name and a password through a socket which
only it can open. Each login is a process of its own here: it asks PAM, opens the session, starts the desktop that was
chosen (sessions.py) as that user, waits for its end and closes the session. What a user's programs leave running stays,
as a terminal multiplexer wants; the screen and the keyboard are taken from it with the session: see Seat."""
import fcntl
import json
import os
import pwd
import select
import signal
import socket
import sys
import time

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path[:0] = [HERE] if HERE not in sys.path else []       # python3 -I leaves it out

import pam  # noqa: E402
from sessions import sessions  # noqa: E402

GREETER, RUN = "soul-login", "/run/soul-login"
SOUL = ("/bin/bash", f"{HERE}/soul")
ALIVE = set()           # the processes of the logins: they end with this program
NOTES = f"{RUN}/logins"         # the same on disk, one file for each: a manager that was killed leaves them behind
GIVES_UP = 78           # the login screen can not start: the system shows its text login and does not try again
WRONG, CLOSED = "That is not your password", "This account can not log in now"


def log(*words):
    print("soul-login:", *words, file=sys.stderr, flush=True)


class NoSeat:
    """No screen and no keyboard: for tests, and for a desktop that is only seen from afar.
    take() runs as root, before PAM opens the session of who (a passwd entry), and returns variables for it. Files that
    it marks as inheritable reach Soul. give_back() runs after the session, also when take() failed halfway."""
    mode, tty = "headless", None

    def take(self, who):
        return {}

    def give_back(self):
        pass


class Terminal(NoSeat):
    """Linux: a virtual terminal of its own for each session. logind lends the session of the terminal that is shown the
    screen and the keyboard, and takes them back from all others, also from open files."""
    mode = "session"
    FREE, STATE, ACTIVATE, CONTROL = 0x5600, 0x5603, 0x5606, 0x540E       # linux/vt.h, TIOCSCTTY

    def take(self, who):
        with open("/dev/tty0", "wb", buffering=0) as console:
            number = bytearray(4)
            fcntl.ioctl(console, self.FREE, number)
            self.number = int.from_bytes(number, sys.byteorder, signed=True)
            if self.number < 1:
                raise OSError("no free terminal")
            self.tty = f"tty{self.number}"
            own = os.open(f"/dev/{self.tty}", os.O_RDWR)     # without NOCTTY: this process leads a session of its own
            fcntl.ioctl(own, self.CONTROL, 0)
            os.dup2(own, 0)
            os.close(own)
            for turn in range(100):     # the kernel drops a switch when the session before this one ends in that moment
                if turn % 5 == 0:
                    fcntl.ioctl(console, self.ACTIVATE, self.number)
                shown = bytearray(6)
                fcntl.ioctl(console, self.STATE, shown)
                if int.from_bytes(shown[:2], sys.byteorder) == self.number:
                    break
                time.sleep(0.05)
            else:
                raise OSError(f"{self.tty} does not come to the screen")
        return {"XDG_SEAT": "seat0", "XDG_VTNR": str(self.number)}


SEATS = {"none": NoSeat, "terminal": Terminal}


class Session:
    """One login, in a process of its own. With a password it first says if that is right, and waits for start()."""

    def __init__(self, user, service, kind, password=None, more=None, desktop="soul"):
        self.user, self.service, self.kind, self.more = user, service, kind, more or {}
        self.desktop, self.other = desktop, sessions().get(desktop)     # None: Soul
        said, say = os.pipe()
        hear, self.go = os.pipe()
        self.pid = os.fork()
        if not self.pid:
            code = 1
            try:
                os.close(said)
                os.close(self.go)
                code = self.run(password, say, hear)
            except BaseException as e:      # this copy of the program must never go on as the first one
                log(f"{user}: {type(e).__name__}: {e}")
            finally:
                os._exit(code)
        os.close(say)
        os.close(hear)
        ALIVE.add(self.pid)
        with open(said, encoding="utf-8") as f:         # "+", or "-" and why not; nothing: it failed on its way
            answer = f.read() if password is not None else "+"
        self.no = "" if answer == "+" else answer[1:] or "The login failed"

    def start(self):
        with open(f"{NOTES}/{self.pid}", "w", encoding="utf-8") as f:
            f.write(self.kind)
        os.write(self.go, b"+")
        os.close(self.go)

    def forget(self):
        os.close(self.go)
        self.wait()

    def wait(self):
        code = os.waitstatus_to_exitcode(os.waitpid(self.pid, 0)[1])
        self.gone()
        return code

    def ended(self):
        if os.waitpid(self.pid, os.WNOHANG)[0]:
            self.gone()
            return True
        return False

    def gone(self):
        ALIVE.discard(self.pid)
        if os.path.exists(f"{NOTES}/{self.pid}"):
            os.unlink(f"{NOTES}/{self.pid}")

    def run(self, password, say, hear):
        """In the new process, as root."""
        for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            signal.signal(number, signal.SIG_DFL)
        os.setsid()
        login = pam.Login(self.service, self.user)
        if password is not None:
            no = "" if login.right(password) else WRONG
            if not no and not login.allowed():
                no = " ".join(login.notes) or CLOSED
            password = None
            os.write(say, b"-" + no.encode() if no else b"+")
            if no:
                return 1
        os.close(say)
        if not os.read(hear, 1):        # nobody waits for this login any more
            return 1
        os.close(hear)
        who, seat = pwd.getpwnam(self.user), SEATS[os.environ.get("SOUL_SEAT", "terminal")]()
        try:
            return self.show(login, who, seat)
        finally:
            seat.give_back()

    def show(self, login, who, seat):
        env = {"HOME": who.pw_dir, "USER": who.pw_name, "LOGNAME": who.pw_name, "SHELL": who.pw_shell or "/bin/sh",
               "PATH": "/usr/local/bin:/usr/bin:/bin", "XDG_SESSION_TYPE": "wayland", "XDG_SESSION_CLASS": self.kind,
               "XDG_SESSION_DESKTOP": self.desktop, **seat.take(who)}
        if self.other and self.other[2]:
            env["XDG_CURRENT_DESKTOP"] = self.other[2]
        env = login.open(env, seat.tty) | self.more
        try:
            if "XDG_RUNTIME_DIR" not in env:        # no logind here
                env["XDG_RUNTIME_DIR"] = own_folder(f"/run/user/{who.pw_uid}", who)
            child = os.fork()
            if not child:
                self.desk(who, seat, env)

            def end(*_):        # the whole group: a message bus stands between this process and Soul
                signal.signal(signal.SIGTERM, signal.SIG_IGN)
                os.killpg(0, signal.SIGTERM)

            signal.signal(signal.SIGTERM, end)
            signal.signal(signal.SIGHUP, signal.SIG_IGN)
            code = os.waitstatus_to_exitcode(os.waitpid(child, 0)[1])
            end()       # after a crash its message bus is still there; what runs in a terminal has a group of its own
            return code & 0xFF
        finally:
            login.close()

    def desk(self, who, seat, env):
        """In a process of its own: that user's desktop, from here on. Another one than Soul gets a login shell around
        it, for the settings in /etc/profile and ~/.profile; Soul's terminals read them."""
        try:
            with open("/dev/null", "rb") as nothing:        # the terminal stays with this program
                os.dup2(nothing.fileno(), 0)
            become(who)
            command = ["/bin/sh", "-lc", 'exec "$@"', "sh", *self.other[1]] if self.other else [*SOUL, seat.mode]
            os.execve(command[0], command, env)
        except BaseException as e:
            log(f"{self.user}: {type(e).__name__}: {e}")
        finally:
            os._exit(1)


def left_over():
    """After a manager that was killed: its login screen ends, a desktop goes on until its user logs out."""
    def alive(pid):
        try:
            with open(f"/proc/{pid}/cmdline", "rb") as f:
                return b"login.py" in f.read()          # the number may be another program's by now
        except OSError:
            return False

    for pid in sorted(os.listdir(NOTES), key=int):
        with open(f"{NOTES}/{pid}", encoding="utf-8") as f:
            desktop = f.read() == "user"
        if alive(pid):
            log("a desktop still runs, this waits for its end" if desktop else "ends the login screen before it")
            if not desktop:
                os.kill(int(pid), signal.SIGTERM)
        while alive(pid):
            time.sleep(0.3)
        os.unlink(f"{NOTES}/{pid}")


def become(who):
    """This user from here on, and no way back."""
    os.initgroups(who.pw_name, who.pw_gid)
    os.setgid(who.pw_gid)
    os.setuid(who.pw_uid)
    if who.pw_uid and (os.getuid(), os.geteuid()) != (who.pw_uid, who.pw_uid):
        raise PermissionError("still not that user")
    os.umask(0o022)
    try:
        os.chdir(who.pw_dir)
    except OSError:
        os.chdir("/")


def own_folder(path, who):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        os.mkdir(path, 0o700)
    except FileExistsError:
        pass
    at = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    os.fchown(at, who.pw_uid, who.pw_gid)
    os.fchmod(at, 0o700)
    os.close(at)
    return path


def asked(door):
    """{"user": …, "password": …, "desktop": …} of the login screen, or None."""
    door.settimeout(2)
    try:
        text = b""
        while not text.endswith(b"\n") and len(text) < 8192 and (more := door.recv(8192)):
            text += more
        wish = json.loads(text)
        user, password, desktop = wish["user"], wish["password"], wish.get("desktop", "soul")
        known = desktop in sessions()
        who = pwd.getpwnam(user)
    except (OSError, ValueError, KeyError, TypeError):
        return None
    good = isinstance(password, str) and "\0" not in password and pam.person(who) and known
    return (user, password, desktop) if good else None


def welcome(listener):
    """Shows the login screen until somebody is in; the answer is that login, not started yet."""
    tries = 0
    while True:
        began = time.monotonic()
        screen = Session(GREETER, "soul-login-greeter", "greeter", more={"SOUL_LOGIN": f"{RUN}/door/socket"})
        screen.start()
        login = None
        while not login:
            ready = select.select([listener], [], [], 0.5)[0]
            if screen.ended():
                break
            if listener in ready:
                door, _ = listener.accept()
                with door:
                    wish = asked(door)
                    attempt = wish and Session(wish[0], "soul-login", "user", password=wish[1], desktop=wish[2])
                    wish = None
                    no = attempt.no if attempt else WRONG
                    try:
                        door.sendall(json.dumps({"no": no}).encode() + b"\n")
                    except OSError:
                        no = no or "the login screen is gone"
                    if attempt and no:
                        attempt.forget()
                    elif attempt:
                        login = attempt
        if login:
            for _ in range(50):         # its Soul ends by itself once it has the answer
                if screen.ended():
                    break
                time.sleep(0.1)
            else:
                os.kill(screen.pid, signal.SIGTERM)
                screen.wait()
            return login
        tries = tries + 1 if time.monotonic() - began < 20 else 1
        if tries > 5:       # each try takes the screen, also from somebody who repairs this on a text terminal
            log("the login screen does not start; 'soul dm' changes to another display manager")
            sys.exit(GIVES_UP)
        log("the login screen ended, it starts again")
        time.sleep(min(tries, 10))


def main():
    if os.getuid():
        sys.exit("the display manager is started by the system, as root")
    os.environ.pop("SOUL_LOGIN", None)
    greeter = pwd.getpwnam(GREETER)
    os.umask(0o077)
    os.makedirs(RUN, exist_ok=True)
    os.chmod(RUN, 0o711)
    own_folder(f"{RUN}/door", greeter)
    os.makedirs(NOTES, exist_ok=True)
    path = f"{RUN}/door/socket"
    if os.path.lexists(path):
        os.unlink(path)
    listener = socket.socket(socket.AF_UNIX)
    listener.bind(path)
    os.chown(path, greeter.pw_uid, greeter.pw_gid)
    listener.listen(4)

    def end(*_):
        for pid in ALIVE:
            os.kill(pid, signal.SIGTERM)
        os._exit(0)

    signal.signal(signal.SIGTERM, end)
    signal.signal(signal.SIGINT, end)
    left_over()
    while True:
        login = welcome(listener)
        log(login.user, "logs in:", login.desktop)
        login.start()
        log(login.user, "is logged out, code", login.wait())


if __name__ == "__main__":
    main()

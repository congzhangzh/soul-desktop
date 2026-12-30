"""The remote desktop's server is told once when the user logs out, in sway's words, before the screen goes; it is told
nothing when the system ends Soul; and one that does not read, or has left, holds nothing up.
  python3 test/logout.py SOUL_COMMAND      exit 1 when one check fails"""
import glob
import os
import signal
import socket
import struct
import sys
import time

from hands import RUN, Soul, wait

ASK, GOODBYE = b'["shutdown"]', (0x80000006, b'{"change": "exit"}')
failed = []


def check(what, good):
    print("PASS" if good else "FAIL", what, flush=True)
    if not good:
        failed.append(what)


def connect(small=False):
    place, = glob.glob(f"{RUN}/sway-ipc.{os.getuid()}.*.sock")
    door = socket.socket(socket.AF_UNIX)
    if small:
        door.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1)
    door.settimeout(5)
    door.connect(place)
    return door


def say(door, kind, words):
    door.sendall(struct.pack("<6sII", b"i3-ipc", len(words), kind) + words)


def hear(door):
    head = door.recv(14, socket.MSG_WAITALL)
    if not head:
        return None         # the other end is closed
    magic, length, kind = struct.unpack("<6sII", head)
    assert magic == b"i3-ipc"
    return kind, door.recv(length, socket.MSG_WAITALL)


def start(name):
    soul = Soul(name, "desktop")
    wait(lambda: glob.glob(f"{RUN}/sway-ipc.*.sock"), 10)
    return soul


def gone(soul, seconds=8):
    """How long until it has ended."""
    began = time.monotonic()
    soul.process.wait(seconds)
    return time.monotonic() - began


soul = start("logout")
server, second, refused, left = connect(), connect(), connect(), connect()
say(server, 2, ASK)
check("it may stay", hear(server) == (2, b'{"success": true}'))
say(second, 2, b' [ "shutdown" ] ')
check("also with spaces", hear(second) == (2, b'{"success": true}'))
for words in b'["window"]', b'["shutdown", "window"]', b"shutdown", b"":
    say(refused, 2, words)
    check(f"refused: {words}", hear(refused) == (2, b'[{"success": false}]'))
say(left, 2, ASK)
hear(left)
left.close()
say(server, 0, b"create_output")
check("the same connection still gives commands", hear(server) == (0, b'[{"success": true}]'))
display = f"{RUN}/{soul.display()}"
soul.ask("quit")
check("a log out: it is told", hear(server) == GOODBYE)
check("and so is the second", hear(second) == GOODBYE)
check("once, then the end", hear(server) is None and hear(second) is None)
check("one that was refused hears nothing", hear(refused) is None)
usual = gone(soul)
with open(soul.log, encoding="utf-8", errors="replace") as f:
    check("no error in the log", "Traceback" not in f.read())

soul = start("logout2")
stuck, server = connect(small=True), connect()
say(stuck, 2, ASK)
hear(stuck)
stuck.setblocking(False)
asked = 0
try:            # it asks on and on and never reads: at last nothing goes through any more
    while asked < 200000:
        say(stuck, 2, ASK)
        asked += 1
except BlockingIOError:
    pass
time.sleep(0.5)
say(server, 2, ASK)
hear(server)
soul.ask("quit")
check("one does not read: the other is told all the same", hear(server) == GOODBYE)
late = gone(soul)
check(f"and the log out goes on: {late:.1f} s, else {usual:.1f} s", asked < 200000 and late < usual + 1.5)

for name, ends in ("SIGTERM", signal.SIGTERM), ("a crash", signal.SIGKILL):
    soul = start(f"logout-{ends}")
    server = connect()
    say(server, 2, ASK)
    hear(server)
    os.kill(int(open(f"{soul.state}/pid", encoding="utf-8").read()), ends)
    try:
        heard = hear(server)
    except ConnectionResetError:
        heard = None
    check(f"{name}: nothing is said", heard is None)
    try:
        gone(soul)
    finally:
        for place in glob.glob(f"{RUN}/sway-ipc.*.sock"):       # a crash leaves it
            os.unlink(place)
print(len(failed), "failed")
sys.exit(bool(failed))

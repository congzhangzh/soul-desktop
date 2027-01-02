"""Turn a mouse's wheel where the pointer is: python3 wheel.py STEPS      up: 2, down: -2

Spoken by hand, so that the tests need no program for it: a made-up mouse, zwlr_virtual_pointer."""
import os
import socket
import struct
import sys

display = socket.socket(socket.AF_UNIX)
display.connect(f"{os.environ['XDG_RUNTIME_DIR']}/{os.environ['WAYLAND_DISPLAY']}")


def send(thing, request, *what):
    body = b"".join(x if isinstance(x, bytes) else struct.pack("i", x) for x in what)
    display.sendall(struct.pack("II", thing, (len(body) + 8) << 16 | request) + body)


def answers(last):
    """What came until the sync with this number is answered: [(thing, event, its words)]."""
    send(1, 0, last)
    found, data = [], b""
    while True:
        data += display.recv(65536)
        while len(data) >= 8 and len(data) >= (size := struct.unpack("I", data[4:8])[0] >> 16):
            thing, event = struct.unpack("II", data[:8])
            found.append((thing, event & 0xFFFF, data[8:size]))
            data = data[size:]
            if thing == last:
                return found


NAME = b"zwlr_virtual_pointer_manager_v1\0"
send(1, 1, 2)       # get_registry: object 2
number = next(struct.unpack("I", words[:4])[0] for thing, event, words in answers(3) if thing == 2 and NAME in words)
send(2, 0, number, len(NAME), NAME, 1, 4)       # bind: object 4; the name has 32 letters, so nothing to fill up
send(4, 0, 0, 5)                                # a pointer, for no seat in particular: object 5
steps = int(sys.argv[1])
for _ in range(abs(steps)):
    way = -1 if steps > 0 else 1
    send(5, 5, 0)                               # it is a wheel
    send(5, 7, 0, 0, way * 15 * 256, way)       # up and down, one step
    send(5, 4)                                  # that was one turn
    answers(6)

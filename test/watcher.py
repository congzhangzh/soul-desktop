"""Look at the screen as a recorder does, until killed: python3 watcher.py old|new|none [server]

Spoken by hand, so that the tests need no recorder. old: one picture asked for with zwlr_screencopy, never taken;
new: a session of ext-image-copy-capture, kept open. server: first it says to 'soul desktop' that it wants to hear of a
log out, as a remote desktop's server does; none: only that."""
import glob
import os
import socket
import struct
import sys
import time

if sys.argv[2:] == ["server"]:
    place, = glob.glob(f"{os.environ['XDG_RUNTIME_DIR']}/sway-ipc.{os.getuid()}.*.sock")
    stays, words = socket.socket(socket.AF_UNIX), b'["shutdown"]'
    stays.connect(place)
    stays.sendall(struct.pack("<6sII", b"i3-ipc", len(words), 2) + words)
if sys.argv[1] == "none":
    time.sleep(120)
display = socket.socket(socket.AF_UNIX)
display.connect(f"{os.environ['XDG_RUNTIME_DIR']}/{os.environ['WAYLAND_DISPLAY']}")


def send(thing, request, *what):
    body = b""
    for x in what:
        if isinstance(x, str):
            raw = x.encode() + b"\0"
            body += struct.pack("I", len(raw)) + raw.ljust(-(-len(raw) // 4) * 4, b"\0")
        else:
            body += struct.pack("I", x)
    display.sendall(struct.pack("II", thing, (len(body) + 8) << 16 | request) + body)


send(1, 1, 2)       # get_registry: object 2
send(1, 0, 3)       # sync: object 3, answered after the last global
there, data = {}, b""
while True:
    data += display.recv(65536)
    done = False
    while len(data) >= 8 and len(data) >= (size := struct.unpack("I", data[4:8])[0] >> 16):
        thing, event = struct.unpack("I", data[:4])[0], struct.unpack("I", data[4:8])[0] & 0xFFFF
        if (thing, event) == (2, 0):
            number, length = struct.unpack("II", data[8:16])
            there[data[16:15 + length].decode()] = number
        done = done or thing == 3
        data = data[size:]
    if done:
        break


def bind(name, thing):
    send(2, 0, there[name], name, 1, thing)


bind("wl_output", 4)
if sys.argv[1] == "old":
    bind("zwlr_screencopy_manager_v1", 5)
    send(5, 0, 6, 0, 4)     # capture_output
else:
    bind("ext_output_image_capture_source_manager_v1", 5)
    bind("ext_image_copy_capture_manager_v1", 6)
    send(5, 0, 7, 4)        # create_source
    send(6, 0, 8, 7, 0)     # create_session
time.sleep(120)

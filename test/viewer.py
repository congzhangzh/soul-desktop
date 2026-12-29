"""Say one command to 'soul desktop' as a remote desktop's server does, in sway's words: viewer.py create_output"""
import glob
import os
import socket
import struct
import sys

place, = glob.glob(f"{os.environ['XDG_RUNTIME_DIR']}/sway-ipc.{os.getuid()}.*.sock")
door, words = socket.socket(socket.AF_UNIX), " ".join(sys.argv[1:]).encode()
door.settimeout(5)
door.connect(place)
door.sendall(struct.pack("<6sII", b"i3-ipc", len(words), 0) + words)
_, length, _ = struct.unpack("<6sII", door.recv(14, socket.MSG_WAITALL))
answer = door.recv(length, socket.MSG_WAITALL).decode()
print(answer)
sys.exit('"success": true' not in answer)

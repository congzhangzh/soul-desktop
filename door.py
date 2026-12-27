"""Ask the compositor through its door (the control socket)."""
import json
import os
import socket


def ask(do, **what):
    with socket.socket(socket.AF_UNIX) as door:
        door.settimeout(2)
        door.connect(f"{os.environ['SOUL_STATE']}/control.sock")
        door.sendall(json.dumps({"do": do, **what}).encode() + b"\n")
        answer = json.loads(door.makefile(encoding="utf-8").readline())
    if "error" in answer:
        raise RuntimeError(answer["error"])
    return answer["ok"]

"""Ask the compositor through its door (the control socket)."""
import json
import os
import socket
import sys


def ask(do, **what):
    """SOUL_DOOR=host:port and SOUL_TOKEN reach a Soul over TCP; without them, the unix socket."""
    tcp = os.environ.get("SOUL_DOOR")
    with socket.socket(socket.AF_INET if tcp else socket.AF_UNIX) as door:
        door.settimeout(2)
        if tcp:
            host, _, port = tcp.rpartition(":")
            door.connect((host, int(port)))
            door.sendall(os.environ["SOUL_TOKEN"].encode() + b"\n")
        else:
            door.connect(f"{os.environ['SOUL_STATE']}/control.sock")
        door.sendall(json.dumps({"do": do, **what}).encode() + b"\n")
        answer = json.loads(door.makefile(encoding="utf-8").readline())
    if "error" in answer:
        raise RuntimeError(answer["error"])
    return answer["ok"]


if __name__ == "__main__":      # soul ask '{"do": "windows"}'
    print(json.dumps(ask(**json.loads(sys.argv[1])), ensure_ascii=False))

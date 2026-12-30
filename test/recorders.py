"""The icon at the far right of the bar while something records, and its list. The microphone and the sound are made up
(the test has a pw-dump of its own), a file stands for a camera, and a real recorder takes the screen.
  python3 test/recorders.py SOUL_COMMAND [PICTURE_FOLDER]      exit 1 when one check fails"""
import json
import mmap
import os
import subprocess
import sys
import time

from hands import GREY, RUN, Soul, wait

failed = []


def check(what, ready, seconds=3):
    good = wait(ready, seconds)
    print("PASS" if good else "FAIL", what, flush=True)
    if not good:
        failed.append(what)


told = f"{RUN}/told"            # what PipeWire says
os.makedirs(f"{RUN}/fake", exist_ok=True)
with open(f"{RUN}/fake/pw-dump", "w", encoding="utf-8") as script:
    script.write(f"#!/bin/sh\nexec tail -n +1 -f {told}\n")
os.chmod(f"{RUN}/fake/pw-dump", 0o755)
os.environ["PATH"] = f"{RUN}/fake:{os.environ['PATH']}"
os.environ["SOUL_VIDEO"] = f"{RUN}/video"
with open(f"{RUN}/video0", "wb") as file:
    file.write(bytes(4096))


def tell(*objects):
    """In two pieces, cut after a list inside it: a long answer comes in several."""
    text = json.dumps([*objects, {"id": 99, "type": "Other", "info": {"list": [1], "end": 0}}], indent=2) + "\n"
    cut = text.index("]", text.index('"list"')) + 1
    for part in (text[:cut] + "\n", text[cut:]):
        with open(told, "a", encoding="utf-8") as f:
            f.write(part)
        time.sleep(0.1)


def node(number, kind, client=0, state="running", **props):
    return {"id": number, "type": "PipeWire:Interface:Node",
            "info": {"state": state, "props": {"media.class": kind, "client.id": client, **props}}}


def link(number, source, to):
    return {"id": number, "type": "PipeWire:Interface:Link", "info": {"output-node-id": source, "input-node-id": to}}


def client(number, name):
    return {"id": number, "type": "PipeWire:Interface:Client", "info": {"props": {"application.name": name}}}


tell(client(1, "server"), client(2, "meeting"), node(10, "Audio/Sink"), node(11, "Audio/Source"),
     node(12, "Video/Source", **{"media.role": "Camera"}), node(20, "Stream/Input/Audio", 2, "suspended"))
soul = Soul("recorders", "headless")
wait(lambda: soul.ask("usable")[1] > 0 and soul.ask("usable")[3] < 690, 8)       # the bar and the dock are there


def who():
    return soul.ask("state")["watched"]


def icon(top=0, bottom=28):
    """The middle of the red dot at the far right, or None."""
    pixel, width, _ = soul.picture()
    red = [(x, y) for y in range(top, bottom) for x in range(width - 40, width) if pixel(x, y) == (0xE6, 0x1E, 0x1E)]
    return red and (sum(x for x, _ in red) // len(red), sum(y for _, y in red) // len(red))


time.sleep(1.5)
check("nothing records: no icon", lambda: not who() and not icon())
tell(node(21, "Stream/Input/Audio", 1), link(30, 10, 21))
check("the computer's sound is called sound, not microphone", lambda: who() == {"server": ["sound"]} and icon())
tell(node(20, "Stream/Input/Audio", 2), link(31, 11, 20))
check("a program that hears the microphone", lambda: who() == {"meeting": ["microphone"], "server": ["sound"]})
tell(node(22, "Stream/Input/Video", 2), link(32, 12, 22))
check("and sees a camera through PipeWire", lambda: who()["meeting"] == ["camera", "microphone"])
time.sleep(0.5)
place = icon()
soul.click(*place)
time.sleep(0.4)
pixel = soul.picture()[0]
check("a click opens the list", lambda: any(pixel(place[0] - 60, y) == GREY for y in range(34, 60)))
soul.shot("recorders")
soul.click(300, 400)
with open(f"{RUN}/video0", "r+b") as feeder:
    time.sleep(2.5)
    check("a program that only has a camera open does not watch it", lambda: len(who()) == 2)
    with mmap.mmap(feeder.fileno(), 4096):
        check("one that has its pictures does", lambda: list(who().values()).count(["camera"]) == 1)
check("and no longer after it", lambda: len(who()) == 2)
soul.ask("launch", command="foot")
wait(lambda: soul.ask("windows"), 10)
soul.ask("fullscreen")
check("over a full screen window there is the dot alone", lambda: soul.ask("windows")[0]["mode"] == "fullscreen"
      and max(soul.picture()[0](600, 14)) < 0x40 and icon())       # the terminal is where the bar was
soul.shot("recorders-full")
soul.ask("fullscreen")
gone = [{"id": number, "info": None} for number in (30, 31, 32, 20, 21, 22)]
tell(*gone)
check("they end: the icon goes", lambda: not who() and not icon())
watcher = os.path.join(os.path.dirname(os.path.abspath(__file__)), "watcher.py")
recorder = subprocess.Popen([sys.executable, watcher, "new"], env=os.environ | {"WAYLAND_DISPLAY": soul.display()})
check("a recorder of the screen", lambda: list(who().values()) == [["screen"]] and icon())
soul.ask("reload")
time.sleep(1)
check("after Super+R it is still known", lambda: list(who().values()) == [["screen"]] and icon())
recorder.kill()
recorder.wait()
check("and goes", lambda: not who() and not icon(), 5)
soul.end()
check("nothing of it stays", lambda: subprocess.run(["pgrep", "-f", told], capture_output=True).returncode == 1)
with open(soul.log, encoding="utf-8", errors="replace") as f:
    log = f.read()
check("no error in the log", lambda: "Traceback" not in log, 0.1)
print(len(failed), "failed")
if failed:
    print(log[-2500:])
sys.exit(bool(failed))

"""Which programs hear or see something now: the microphone, the computer's own sound, a camera, a screen through
PipeWire. The core knows by itself who takes pictures of Soul's screens. And how loud the computer is."""
import asyncio
import ctypes
import glob
import json
import os
import shutil
import time

VIDEO = os.environ.get("SOUL_VIDEO", "/dev/video")      # the cameras' names begin so; a test has others


def program(pid):
    """Its name, or "" when it ended."""
    try:
        with open(f"/proc/{pid}/cmdline", encoding="utf-8", errors="replace") as f:
            return os.path.basename(f.read().split("\0")[0])
    except OSError:
        return ""


class Recording:
    def __init__(self, loud=lambda now: None):
        self.objects = {}       # PipeWire's, by number
        self.cameras = set()    # the programs that watch one
        self.loud, self.was = loud, None        # loud(volume()) is called after each change
        self.turning, self.wanted = asyncio.Lock(), None

    def volume(self):
        """How loud the chosen loudspeaker is, as people count it: {"percent": 43, "mute": False}; {} without one."""
        chosen = next((e["value"].get("name") for o in self.objects.values() for e in o.get("metadata") or []
                       if e.get("key") == "default.audio.sink" and isinstance(e.get("value"), dict)), None)
        for o in self.objects.values():
            info = o.get("info") or {}
            mine = info.get("props") or {}
            if chosen and mine.get("node.name") == chosen and mine.get("media.class", "").startswith("Audio/"):
                for now in (info.get("params") or {}).get("Props") or []:
                    if now.get("channelVolumes"):       # PipeWire's are powers of three of what people see
                        return {"percent": round(100 * max(now["channelVolumes"]) ** (1 / 3)),
                                "mute": bool(now.get("mute"))}
        return {}

    def heard(self):
        now = self.volume() if shutil.which("wpctl") else {}
        if now != self.was:
            self.was = now
            self.loud(now)

    async def turn(self, by):
        """Louder or softer by so many percent, at most 100; 0: silent, and back. One after the other: each step begins
        where the last one ended."""
        async with self.turning:
            if not by:
                return await self.say("set-mute", "toggle")
            if by > 0:
                await self.say("set-mute", "0")
            await self.say("set-volume", "-l", "1.0", f"{abs(by)}%{'+' if by > 0 else '-'}")

    async def turn_to(self, percent):
        """As loud as that, and not silent. A slider says it many times in a second: only its last word counts."""
        self.wanted = max(0, min(100, percent))
        async with self.turning:
            if self.wanted is not None:
                to, self.wanted = self.wanted, None
                if self.was and self.was["mute"]:
                    await self.say("set-mute", "0")
                await self.say("set-volume", f"{to}%")

    async def say(self, *words):
        try:
            step = await asyncio.create_subprocess_exec("wpctl", *words[:-1], "@DEFAULT_AUDIO_SINK@", words[-1])
            await step.wait()
        except OSError as e:
            print("volume:", e, flush=True)

    def now(self):
        """{(program, its process): {"microphone", ...}}"""
        found = {who: {"camera"} for who in self.cameras}
        nodes = {i: o["info"] for i, o in self.objects.items() if o["type"].endswith(":Node")}
        feeds = {}              # node: those it gets something from
        for o in self.objects.values():
            if o["type"].endswith(":Link"):
                feeds.setdefault(o["info"]["input-node-id"], []).append(nodes.get(o["info"]["output-node-id"]))
        for i, node in nodes.items():
            mine = node.get("props") or {}
            kind = mine.get("media.class", "")
            if node.get("state") != "running" or not kind.startswith("Stream/Input/"):
                continue
            for source in filter(None, feeds.get(i, [])):
                theirs = source.get("props") or {}
                if kind.endswith("Video"):
                    use = "camera" if theirs.get("media.role") == "Camera" else "screen"
                else:           # what a loudspeaker plays, or another program, is no microphone
                    use = "microphone" if theirs.get("media.class", "").startswith("Audio/Source") else "sound"
                found.setdefault(self.who(mine), set()).add(use)
        return found

    def who(self, node):
        """The name is what it says of itself. The process PipeWire knows from the connection; a program that speaks
        PulseAudio has that of PipeWire's translator."""
        client = ((self.objects.get(node.get("client.id")) or {}).get("info") or {}).get("props") or {}
        both, process = client | node, client.get("pipewire.sec.pid")
        return (both.get("application.process.binary") or program(process)
                or both.get("application.name") or both.get("node.name") or "a program"), process

    async def follow_sound(self):
        """pw-dump tells everything once, then each change; without it (no PipeWire) nothing is known."""
        while True:
            try:
                dump = await asyncio.create_subprocess_exec("pw-dump", "-m", "-N", stdout=asyncio.subprocess.PIPE,
                                                            stderr=asyncio.subprocess.DEVNULL)
            except OSError:
                return
            try:
                told = b""
                while part := await dump.stdout.read(1 << 20):
                    told += part
                    if told.endswith(b"]\n"):      # the end of a list, maybe only of one inside it
                        told = self.take(told.decode("utf-8", "replace")).encode()
                        self.heard()
            finally:
                if dump.returncode is None:
                    dump.terminate()
            self.objects = {}
            self.heard()
            await asyncio.sleep(5)      # PipeWire starts again

    def take(self, text):
        """One list or more, each of objects: whole ones, and those that went, without "info". What is left is the
        beginning of a list."""
        decoder, at = json.JSONDecoder(), 0
        while (at := text.find("[", at)) >= 0:
            try:
                changed, at = decoder.raw_decode(text, at)
            except ValueError:
                return text[at:]
            for o in changed:
                if o.get("info") or o.get("metadata"):
                    self.objects[o["id"]] = o
                else:
                    self.objects.pop(o["id"], None)
        return ""

    async def follow_cameras(self):
        """Who watches a camera has its pictures in its memory; the one that feeds a made-up camera (a remote desktop's)
        has the device open too, but not that. Looking at every program costs something: so only for a while after a
        camera was opened, and while one is watched."""
        libc = ctypes.CDLL(None)
        ear = libc.inotify_init1(os.O_NONBLOCK | os.O_CLOEXEC)
        known, until = {}, time.monotonic() + 15
        try:
            while True:
                there = set(glob.glob(f"{glob.escape(VIDEO)}*"))
                for path in there - set(known):
                    known[path] = libc.inotify_add_watch(ear, path.encode(), 0x20)      # IN_OPEN
                    until = time.monotonic() + 15
                known = {path: known[path] for path in there}
                try:
                    if os.read(ear, 65536):
                        until = time.monotonic() + 15
                except BlockingIOError:
                    pass
                if there and (self.cameras or time.monotonic() < until):
                    grep = await asyncio.create_subprocess_shell(
                        'exec grep -lsF -- "$SOUL_LOOK" /proc/[0-9]*/maps', env=os.environ | {"SOUL_LOOK": VIDEO},
                        stdout=asyncio.subprocess.PIPE)
                    pids = [path.split("/")[2] for path in (await grep.communicate())[0].decode().split()]
                    self.cameras = {(name, int(pid)) for pid in pids if (name := program(pid))}
                elif not there:
                    self.cameras = set()
                await asyncio.sleep(1)
        finally:
            os.close(ear)

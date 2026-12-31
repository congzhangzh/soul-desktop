"""What clicks.py and care.py share: Soul in a window of an invisible outer Soul, and a person's hands on both."""
import os
import subprocess
import sys

from hands import RUN, Soul, after, still, wait

NAME = os.path.basename(sys.argv[0]).removesuffix(".py")
failed = []


class Pair(Soul):
    def click(self, x, y, times=1):
        after(self, lambda: [self.ask("click", x=x, y=y) for _ in range(times)])


def check(what, ready, seconds=5):
    good = wait(ready, seconds)
    print("PASS" if good else "FAIL", what, flush=True)
    if not good:
        failed.append(what)


def app(which=0):
    return inner.ask("windows")[which]


def state(soul=None):
    return (soul or inner).ask("state")


def keys(*names):
    env = os.environ | {"WAYLAND_DISPLAY": inner.display()}
    for name in names:
        after(inner, lambda name=name: subprocess.run(["wtype", *name.split()], env=env, check=True), 0.3)


def terminal():
    there = len(inner.ask("windows"))
    inner.ask("terminal")
    wait(lambda: len(inner.ask("windows")) == there + 1, 10)
    still(inner)


def end():
    inner.end()
    outer.end()
    for name in ("outer/circle", "outer/dock", "inner/circle", "inner/dock", "inner/messages"):
        with open(f"{RUN}/soul-{NAME}-{name}.log", encoding="utf-8", errors="replace") as f:
            text = f.read()
        if "Traceback" in text:
            failed.append(name)
            print("FAIL no error in", name, "\n" + text[-1500:])
    print(len(failed), "failed")
    if failed:
        with open(inner.log, encoding="utf-8", errors="replace") as f:
            print(f.read()[-2500:])
    sys.exit(bool(failed))


outer = Pair(f"{NAME}-outer", "headless")
inner = Pair(f"{NAME}-inner", "run", outer)

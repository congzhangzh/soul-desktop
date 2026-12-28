"""The installed command: runs the soul script beside this file, with the system's Python for GTK."""
import os
import sys


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    if os.path.exists(f"{here}/checkout"):          # installed with uv run or pip -e: run the files you edit
        with open(f"{here}/checkout", encoding="utf-8") as f:
            here = f.read()
    elif not os.path.exists(f"{here}/libsoul.so"):
        sys.exit("this package has no core for your system: Soul runs on Linux x86_64 with glibc 2.34 or newer")
    # uv's own Python has no GTK; the distribution's has, from its packages (soul doctor names them)
    env = {"SOUL_PYTHON": "/usr/bin/python3", **os.environ}
    # a uvx run must not hand its environment to the system's Python
    for name in ("PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV"):
        env.pop(name, None)
    sys.stdout.flush()
    os.execvpe("bash", ["bash", f"{here}/soul", *sys.argv[1:]], env)

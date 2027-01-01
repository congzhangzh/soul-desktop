"""Log out in the bar's menu asks first and then does it, with text of the usual size and with larger text, where the
question once closed by itself: seen where GNOME's settings are installed, as in the Fedora of systems.yml.
  python3 test/leave.py SOUL_COMMAND [PICTURE_FOLDER]      exit 1 when one check fails"""
import os
import subprocess
import sys
import tempfile
import time

from hands import Soul, bar_menu, pick, rows, still, wait

failed, high = [], {}


def check(what, good):
    print("PASS" if good else "FAIL", what, flush=True)
    if not good:
        failed.append(what)


def leave(soul, size, answer, ends):
    menu, question = bar_menu(soul, 0, 4), []
    high[size] = menu[1][1] - menu[0][1]
    pick(soul, menu, 3)

    def asked():
        question[:] = rows(soul, menu[0][0] - 40, 2)        # two rows, as high as the menu's four
        return abs(question[1][1] - question[0][1] - (menu[1][1] - menu[0][1])) < 4

    check(f"text {size}: Log out asks first", wait(asked, 3))
    soul.shot(f"leave-{size}-{answer}")
    if question:
        soul.ask("click", x=question[ends][0] + 60, y=question[ends][1])
    check(f"text {size}: {answer}", wait(lambda: soul.process.poll() is not None, 4 if ends else 1) == ends)


def try_with(size, home):
    os.makedirs(f"{home}/keys")
    os.makedirs(f"{home}/dconf")
    os.makedirs(f"{home}/gtk-4.0")
    with open(f"{home}/gtk-4.0/settings.ini", "w", encoding="utf-8") as f:     # for a system without GNOME's
        f.write(f"[Settings]\ngtk-xft-dpi={int(96 * 1024 * float(size))}\n")
    with open(f"{home}/keys/size", "w", encoding="utf-8") as f:
        f.write(f"[org/gnome/desktop/interface]\ntext-scaling-factor={size}\n")
    subprocess.run(["dconf", "compile", f"{home}/dconf/user", f"{home}/keys"], check=True)
    os.environ["XDG_CONFIG_HOME"] = home
    soul = Soul(f"leave-{size}", "headless")
    program = subprocess.Popen(["foot"], env=os.environ | {"WAYLAND_DISPLAY": soul.display()})
    check(f"text {size}: a window is open", wait(lambda: soul.ask("windows"), 10))      # without one Soul asks nothing
    time.sleep(1.5)
    still(soul)
    leave(soul, size, "No", False)
    leave(soul, size, "Yes", True)
    program.kill()


for size in "1.0", "1.25":
    with tempfile.TemporaryDirectory() as home:         # its own settings, never the user's
        try_with(size, home)
check(f"the larger text is larger: rows of {high}", high["1.25"] > high["1.0"] + 2)
print(len(failed), "failed")
sys.exit(bool(failed))

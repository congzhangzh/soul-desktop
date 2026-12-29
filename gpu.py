"""Which graphics card draws Soul on a computer's own screen: 'soul gpu' lists the cards, 'soul gpu nvidia' keeps one
for the next login, 'soul gpu auto' goes back. Every card still shows its own monitors; the chosen one draws for all."""
import glob
import os
import re
import sys

SYS = os.environ.get("SOUL_SYS", "/sys")        # the tests have a made-up one
CHOICE = f"{os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config')}/soul/gpu"
BRANDS = {"amdgpu": "amd", "radeon": "amd", "i915": "intel", "xe": "intel", "nouveau": "nvidia"}


def read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read().strip()
    except OSError:
        return ""


def model(device):
    """The card's name from the list of the distribution (package pci.ids), else its driver has to do."""
    maker, chip = (read(f"{device}/{n}").removeprefix("0x") for n in ("vendor", "device"))
    names = read("/usr/share/misc/pci.ids") or read("/usr/share/hwdata/pci.ids")
    if maker and (block := re.search(rf"^{maker}  .*\n((?:[\t#].*\n)*)", names, re.M)):
        if name := re.search(rf"^\t{chip}  (.*)", block[1], re.M):
            return re.sub(r".*\[(.+)\].*", r"\1", name[1])      # GB206M [GeForce RTX 5070 ...]
    return ""


def cards():
    """[{name, node, place, model, screens, first}], the card that the computer started with before the others."""
    found = []
    for path in glob.glob(f"{SYS}/class/drm/card*"):
        node, device = os.path.basename(path), os.path.realpath(f"{path}/device")
        driver = os.path.basename(os.path.realpath(f"{device}/driver"))
        if not re.fullmatch(r"card\d+", node) or driver in ("driver", "simple-framebuffer"):
            continue
        screens = [os.path.basename(s).split("-", 1)[1] for s in sorted(glob.glob(f"{path}/{node}-*"))
                   if read(f"{s}/status") == "connected"]
        found.append({"name": BRANDS.get(driver, driver), "node": node, "place": os.path.basename(device),
                      "model": model(device), "screens": screens, "first": read(f"{device}/boot_vga") == "1"})
    found.sort(key=lambda c: (not c["first"], c["place"]))
    seen = {}
    for card in found:          # two of one maker: amd, amd-2
        seen[card["name"]] = n = seen.get(card["name"], 0) + 1
        card["name"] += f"-{n}" if n > 1 else ""
    return found


def order():
    """For wlroots, whose first card draws; nothing when the choice is automatic or that card is gone. The numbers
    change from start to start, so the choice is kept by the card's place in the computer."""
    every, place = cards(), read(CHOICE)
    if place not in [c["place"] for c in every]:
        return ""
    return ":".join(f"/dev/dri/{c['node']}" for c in sorted(every, key=lambda c: c["place"] != place))


def main(wish=""):
    every, place = cards(), read(CHOICE)
    if wish == "--order":
        return print(order())
    if wish == "auto":
        if place:
            os.remove(CHOICE)
        return print("From the next login: the card that the computer started with.")
    if wish:
        card = next((c for c in every if c["name"] == wish), None)
        if not card:
            sys.exit(f"no card {wish} here; there is: auto, {', '.join(c['name'] for c in every) or 'no card at all'}")
        os.makedirs(os.path.dirname(CHOICE), exist_ok=True)
        with open(CHOICE, "w", encoding="utf-8") as f:
            f.write(f"{card['place']}\n")
        print(f"From the next login on this computer's screen, {wish} draws. If the screen stays dark: Ctrl+Alt+F3,"
              " log in, 'soul gpu auto'.")
        return None
    known = place in [c["place"] for c in every]
    print(f"{' ' if known else '*'} auto      the card that the computer started with")
    for c in every:
        about = [c["model"] or c["name"], f"screens: {', '.join(c['screens'])}" if c["screens"] else "no screen on it"]
        print(f"{'*' if c['place'] == place else ' '} {c['name']:<9} {'; '.join(about)}"
              f"{'; the computer started with it' if c['first'] else ''}")
    if place and not known:
        print(f"The chosen card ({place}) is not there now, so it is automatic.")
    print("'soul gpu NAME' chooses, from the next login. It counts only on the computer's own screen ('soul session').")
    return None


if __name__ == "__main__":
    main(*sys.argv[1:2])

"""Where the monitors are and which one is the main one. Your choice, by the names of the monitors, is kept in
~/.config/soul/monitors.json: {"main": "HDMI-A-1", "sides": {"eDP-1": "left"}}; it changes from Soul's menu."""
import json
import os

FILE = os.path.expanduser("~/.config/soul/monitors.json")
SIDES = "left", "right", "above", "below"


def load():
    try:
        with open(FILE, encoding="utf-8") as f:
            wish = json.load(f)
        return {"main": str(wish.get("main", "")), "sides": dict(wish.get("sides", {}))}
    except FileNotFoundError:
        pass
    except (ValueError, AttributeError, TypeError) as e:       # a broken file must not take the desktop down
        print(f"{FILE}: {e}; the monitors stand side by side", flush=True)
    return {"main": "", "sides": {}}


def save(wish):
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    with open(f"{FILE}.new", "w", encoding="utf-8") as f:
        json.dump(wish, f, indent=1)
    os.replace(f"{FILE}.new", FILE)


def choose(wish, name, place, names):
    """The wish after "this one is the main one" or "this one is left of the main one"."""
    main = wish["main"] if wish["main"] in names else names[0]
    sides = dict(wish["sides"])
    if place == "main":
        if name != main:        # the two change roles, and nothing moves on the desk
            across = {"left": "right", "right": "left", "above": "below", "below": "above"}
            sides[main] = across[sides.pop(name, "right")]
        main = name
    elif place in SIDES and name != main:
        sides[name] = place
    else:
        raise ValueError(f"cannot put {name} {place!r}")
    return {"main": main, "sides": sides}


def places(wish, sizes):
    """sizes {name: (width, height)}, in the order they came -> the main one and {name: (x, y)}, from 0, 0 on."""
    main = wish["main"] if wish["main"] in sizes else next(iter(sizes))
    left = top = 0
    right, bottom = sizes[main]
    at = {main: (0, 0)}
    for name, (w, h) in sizes.items():
        if name == main:
            continue
        match wish["sides"].get(name):
            case "left":
                left -= w
                at[name] = left, 0
            case "above":
                top -= h
                at[name] = 0, top
            case "below":
                at[name] = 0, bottom
                bottom += h
            case _:
                at[name] = right, 0
                right += w
    return main, {name: (x - left, y - top) for name, (x, y) in at.items()}

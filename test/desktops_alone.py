"""The bookkeeping of several desktops alone, no Soul needed: monitors come and go in any order, windows are opened,
moved, closed and filled, and after each step every window is on a desktop that can be shown.
  python3 test/desktops_alone.py [ROUNDS]"""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from desktops import Desks  # noqa: E402


def sound(desks, windows):
    assert set(desks.now) == set(desks.there), "each monitor shows one"
    for name, desk in desks.now.items():
        assert desk in desks.of(name)
        assert desks.of(name, False), "each has a normal one"
    assert all(d.on in desks.there for d in desks.all), "none is on a monitor that is gone"
    assert len(set(map(id, desks.all))) == len(desks.all)
    assert all(desk in desks.all for desk in windows.values()), "no window is lost"
    assert all(not d.full or windows.get(d.full) is d for d in desks.all), "a full one has its window"


def play(seed):
    rnd, desks, windows, there, number = random.Random(seed), Desks(), {}, {"HEADLESS-1": 0}, 1
    desks.follow(there, "HEADLESS-1", set())
    for _ in range(60):
        what = rnd.choice(("come", "go", "open", "open", "close", "move", "full", "leave", "new", "remove", "show"))
        some = rnd.choice(list(windows)) if windows else None
        if what == "come" and len(there) < 4:
            number += 1
            there = {**there, rnd.choice((f"HEADLESS-{number}", "HDMI-A-1", "DP-2")): number}
        elif what == "go":
            names = rnd.sample(list(there), rnd.randint(0, len(there)))
            there = {n: b for n, b in there.items() if n in names}
        elif what == "open":
            windows[object()] = desks.normal(rnd.choice(list(desks.there)))
        elif what == "show":
            desk = rnd.choice(desks.all)
            desks.now[desk.on] = desk
        elif what == "new":
            desks.add(rnd.choice(list(desks.there)))
        elif what == "remove":
            desk = rnd.choice(desks.all)
            if not desk.full and len(desks.of(desk.on, False)) > 1:
                to = desks.remove(desk)
                windows = {w: to if d is desk else d for w, d in windows.items()}
        elif some:
            desk = windows[some]
            if desk.full and what in ("leave", "close"):
                windows[some] = desks.remove(desk)
            elif not desk.full and what == "full":
                windows[some] = desks.now[desk.on] = desks.add(desk.on, desk, full=some, back=desk, lost=desk.lost)
            elif not desk.full and what == "move":
                windows[some] = desks.normal(rnd.choice(list(desks.there)))
            if what == "close":
                del windows[some]
        desks.follow(there, next(iter(there), None), set(windows.values()))
        sound(desks, windows)


# as a remote desktop does it: the second monitor goes with the viewer and comes back with another number
desks, two = Desks(), {"HEADLESS-1": 1, "HEADLESS-2": 2}
desks.follow(two, "HEADLESS-1", set())
first, second = desks.now["HEADLESS-1"], desks.now["HEADLESS-2"]
third = desks.add("HEADLESS-2")
desks.now["HEADLESS-2"] = third
for n in range(3, 9):
    desks.follow({"HEADLESS-1": 1}, "HEADLESS-1", {first, second, third})
    assert [d.on for d in (first, second, third)] == ["HEADLESS-1"] * 3 and desks.now == {"HEADLESS-1": first}
    desks.follow({"HEADLESS-1": 1, f"HEADLESS-{n}": 2}, "HEADLESS-1", {first, second, third})
    assert [d.on for d in (first, second, third)] == ["HEADLESS-1", f"HEADLESS-{n}", f"HEADLESS-{n}"]
    assert desks.now[f"HEADLESS-{n}"] is third
# one goes, then also the one its desktops wait on: they still find their own
desks = Desks()
desks.follow({"DP-1": 1, "DP-2": 2, "HDMI-A-1": 3}, "DP-1", set())
mine = dict(desks.now)
used = set(mine.values())
desks.follow({"DP-1": 1, "DP-2": 2}, "DP-1", used)
desks.follow({"DP-2": 2}, "DP-2", used)
desks.follow({"DP-2": 2, "HDMI-A-1": 3}, "DP-2", used)
assert [mine[n].on for n in ("DP-1", "DP-2", "HDMI-A-1")] == ["DP-2", "DP-2", "HDMI-A-1"]
desks.follow({"DP-2": 2, "HDMI-A-1": 3, "DP-1": 1}, "DP-2", used)
assert desks.now == mine
rounds = int((sys.argv + ["2000"])[1])
for seed in range(rounds):
    try:
        play(seed)
    except Exception:
        print("seed", seed)
        raise
print("PASS", rounds, "random plays of 60 steps, and six viewers")

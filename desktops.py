"""Several desktops, each monitor with its own, as on a Mac: which there are and which one is shown. compositor.py shows
them. A window in full screen has a desktop of its own. When a monitor goes, its desktops wait on the main one."""
import re
from dataclasses import dataclass


@dataclass(eq=False)
class Desk:
    on: str                         # the name of its monitor
    full: object = None             # the window that fills it; the desktop goes when that one leaves full screen
    back: object = None             # and the desktop it came from
    lost: object = None             # while it waits on another monitor: its own one, a Lost


@dataclass(eq=False)
class Lost:
    name: str
    now: Desk                       # what it showed


def kind(name):
    """HEADLESS-12 -> ("HEADLESS-", 12)"""
    word, number = re.fullmatch(r"(.*?)(\d*)", name).groups()
    return word, int(number or 0)


class Desks:
    def __init__(self):
        self.all = []               # those of one monitor in their order from left to right
        self.now = {}               # the name of a monitor: the one it shows
        self.there = {}             # the name of a monitor: its box

    def of(self, name, full=True):
        return [d for d in self.all if d.on == name and (full or not d.full)]

    def add(self, name, after=None, **more):
        desk = Desk(name, **more)
        self.all.insert(self.all.index(after) + 1 if after in self.all else len(self.all), desk)
        return desk

    def normal(self, name):
        """Where a window goes on this monitor: what it shows, or the one behind a window in full screen."""
        now = self.now[name]
        return now if not now.full else self.behind(now, name)

    def behind(self, desk, name):
        """The nearest one that is not full, on this monitor; the one a full screen window came from is the best."""
        if desk.back in self.all and desk.back.on == name:
            return desk.back
        mine = self.of(name)
        i = mine.index(desk) if desk in mine else 0
        return next((d for d in (*reversed(mine[:i]), *mine[i:]) if d is not desk and not d.full), None)

    def beside(self, desk, step, full=True):
        """The next one to the left (-1) or right (1), or None."""
        mine = self.of(desk.on)
        i = mine.index(desk)
        return next((d for d in (mine[i + 1:] if step > 0 else reversed(mine[:i])) if full or not d.full), None)

    def remove(self, desk):
        """The one that takes its windows."""
        near = self.behind(desk, desk.on)
        to = desk.back if desk.back in self.all else near
        self.all.remove(desk)
        if self.now[desk.on] is desk:
            self.now[desk.on] = near
        return to

    def follow(self, there, main, used):
        """The monitors that are there now, {name: box}. used: the desktops with windows. Without any monitor (another
        terminal is on the screen) all stays as it is."""
        if not there or there == self.there:
            return
        gone, new = [n for n in self.there if n not in there], [n for n in there if n not in self.there]
        self.there = dict(there)
        for name in gone:
            lost, mine = Lost(name, self.now.pop(name)), self.of(name)
            keep = not used.isdisjoint(mine)        # a monitor without any window leaves nothing behind
            for desk in mine:
                if keep:
                    desk.on, desk.lost = main, desk.lost or lost
                else:
                    self.all.remove(desk)
        for name in new:
            if lost := self.returned(name):
                for desk in self.all:
                    if desk.lost is lost:
                        desk.on, desk.lost = name, None
                if lost.now in self.of(name):
                    self.now[name] = lost.now
        for name in there:
            if not self.of(name, False):
                self.add(name)
            if self.now.get(name) not in self.of(name):
                self.now[name] = self.of(name, False)[0]

    def returned(self, name):
        """The lost monitor that this one is: by its name, else the first of its kind. A remote desktop gives each
        one a new number."""
        lost = {d.lost.name: d.lost for d in self.all if d.lost}
        same = [n for n in lost if kind(n)[0] == kind(name)[0]]
        return lost.get(name) or (lost[min(same, key=kind)] if same else None)

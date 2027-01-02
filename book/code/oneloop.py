"""One loop: an epoll with a clock in it stands in for wlroots and a screen."""
import asyncio
import itertools
import os
import select
import time

core = select.epoll()           # the library's list: all that it waits for
# The screen wants a picture 60 times a second.
screen = os.timerfd_create(time.CLOCK_MONOTONIC)
os.timerfd_settime(screen, initial=1 / 60, interval=1 / 60)
core.register(screen, select.EPOLLIN)
drawn = []


def dispatch():
    for fd, _ in core.poll(0):  # 0: work, never wait
        os.read(fd, 8)
        drawn.append(time.monotonic())


def report(words):
    gap = max(b - a for a, b in itertools.pairwise(drawn)) * 1000
    print(f"{words:<22}{len(drawn):3} pictures, longest gap {gap:4.0f} ms")
    drawn.clear()


async def main():
    loop = asyncio.get_running_loop()
    loop.add_reader(core.fileno(), dispatch)    # one number for all of it
    await asyncio.sleep(1)
    report("a quiet second")

    await asyncio.sleep(0.4)
    time.sleep(0.2)                             # slow, inside the loop
    await asyncio.sleep(0.4)
    report("slow in the loop")

    await asyncio.sleep(0.4)
    await asyncio.to_thread(time.sleep, 0.2)    # as slow, outside it
    await asyncio.sleep(0.4)
    report("slow outside the loop")


asyncio.run(main())

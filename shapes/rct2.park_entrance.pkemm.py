"""Two stone pillars with golden urns, iron gates that stand open and a sign on two rails."""
import numpy as np

from gate import Gate
from shapekit import Parts

SIGN, TOP, LOW = 21.6, 45.5, 33.5


def pillar(parts, side):
    x, y = -.25, side * 33
    parts.taper((x - 7.3, x + 7.3, y - 7.3, y + 7.3), 0, (x - 5.6, x + 5.6, y - 5.6, y + 5.6), 6)
    parts.taper((x - 5, x + 5, y - 9.8, y + 9.8), 0, (x - 3.4, x + 3.4, y - 7.6, y + 7.6), 5)
    parts.box(x - 5.5, x + 5.5, y - 5.5, y + 5.5, 6, 37)
    parts.box(x - 3, x + 3, y - 7.2, y + 7.2, 5, 37)
    parts.box(x - 6.3, x + 6.3, y - 6.3, y + 6.3, 37, 39)
    parts.box(x - 3.8, x + 3.8, y - 8.2, y + 8.2, 37, 39)
    parts.box(x - 4.4, x + 4.4, y - 4.4, y + 4.4, 39, 49)
    for out in (-1, 1):
        parts.box(x - 3.2, x + 3.2, *sorted((y + out * 7, y + out * 8.6)), 17.5, 19.5)
        for low, near in ((39, 4.3), (19.5, 7.1)):
            middle = y + out * (near + 1.2)
            parts.lathe(x, middle, [(2.2, low), (1.8, low + 3), (1.7, low + 5), (.4, low + 7)], 6)
    parts.box(x - 5.7, x + 5.7, y - 5.7, y + 5.7, 48.5, 49.8)
    parts.taper((x - 5.7, x + 5.7, y - 5.7, y + 5.7), 49.8, (x - 1.7, x + 1.7, y - 1.7, y + 1.7), 53)
    parts.lathe(x, y, [(1.6, 52.5), (1.6, 54.5), (2.7, 55.5), (2.4, 57), (1.3, 58.5), (1.6, 61), (3.2, 62.6), (3.2, 65.5), (1.4, 67), (.5, 68.6)], 8)


def upright(parts, a, b, low, high, views):
    parts.fence([(*a, low), (*b, low), (*b, high), (*a, high)], views)


gate = Parts()
for side in (-1, 1):
    pillar(gate, side)
    clear = (0, 2) if side < 0 else (3, 1)
    upright(gate, (0, side * 40), (0, side * 49), 0, 18.5, (0, 1) if side < 0 else (3, 2))
    upright(gate, (0, side * 26), (0, side * 16), 0, 18.5, clear)
    upright(gate, (0, side * 16), (-16, side * 16), .5, 25.5, clear)
    for z in (LOW, TOP):
        gate.bar((0, side * 27, z), (0, side * SIGN, z), 1.2)
gate.box(-.6, .6, -SIGN, SIGN, LOW - .5, TOP + .5)
turns = np.linspace(0, np.pi, 7)
bow = [(0, 4.6 * np.cos(t), TOP + .4 + 5.4 * np.sin(t)) for t in turns]
for a, b in zip(bow, bow[1:]):
    gate.bar(a, b, 1.1)

shape = Gate('rct2.park_entrance.pkemm', gate, side=15.5, above=30, outer=SIGN)
front = Parts().box(-.6, .6, -SIGN, SIGN, LOW - .5, TOP + .5)
for view in (0, 3):
    shape.picture('sign', view, front, overlay=True)

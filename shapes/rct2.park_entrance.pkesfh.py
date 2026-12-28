"""A tall hall with a tiled barrel roof over the path, and a low wing with a glass vault on each side."""
import numpy as np

from gate import Gate
from shapekit import Parts

END, WALL = 13.8, 15
SIGN = [(13, -14), (15.8, -9.5), (17.3, -4), (17.3, 4), (15.8, 9.5), (13, 14)]
LOW, TOP = 39.2, 49.2


def slab(parts, half, y0, y1, z0, z1):
    parts.box(-half, half, *sorted((y0, y1)), z0, z1)


def vault(parts, outline, y0, y1):
    """A convex outline of (x, z) points, carried along the gate."""
    parts.hull([(x, y, z) for x, z in outline for y in (y0, y1)])


def arch(half, foot, top, count=8):
    t = np.linspace(0, np.pi, count)
    return [(half * np.cos(a), foot + (top - foot) * np.sin(a)) for a in t]


def wing(parts, side):
    slab(parts, 6, side * 17, side * 30, 0, 19)
    slab(parts, 10.8, side * 20, side * 30, 5.5, 7.5)
    slab(parts, 10.8, side * 30, side * 45, 0, 19)
    slab(parts, 11.8, side * 20, side * 47.3, 19, 23)
    vault(parts, arch(9.6, 23, 38), side * 15, side * 45)
    vault(parts, arch(10.6, 23, 39.6), side * 29, side * 37)
    wall = [(-10.8, 0), (10.8, 0), (10.8, 32), (8.5, 36.5), (5, 38), (-5, 38), (-8.5, 36.5), (-10.8, 32)]
    vault(parts, wall, side * 45, side * 46.6)


def hall(parts):
    opening = [(y, z) for y, z in arch(8.7, 17, 27.3)]
    for side in (-1, 1):
        slab(parts, END, side * 8.7, side * WALL, 0, 54.5)
        for end in (-1, 1):
            parts.box(*sorted((end * 12.8, end * 15.8)), *sorted((side * 14.5, side * 17.8)), 0, 56.5)
            parts.box(*sorted((end * 9.6, end * 12.8)), *sorted((side * 14.5, side * 20.8)), 0, 56.5)
            parts.box(*sorted((end * 12.8, end * 13.8)), *sorted((side * 17.8, side * 18.8)), 0, 42)
            parts.box(*sorted((end * 13, end * 14.4)), *sorted((side * 8.7, side * 14.6)), 0, 56.5)
    for (a, low), (b, high) in zip(opening, opening[1:]):
        parts.hull([(x, y, z) for x in (-END, END) for y, z in ((a, low), (b, high), (a, 30), (b, 30))])
    slab(parts, END, -8.8, 8.8, 30, 54.5)
    for half, z0, z1 in ((12.4, 54.5, 60.6), (9.6, 60.6, 65)):
        slab(parts, END, -half, half, z0, z1)
    parts.hull([(x, y, z) for x in (-END, END) for y, z in arch(7.8, 64.5, 75, 9)])
    for end in (-1, 1):
        x = end * 14.2
        parts.box(x - 1.4, x + 1.4, -1.4, 1.4, 70.5, 78)
        for y, z in ((-8.5, 32), (0, 29.5), (8.5, 32)):
            parts.box(*sorted((end * 13.8, end * 16.6)), y - 1.6, y + 1.6, z, z + 6)


def board(parts):
    for (x, y), (u, v) in zip(SIGN, SIGN[1:]):
        parts.prism([(x, y), (u, v), (u - 1, v), (x - 1, y)], LOW, TOP)
    return parts


building = Parts()
hall(building)
for side in (-1, 1):
    wing(building, side)
board(building)
for x, y, top in ((14, -9.5, 59.8), (15.5, -3, 62.2), (15.5, 4, 62.2), (14.3, 11, 59.8), (14.4, -4.5, 69), (14.4, 3, 71.7)):
    building.bar((x, y, TOP), (x, y, top), .9)
    building.fence([(x, y + .4, top), (x, y + .4, top - 4.4), (x, y + 5, top - 2.6)], (0, 3))

seams = ((('x', -28), ('x', -21), ('x', 0), ('y', -29), ('y', -21)), (('x', 0), ('x', 20), ('y', -21)),
         (('x', -19), ('x', 0), ('y', -21)), (('x', 0), ('x', 20), ('y', -21)))
shape = Gate('rct2.park_entrance.pkesfh', building, seams, side=17.9, above=99)
for view in (0, 3):
    shape.picture('sign', view, board(Parts()), overlay=True)

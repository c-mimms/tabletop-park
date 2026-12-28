"""Popcorn stall: an orange kiosk with a serving counter and a giant striped tub tipped over it, spilling popcorn."""
import numpy as np

from shapekit import Parts, Shape, TRUE

H, A, BACK = 22.5, 15.2, -7


def frustum(low, high, r0, r1, sides=14):
    a, b = np.array(low) * TRUE, np.array(high) * TRUE
    axis = (b - a) / np.linalg.norm(b - a)
    u = np.cross(axis, (0, 1, 0))
    u /= np.linalg.norm(u)
    v = np.cross(axis, u)
    turns = np.arange(sides) * 2 * np.pi / sides
    return [(p + r * (np.cos(t) * u + np.sin(t) * v)) / TRUE for p, r in ((a, r0), (b, r1)) for t in turns]


def along(start, end, t):
    return tuple(np.array(start) + (np.array(end) - np.array(start)) * t)


def lump(x, y, z, r, cut=True):
    stall.ring(x, y, r * .5, r, z - r, z, 6, cut=cut).ring(x, y, r, r * .4, z - .05, z + r * .8, 6, cut=cut)


stall = Parts()
stall.box(BACK, A, -A, A, 0, H)
stall.box(BACK - 1.5, BACK + .1, -A + .05, A - .05, 0, H - .05)
stall.box(-A, BACK - 1.4, -A + .05, A - .05, 0, 9.5)
stall.box(-A + .5, BACK - 1.4, -A + .05, -A + 1.5, 9.4, 20)
stall.box(-A + .5, BACK - 1.4, A - 1.5, A - .05, 9.4, 20)
stall.hull([(x, y, z) for x, a, b in ((-A - .8, 16, 19), (BACK - 1, 20, 24)) for y in (-A - .3, A + .3) for z in (a, b)])

bottom, mouth = (6, 3.5, 23.5), (-5, -1, 46)
stall.hull(frustum(bottom, mouth, 9.2, 11.6))
stall.hull(frustum(along(bottom, mouth, .96), along(bottom, mouth, 1.06), 12.1, 12.1))
stall.hull(frustum(along(bottom, mouth, 1.05), along(bottom, mouth, 1.2), 8, 4))
lump(-11.5, -7, 39, 4.5)
lump(-12.5, -6, 31, 2.5)
lump(-11, -4, 26, 2.2)
lump(1, -11, H + 1.5, 2)
lump(9.5, -6.5, H + 1.5, 2)

shape = Shape('rct2.ride.popcs')
shape.views(['o3', 'o4', 'o5', 'o6'], stall)

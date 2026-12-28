"""Balloon stall: a striped tent with a pointed roof, an open counter on one side and bunches of blue balloons."""
import numpy as np

from shapekit import Parts, Shape

W, EAVE, IN, STRIPES = 13.2, 17, -9, 6


def ball(parts, x, y, z, r, cut=False):
    parts.lathe(x, y, [(r * .65, z - r * .85), (r * 1.02, z), (r * .65, z + r * .85)], 6, cut=cut)


stall = Parts()
stall.box(-1, W, -W, W, 0, EAVE)
for y0 in (-W, W - 1.2):
    stall.box(IN, -.9, y0, y0 + 1.2, 0, EAVE)
    stall.box(-W, IN + .1, y0, y0 + 1.2, 0, 7)
    stall.box(-W, -W + 1.2, y0, y0 + 1.2, 6.9, EAVE, cut=True)
stall.box(-W, -10, -W + .9, W - .9, 0, 7)
stall.box(-10.1, -.9, -W + .9, W - .9, 0, 5)
edge = np.linspace(-1, 1, STRIPES + 1)
for turn in range(4):  # a wedge for each stripe, yellow first
    c, s = ((1, 0), (0, 1), (-1, 0), (0, -1))[turn]
    for a, b in zip(edge, edge[1:]):
        stall.hull([(r * (c * x - s * y), r * (s * x + c * y), z) for r, z in ((13.9, 16.4), (1.5, 31.5)) for x, y in ((0, 0), (1, a), (1, b))])

for x, y, z in ((1, 3, 37.5), (4.5, -1.5, 40), (-3, -6, 38.5), (-5.5, 3, 39), (1.5, -6, 44.5), (-5, 2.5, 48), (2.5, 3, 48.5),
                (-7.5, -.5, 54), (-.5, -7, 52.5), (1.5, -.5, 55), (-1.5, -2, 59)):
    ball(stall, x, y, z, 5.2)
for y in (-8.5, -2.5, 3.5, 9.5):
    ball(stall, -14, y, 31.6, 4.4)
    stall.bar((-13.2, y, 17), (-14, y, 28), 1, cut=True)

shape = Shape('rct2.ride.balln')
shape.views(['o3', 'o4', 'o5', 'o6'], stall)

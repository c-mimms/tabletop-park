"""Sphinx: it lies along x and looks towards -x."""
import numpy as np

from shapekit import Parts, Shape

shape = Shape('rct2.scenery_large.sspx')
parts = Parts()
Y = 16.


def body(rings, middle=Y, sides=10):
    """Solids between rings that stand across x: (x, half width, bottom, top)."""
    for a, b in zip(rings, rings[1:]):
        parts.hull([(x, middle + w * np.cos(t), (lo + hi) / 2 + (hi - lo) / 2 * np.sin(t))
                    for x, w, lo, hi in (a, b) for t in (np.arange(sides) + 1.2) * 2 * np.pi / sides])


body([(14.7, 19.5, 8.1, 24.9), (27.1, 21.1, .1, 40.9), (64.3, 18.7, .1, 38.2), (80.4, 23., .1, 41.1), (95.9, 23., .1, 43.), (114.3, 21.3, 0., 31.8)])


def limb(x0, x1, y, w, z):
    parts.hull([(x, y + s * w, h) for x, h in ((x0, .2), (x0, z * .9), (x0 + 6, z), (x1, z), (x1, .2)) for s in (-1, 1)])


limb(-17.4, 37.5, 30.1, 5.9, 10.6)
limb(-17.4, 38., 3.3, 5.8, 10.4)
body([(40., 12.2, 0, 8.5), (54., 14.6, 0, 15.8), (83.2, 11.4, 0, 21.7), (108.1, 5.1, 0, 17.9)], 38.2)
body([(40.2, 11., 0, 9.), (57.5, 7.3, 0, 12.6), (81.5, 8.5, 0, 25.3), (107.1, 4.1, 0, 18.2)], -7.3)
parts.hull([(x, Y + s * w, z) for x, w, z in ((21.5, 11., 36.), (54.5, 11., 36.), (21.5, 11., 48.6), (54.5, 11., 48.6)) for s in (-1, 1)])
HEAD = len(parts.parts)
for side in (-1, 1):
    parts.hull([(x, Y + s * w, z) for x, w, z in (
        (22., 10.2, 47.1), (54.4, 15.9, 45.5), (22., 18.5, 56.), (33.9, 28.3, 47.4), (56., 21.6, 53.9), (22., 11.1, 89.3), (54.4, 13.1, 79.9),
        (28.6, 8.3, 94.1), (47.6, 8.2, 93.), (37., 3.2, 98.4)) for s in (0, side)])
parts.box(18.5, 25.4, Y - 3, Y + 3, 86.2, 94.2)
for part in parts.parts:
    part.views = 0, 2
parts.parts[HEAD].views = 2, 3
parts.parts[HEAD + 1].views = 0, 1
shape.tiles(parts)

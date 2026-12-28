"""Statue of a giraffe."""
import numpy as np

from shapekit import Parts, Shape

shape = Shape('rct2.scenery_small.tgs')
parts = Parts()


def loft(*rings):
    """Solids between ovals that stand across x. Each is (x, z, half width, half height)."""
    ovals = [[(x, w * np.cos(t), z + h * np.sin(t)) for t in np.arange(8) * np.pi / 4] for x, z, w, h in rings]
    for a, b in zip(ovals, ovals[1:]):
        parts.hull(a + b)


def neck(*rings):
    """The same between flat ovals. Each is (x, z, half length, half width)."""
    ovals = [[(x + l * np.cos(t), w * np.sin(t), z) for t in np.arange(8) * np.pi / 4] for x, z, l, w in rings]
    for a, b in zip(ovals, ovals[1:]):
        parts.hull(a + b)


for x, y in ((8.5, -3.8), (8.5, 5.), (-6.1, -3.8), (-6.1, 5.)):
    parts.lathe(x, y, [(1.4, .1), (3.2, 9.3), (3.1, 21.4)], sides=6)
loft((13., 22.5, 3.2, 5.), (10., 22.8, 6.5, 8.5), (0., 27., 6.5, 8.5), (-9., 23.5, 7.4, 11.1), (-11.1, 27.2, 5., 10.))
neck((-6., 31.2, 7., 6.5), (-6.5, 42.8, 6., 4.5), (-7., 58.8, 3.6, 3.5), (-7., 73.5, 2.8, 5.5))
loft((-3.2, 69.7, 1.8, 3.2), (-6., 69.7, 3.2, 4.), (-11.8, 67.8, 3.8, 3.6), (-15.2, 66.8, 1.8, 3.8))
for y in (-2.9, 2.9):
    parts.bar((-4., y, 75.), (-2.1, y * .3, 79.3), .3)
shape.views(('o0', 'o1', 'o2', 'o3'), parts)

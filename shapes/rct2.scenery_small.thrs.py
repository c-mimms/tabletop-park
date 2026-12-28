"""Statue of a knight on a rearing horse."""
from beads import beads
from shapekit import Parts, Shape

shape = Shape('rct2.scenery_small.thrs')
parts = Parts()
TOP = 14.5
parts.box(-15.7, 15.7, -6.5, 6.5, 0, 5.3)
parts.box(-15., 15., -5.2, 5.2, 5, TOP)
beads(parts, (6., 0., 28., 4.6), (0., 0., 33., 3.4), (-0., 0., 38., 3.1), (-.5, 0., 43.9, 2.6), (-4.6, 0., 42., .4))
for y in (-1., 1.):
    beads(parts, (6.3, y, 26., 2.9), (6.6, y, 20.8, 1.4), (4., y, TOP, 1.4))
    beads(parts, (-2., y, 32.1, 2.), (-8., y, 32., .2), (-10., y, 27.7, .9))
beads(parts, (9., 0., 29.9, .5), (13., 0., 31., 1.3), (14.7, 0., 28., 1.1))
beads(parts, (3.8, 0., 35.9, 2.8), (8., 0., 42.8, 2.8), (9., 0., 49.1, 1.))
beads(parts, (7.5, -1., 43.5, .3), (1., -3.2, 46., .2))
for y in (-2.9, 2.9):
    beads(parts, (4., y, 36., 1.5), (0., y, 30.3, 1.5))
parts.bar((5.8, -4., 53.9), (-9.6, -4., 35.4), .8)
shape.views(('o0', 'o1', 'o2', 'o3'), parts)

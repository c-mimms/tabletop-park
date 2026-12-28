"""Statue of two leaping dolphins."""
from beads import beads
from shapekit import Parts, Shape

shape = Shape('rct2.scenery_small.tstd')
parts = Parts()
parts.box(-16.3, 16.3, -9.4, 9.4, 0, 3.8)
parts.box(-14.9, 14.9, -7.5, 7.5, 5, 17.8)
beads(parts, (6., -2., 16., 1.5), (4.6, -3., 23., 1.5), (1.4, -3., 25.3, 3.2), (-4.6, -5.9, 31.3, 3.2), (-9.7, -7.4, 32.2, 2.1), (-13.2, -7.6, 32., .8))
beads(parts, (0., -4.4, 32.6, 1.4), (2., -4., 32.5, 1.3))
beads(parts, (8., 1.5, 16., 1.5), (6.4, 3.1, 22., 1.5), (3., 3.5, 27.5, 3.5), (-4., 6.5, 31., 3.5), (-7.8, 7.1, 33., 1.4), (-11., 8., 32., .7))
beads(parts, (2.5, 4.5, 31.9, 1.8), (4.5, 4.5, 34.1, .4))
shape.views(('o0', 'o1', 'o2', 'o3'), parts)

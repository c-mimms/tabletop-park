"""Pumpkin house."""
from shapekit import Parts, Shape

shape = Shape('rct2.scenery_small.twh2')
parts = Parts()
X, Y = 0., 0.
parts.lathe(X, Y, [(14.8, .9), (19., 6.1), (21.6, 19.), (19., 26.1), (13., 34.1), (3., 33.)])
parts.bar((0., 0., 32), (-1., -1., 44.3), 3)
parts.panel([(15., -4.9, 7.5), (20.4, -4.9, 2.8), (20.4, 4.9, 2.8), (15., 4.9, 7.5)])
shape.views(('o0', 'o1', 'o2', 'o3'), parts)

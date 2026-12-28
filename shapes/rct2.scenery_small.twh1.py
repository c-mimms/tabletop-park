"""Cottage with a round roof and a low white fence."""
from shapekit import Parts, Shape

shape = Shape('rct2.scenery_small.twh1')
parts = Parts()
X0, X1, Y0, Y1, EAVE = -13.5, 6.2, -13.3, 13.5, 28.3
parts.panel([(-16.2, -16.2, 1.1), (16.2, -16.2, 1.1), (16.2, 16.2, 1.1), (-16.2, 16.2, 1.1)])
parts.box(X0, X1, Y0, Y1, 0, EAVE)
parts.hull([(x, y, z) for x in (-15.3, 8.) for y, z in ((-8., 20.), (-11.6, 29.8), (-3.2, 40.5), (.9, 42.1), (3.2, 40.5), (11.6, 29.8), (8., 20.))])
parts.box(-4.5, .1, 9.6, 14., 26, 43.2)
shape.views(('o0', 'o1', 'o2', 'o3'), parts)

"""Candy tree: a square striped sweet on a liquorice stem."""
from shapekit import Parts, Shape

shape = Shape('rct2.scenery_small.tas1')
parts = Parts()
parts.lathe(0., 0., [(8., 0.), (8., 28.)])
parts.box(-13.2, 13.2, -13.2, 13.2, 23.5, 56.3)
shape.views(('o0', 'o1', 'o2', 'o3'), parts)

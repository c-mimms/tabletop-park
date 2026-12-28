"""Candy tree: a pink and a blue sweet on a liquorice stem."""
from shapekit import Parts, Shape

shape = Shape('rct2.scenery_small.tas3')
parts = Parts()
X, Y = 0., 0.
parts.lathe(X, Y, [(8., 0.), (8., 20.)])
parts.lathe(X, Y, [(12.1, 17.3), (12.2, 21.), (12.2, 34.)])
parts.lathe(X, Y, [(12.5, 34.), (12.5, 46.4), (11.5, 47.9)])
shape.views(('o0', 'o1', 'o2', 'o3'), parts)

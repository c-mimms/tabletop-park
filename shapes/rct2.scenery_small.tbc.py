"""Cactus with two arms, on a quarter of a tile."""
from shapekit import Parts, Shape

shape = Shape('rct2.scenery_small.tbc')
parts = Parts()
X, Y = -7.6, -7.6
parts.lathe(X, Y, [(2.6, 0.), (3.3, 1.2), (3.3, 63.3), (1.2, 66.7)], sides=8)
for y, low, high, r in ((-14.8, 14.9, 57., 2.5), (-1.4, 20.8, 44., 2.9)):
    parts.lathe(X, y, [(.6, low), (r, low + 4), (r, high - 3), (.6, high)], sides=8)
    parts.bar((X, Y, low - 2), (X, y, low + 5), 5.)
shape.views(('o0', 'o1', 'o2', 'o3'), parts)

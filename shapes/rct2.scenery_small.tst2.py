"""Red toadstool."""
from shapekit import Parts, Shape

shape = Shape('rct2.scenery_small.tst2')
parts = Parts()
X, Y = .2, .2
parts.lathe(X, Y, [(6.8, 0.), (4.4, 2.8), (4., 6.8), (4., 15.)])
parts.lathe(X, Y, [(10.2, 15.9), (15.8, 21.2), (10.2, 29.6), (9.1, 33.2), (2.8, 37.9)])
shape.views(('o0', 'o1', 'o2', 'o3'), parts)

"""Brown toadstool."""
from shapekit import Parts, Shape

shape = Shape('rct2.scenery_small.tms1')
parts = Parts()
X, Y = 0., 0.
parts.lathe(X, Y, [(5.8, 0.), (2.7, 3.), (3.6, 5.8), (3.6, 15.)])
parts.lathe(X, Y, [(8.4, 13.9), (16.2, 20.4), (13., 25.), (7.9, 29.), (1.5, 30.)])
shape.views(('o0', 'o1', 'o2', 'o3'), parts)

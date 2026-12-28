"""Tall red toadstool that leans."""
import numpy as np

from shapekit import Parts, Shape

shape = Shape('rct2.scenery_small.tst1')
parts = Parts()
LEAN = .2


def lean(points):
    return points + points[..., 1:2] * np.array([0, 0, LEAN])


X, Y = 0., 0.
parts.lathe(X, Y, [(6.9, 0.), (5., 3.), (3.5, 7.7), (3.5, 20.)])
cap = Parts()
cap.lathe(X, Y, [(14., 21.), (15.5, 27.4), (14., 37.3), (9.2, 54.2), (6.5, 59.2)])
parts.parts += cap.moved(lean).parts
shape.views(('o0', 'o1', 'o2', 'o3'), parts)

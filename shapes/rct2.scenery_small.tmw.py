"""Two old wheels, one lying and one leaning on it."""
import numpy as np

from shapekit import Parts, Shape

shape = Shape('rct2.scenery_small.tmw')
parts = Parts()
def wheel(x, y, z, r, rise_x, rise_y, thick=2):
    a = np.arange(12) * np.pi / 6
    parts.hull([(x + r * np.cos(t), y + r * np.sin(t), z + h + rise_x * np.cos(t) + rise_y * np.sin(t)) for t in a for h in (0, thick)])


wheel(4., 4., 1., 12., 1., 1.)
wheel(-4.5, -4.5, 1.6, 11.6, 2.5, 2.6)
shape.views(('o0', 'o1', 'o2', 'o3'), parts)

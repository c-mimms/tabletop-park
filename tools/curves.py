"""Walls that curve from one corner of a tile to the opposite one."""
import numpy as np

from shapekit import Parts, Shape


def curved(name, height=32, sides=10, thick=.6):
    shape = Shape(name)
    parts = Parts()
    turns = np.linspace(0, np.pi / 2, sides + 1)
    for a, b in zip(turns, turns[1:]):
        parts.prism([(r * np.cos(t) - 16, r * np.sin(t) - 16) for r in (32, 32 - thick) for t in (a, b)], 0, height)
    shape.views(('o0', 'o1', 'o2', 'o3'), parts)
    return shape

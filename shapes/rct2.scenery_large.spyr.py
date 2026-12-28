"""Pyramid."""
from shapekit import Parts, Shape

shape = Shape('rct2.scenery_large.spyr')
parts = Parts()
A, B, TOP = -17., 175., 219.
M = (A + B) / 2
parts.hull([(A, A, 0), (B, A, 0), (B, B, 0), (A, B, 0), (M, M, TOP)])
shape.tiles(parts)

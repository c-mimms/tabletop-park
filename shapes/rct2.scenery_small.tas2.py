"""Candy tree: a square sweet tube."""
from shapekit import Parts, Shape

shape = Shape('rct2.scenery_small.tas2')
parts = Parts()
A, B, C = 11.6, 12., 4.
parts.prism([(A, -C), (A, C), (C, A), (-C, A), (-A, C), (-A, -C), (-C, -A), (C, -A)], .1, 45.)
shape.views(('o0', 'o1', 'o2', 'o3'), parts)

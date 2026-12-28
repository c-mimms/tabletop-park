"""Unicorn that rears on a stone slab."""
from shapekit import Parts, Shape

shape = Shape('rct2.scenery_small.tus')
parts = Parts()
parts.box(-15.7, 15.7, -7.7, 7.7, .5, 9.6)
parts.hull([(x, y, z) for y in (-2.5, 2.5) for x, z in ((10., 4), (12., 20.), (2.4, 39.5), (-2.5, 49.2), (-6.5, 43.), (-10.4, 28.5), (-0., 4))], cut=True)
shape.views(('o0', 'o1', 'o2', 'o3'), parts)

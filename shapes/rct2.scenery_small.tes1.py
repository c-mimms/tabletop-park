"""Egyptian statue: a seated figure."""
from shapekit import Parts, Shape

shape = Shape('rct2.scenery_small.tes1')
parts = Parts()
parts.box(-11., 11., -8., 7.6, .8, 5.7)
parts.box(-4.5, 10.7, -4.2, 4.2, 4., 23.)
parts.hull([(x, y, z) for x, a, z in ((-.2, 6.2, 23), (6.2, 6.2, 23), (6.2, 6.2, 39.6), (-0., 6.2, 39.6), (-0., 3.5, 39.7), (.2, 3.5, 39.7)) for y in (-a, a)])
parts.hull([(x, y, z) for x, z in ((-6.4, 4), (-.9, 4), (-.9, 26.9), (-6.5, 21.2)) for y in (-3., 3.)])
shape.views(('o0', 'o1', 'o2', 'o3'), parts)

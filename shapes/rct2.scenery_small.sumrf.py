"""Pointed roof whose slope gets steeper towards the top."""
from shapekit import Parts, Shape

shape = Shape('rct2.scenery_small.sumrf')
parts = Parts()
parts.tower([(16, 0), (14.8, 3.5), (9.1, 14.8), (2.8, 29.1), (.1, 34.)])
shape.views(('o0', 'o1', 'o2', 'o3'), parts)

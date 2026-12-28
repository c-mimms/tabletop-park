"""Corrugated half-round roof."""
import numpy as np

from shapekit import Parts, Shape

shape = Shape('rct2.scenery_small.corroof')
parts = Parts()
RISE = 17.
arch = [(16 * np.cos(t), RISE * np.sin(t)) for t in np.linspace(0, np.pi, 13)]
parts.hull([(x, y, z) for x in (-16, 16) for y, z in arch])
shape.views(('o0', 'o1', 'o2', 'o3'), parts)

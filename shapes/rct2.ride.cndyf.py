"""Candyfloss stall: one giant lumpy cloud of floss on the ground, flattened on the side that has the serving face."""
import numpy as np

from shapekit import Parts, Shape

FLAT = -13.5
RADII = {
    0: [12.5, 14, 13, 14.5, 11.5, 9, 9, 11.5, 11.5, 10, 11.5, 11.5, 10, 7.5, 7.5, 9],
    8: [18.5, 18, 18.5, 20, 15.5, 14.5, 17, 19, 17, 16.5, 16, 17, 14.5, 13.5, 13.5, 15.5],
    20: [21, 18.5, 19, 21, 21, 20.5, 21.5, 21, 21, 19.5, 20, 20, 18.5, 18, 18, 19.5],
    32: [16, 16, 17, 18, 18.5, 17.5, 17.5, 19, 19, 17, 16, 15.5, 19, 16.5, 17, 17],
    43: [6, 6.5, 8, 10, 12, 13, 11.5, 9.5, 9.5, 9, 10, 10, 9.5, 10, 9, 8],
}
TOP = (0, 0, 50.5)

stall = Parts()
turns = (np.arange(16) + .5) * np.pi / 8
rings = [[(max(r * np.cos(t), FLAT), r * np.sin(t), z) for r, t in zip(radii, turns)] for z, radii in RADII.items()]
for low, high in zip(rings, rings[1:]):
    stall.hull(low + high)
stall.hull(rings[-1] + [TOP])

shape = Shape('rct2.ride.cndyf')
shape.views(['o3', 'o4', 'o5', 'o6'], stall)
